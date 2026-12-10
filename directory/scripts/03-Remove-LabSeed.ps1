#Requires -Version 7.0
<#
.SYNOPSIS
    Resets the lab: deletes every Hiam Pay user (companyName = 'Hiam Pay') and the seed groups.
.DESCRIPTION
    Never deletes: the account you're signed in with, or members of the break-glass group CA-Exclude-EA.
    Deleted users sit in the Entra recycle bin for 30 days and can be restored from there.
    You'll get one confirmation prompt with the counts before anything is deleted.
.EXAMPLE
    ./03-Remove-LabSeed.ps1 -WhatIf
    ./03-Remove-LabSeed.ps1
#>
[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
    [string]$GroupsCsv = (Join-Path $PSScriptRoot '../seed/msp-groups.csv'),
    [string]$TenantDomain = 'hiamlab.onmicrosoft.com',
    [string]$BreakGlassGroup = 'CA-Exclude-EA'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '_common.ps1')
Assert-LabTenant -ExpectedDomain $TenantDomain

$protected = @((Get-MgContext).Account)
$bg = Get-LabGroupId -DisplayName $BreakGlassGroup
if ($bg) {
    $protected += (Get-MgGroupMember -GroupId $bg -All | ForEach-Object { $_.AdditionalProperties.userPrincipalName })
}

$users = Get-MgUser -Filter "companyName eq 'Hiam Pay'" -ConsistencyLevel eventual -CountVariable n -All -Property Id, UserPrincipalName |
    Where-Object { $protected -notcontains $_.UserPrincipalName }
$groups = foreach ($g in Import-Csv $GroupsCsv) {
    $id = Get-LabGroupId -DisplayName $g.DisplayName
    if ($id) { [pscustomobject]@{ Id = $id; DisplayName = $g.DisplayName } }
}

Write-Host "Found $($users.Count) Hiam Pay users and $($groups.Count) seed groups. Protected (won't touch): $($protected -join ', ')"
if (-not $PSCmdlet.ShouldProcess("$($users.Count) users and $($groups.Count) groups in $TenantDomain", 'DELETE')) { return }

foreach ($u in $users) { Remove-MgUser -UserId $u.Id; Write-Host "  - $($u.UserPrincipalName)" }
foreach ($g in $groups) { Remove-MgGroup -GroupId $g.Id; Write-Host "  - group $($g.DisplayName)" }
Write-Host "Lab reset. Users are in the recycle bin for 30 days." -ForegroundColor Green
