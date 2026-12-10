#Requires -Version 7.0
<#
.SYNOPSIS
    Snapshots a user's identity state as Markdown, for ticket evidence: before and after you change something.
.DESCRIPTION
    Captures: core attributes, manager, groups, active + eligible directory roles,
    registered auth methods, and last sign-in (if the tenant returns it).
    Writes to tickets/evidence/<ticket>/<user>-<label>.md
.EXAMPLE
    ./04-Export-Evidence.ps1 -Ticket 7 -Label before -UserPrincipalName kyle.brennan@hiam.dev
    ./04-Export-Evidence.ps1 -Ticket 7 -Label after  -UserPrincipalName kyle.brennan@hiam.dev
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string[]]$UserPrincipalName,
    [Parameter(Mandatory)][string]$Ticket,
    [string]$Label = (Get-Date -Format 'yyyyMMdd-HHmm'),
    [string]$OutRoot = (Join-Path $PSScriptRoot '../../tickets/evidence'),
    [string]$TenantDomain = 'hiamlab.onmicrosoft.com'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '_common.ps1')
Assert-LabTenant -ExpectedDomain $TenantDomain

$outDir = Join-Path $OutRoot $Ticket
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$props = 'Id,DisplayName,UserPrincipalName,AccountEnabled,JobTitle,Department,EmployeeId,EmployeeType,CompanyName,OfficeLocation,EmployeeHireDate,CreatedDateTime'

foreach ($upn in $UserPrincipalName) {
    $u = Get-MgUser -UserId $upn -Property $props
    $lastSignIn = try { (Get-MgUser -UserId $u.Id -Property SignInActivity).SignInActivity.LastSignInDateTime } catch { 'n/a' }
    $mgr = try { (Get-MgUserManager -UserId $u.Id).AdditionalProperties.userPrincipalName } catch { '(none)' }
    $groups = Get-MgUserMemberOf -UserId $u.Id -All |
        Where-Object { $_.AdditionalProperties.'@odata.type' -eq '#microsoft.graph.group' } |
        ForEach-Object { $_.AdditionalProperties.displayName } | Sort-Object
    $active = Get-MgRoleManagementDirectoryRoleAssignment -Filter "principalId eq '$($u.Id)'" -ExpandProperty RoleDefinition -All |
        ForEach-Object { $_.RoleDefinition.DisplayName }
    $eligible = try {
        Get-MgRoleManagementDirectoryRoleEligibilitySchedule -Filter "principalId eq '$($u.Id)'" -ExpandProperty RoleDefinition -All |
            ForEach-Object { $_.RoleDefinition.DisplayName }
    } catch { @('(could not read)') }
    $methods = Get-MgUserAuthenticationMethod -UserId $u.Id |
        ForEach-Object { ($_.AdditionalProperties.'@odata.type' -replace '#microsoft.graph.', '') -replace 'AuthenticationMethod$', '' }

    $none = '(none)'
    $md = @"
# Evidence: $($u.UserPrincipalName) ($Label)

Ticket #$Ticket · captured $(Get-Date -Format 'yyyy-MM-dd HH:mm zzz') by $((Get-MgContext).Account)

| Attribute | Value |
|---|---|
| Display name | $($u.DisplayName) |
| Account enabled | $($u.AccountEnabled) |
| Job title | $($u.JobTitle) |
| Department | $($u.Department) |
| Employee ID | $($u.EmployeeId) |
| Employee type | $($u.EmployeeType) |
| Company | $($u.CompanyName) |
| Office | $($u.OfficeLocation) |
| Hire date | $($u.EmployeeHireDate) |
| Manager | $mgr |
| Created | $($u.CreatedDateTime) |
| Last sign-in | $lastSignIn |

**Groups ($(@($groups).Count)):** $(if ($groups) { ($groups | ForEach-Object { "``$_``" }) -join ', ' } else { $none })

**Active directory roles:** $(if ($active) { $active -join ', ' } else { $none })

**PIM-eligible roles:** $(if ($eligible) { $eligible -join ', ' } else { $none })

**Auth methods registered:** $(if ($methods) { $methods -join ', ' } else { $none })
"@
    $file = Join-Path $outDir ("{0}-{1}.md" -f ($upn -split '@')[0], $Label)
    $md | Set-Content -Path $file -Encoding utf8
    Write-Host "Saved $file" -ForegroundColor Green
}
