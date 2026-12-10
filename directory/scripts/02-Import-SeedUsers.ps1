#Requires -Version 7.0
<#
.SYNOPSIS
    Builds the directory exactly as the outgoing MSP left it (directory/seed/msp-users.csv).
.DESCRIPTION
    Four passes: users -> managers -> group memberships -> directory roles.
    Safe to re-run: existing users, memberships and role assignments are skipped.

    Every password is random and is never displayed or saved. To sign in as a seeded user
    (for testing CA, PIM, etc.), issue them a Temporary Access Pass or reset the password.

    The seed deliberately includes a few over-privileged accounts (that's the MSP's mess, and
    later tickets will ask you to clean it up). Use -SkipRoleSeed to leave directory roles out.
.EXAMPLE
    ./02-Import-SeedUsers.ps1 -WhatIf     # preview pass 1
    ./02-Import-SeedUsers.ps1
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$UsersCsv = (Join-Path $PSScriptRoot '../seed/msp-users.csv'),
    [string]$UpnSuffix = 'hiam.dev',
    [string]$TenantDomain = 'hiamlab.onmicrosoft.com',
    [switch]$SkipRoleSeed
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '_common.ps1')
Assert-LabTenant -ExpectedDomain $TenantDomain
Assert-VerifiedDomain -Domain $UpnSuffix

$rows = Import-Csv $UsersCsv
$idByUserName = @{}
$idByEmployeeId = @{}
$stats = [ordered]@{ UsersCreated = 0; UsersExisting = 0; ManagersSet = 0; MembershipsAdded = 0; RolesAssigned = 0; HireDateSkipped = 0 }

# ---------------------------------------------------------------- Pass 1: users
Write-Host "`nPass 1/4: users" -ForegroundColor Cyan
foreach ($r in $rows) {
    $upn = "$($r.UserName)@$UpnSuffix"
    $u = Get-MgUser -Filter "userPrincipalName eq '$(ConvertTo-ODataString $upn)'" -Property Id -Top 1
    if ($u) {
        $stats.UsersExisting++
    }
    elseif ($PSCmdlet.ShouldProcess($upn, 'Create user')) {
        $body = @{
            accountEnabled    = [System.Convert]::ToBoolean($r.AccountEnabled)
            displayName       = $r.DisplayName
            mailNickname      = $r.UserName
            userPrincipalName = $upn
            givenName         = $r.GivenName
            surname           = $r.Surname
            usageLocation     = 'US'
            companyName       = 'Hiam Pay'
            passwordProfile   = @{ password = (New-RandomPassword); forceChangePasswordNextSignIn = $true }
        }
        if ($r.JobTitle)       { $body.jobTitle = $r.JobTitle }
        if ($r.Department)     { $body.department = $r.Department }
        if ($r.EmployeeId)     { $body.employeeId = $r.EmployeeId }
        if ($r.EmployeeType)   { $body.employeeType = $r.EmployeeType }
        if ($r.OfficeLocation) { $body.officeLocation = $r.OfficeLocation }

        try { $u = New-MgUser -BodyParameter $body }
        catch { Write-Warning "Could not create $upn : $_"; continue }
        Write-Host "  + $upn" -ForegroundColor Green
        $stats.UsersCreated++

        if ($r.HireDate) {
            try {
                Invoke-WithRetry { Update-MgUser -UserId $u.Id -BodyParameter @{ employeeHireDate = "$($r.HireDate)T00:00:00Z" } } | Out-Null
            }
            catch { $stats.HireDateSkipped++ }
        }
    }
    if ($u) {
        $idByUserName[$r.UserName] = $u.Id
        if ($r.EmployeeId -and -not $idByEmployeeId.ContainsKey($r.EmployeeId)) { $idByEmployeeId[$r.EmployeeId] = $u.Id }
    }
}

if ($WhatIfPreference) { Write-Host "`n-WhatIf: stopping after pass 1 (later passes need the users to exist)."; return }

# ---------------------------------------------------------------- Pass 2: managers
Write-Host "`nPass 2/4: managers" -ForegroundColor Cyan
foreach ($r in $rows | Where-Object { $_.ManagerEmployeeId }) {
    $userId = $idByUserName[$r.UserName]
    $mgrId = $idByEmployeeId[$r.ManagerEmployeeId]
    if (-not $mgrId) { Write-Warning "No account found for manager $($r.ManagerEmployeeId) of $($r.UserName)"; continue }
    try {
        Invoke-WithRetry {
            Set-MgUserManagerByRef -UserId $userId -BodyParameter @{ '@odata.id' = "https://graph.microsoft.com/v1.0/users/$mgrId" }
        }
        $stats.ManagersSet++
    }
    catch { Write-Warning "Could not set manager for $($r.UserName): $_" }
}

# ---------------------------------------------------------------- Pass 3: group memberships
Write-Host "`nPass 3/4: group memberships" -ForegroundColor Cyan
$groupCache = @{}
foreach ($r in $rows) {
    $userId = $idByUserName[$r.UserName]
    foreach ($gName in ($r.Groups -split ';' | Where-Object { $_ })) {
        $gid = Get-LabGroupId -DisplayName $gName -Cache $groupCache
        if (-not $gid) { Write-Warning "Group '$gName' not found. Run 01-New-SeedGroups.ps1 first."; continue }
        try {
            Invoke-WithRetry -Attempts 4 {
                try { New-MgGroupMember -GroupId $gid -DirectoryObjectId $userId -ErrorAction Stop }
                catch { if ("$_" -notmatch 'already exist') { throw } }
            }
            $stats.MembershipsAdded++
        }
        catch { Write-Warning "Could not add $($r.UserName) to $gName : $_" }
    }
}

# ---------------------------------------------------------------- Pass 4: directory roles
if ($SkipRoleSeed) {
    Write-Host "`nPass 4/4: skipped (-SkipRoleSeed)" -ForegroundColor Yellow
}
else {
    Write-Host "`nPass 4/4: directory roles (as the MSP left them)" -ForegroundColor Cyan
    foreach ($r in $rows | Where-Object { $_.DirectoryRoles }) {
        $userId = $idByUserName[$r.UserName]
        foreach ($roleName in ($r.DirectoryRoles -split ';' | Where-Object { $_ })) {
            $def = Get-MgRoleManagementDirectoryRoleDefinition -Filter "displayName eq '$(ConvertTo-ODataString $roleName)'"
            if (-not $def) { Write-Warning "Role '$roleName' not found"; continue }
            $already = Get-MgRoleManagementDirectoryRoleAssignment -Filter "principalId eq '$userId'" -All |
                Where-Object { $_.RoleDefinitionId -eq $def.Id }
            if ($already) { continue }
            try {
                Invoke-WithRetry {
                    New-MgRoleManagementDirectoryRoleAssignment -BodyParameter @{
                        principalId      = $userId
                        roleDefinitionId = $def.Id
                        directoryScopeId = '/'
                    } | Out-Null
                }
                Write-Host "  ! $($r.UserName) -> $roleName (standing assignment)" -ForegroundColor Yellow
                $stats.RolesAssigned++
            }
            catch { Write-Warning "Could not assign $roleName to $($r.UserName): $_" }
        }
    }
}

Write-Host "`nDone." -ForegroundColor Green
$stats.GetEnumerator() | ForEach-Object { Write-Host ("  {0,-18} {1}" -f $_.Key, $_.Value) }
if ($stats.HireDateSkipped) {
    Write-Host "  (employeeHireDate couldn't be set on $($stats.HireDateSkipped) users. It needs the User-LifeCycleInfo.ReadWrite.All scope. Not a blocker; fixing it is a good first cleanup.)"
}
Write-Host "Passwords were random and never displayed. Use a Temporary Access Pass to sign in as a seeded user."
