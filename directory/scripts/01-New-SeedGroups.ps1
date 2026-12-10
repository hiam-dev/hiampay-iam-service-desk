#Requires -Version 7.0
<#
.SYNOPSIS
    Creates the security groups the outgoing MSP left behind (directory/seed/msp-groups.csv).
.DESCRIPTION
    Safe to re-run: groups that already exist are skipped.
.EXAMPLE
    ./01-New-SeedGroups.ps1 -WhatIf     # preview
    ./01-New-SeedGroups.ps1
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$GroupsCsv = (Join-Path $PSScriptRoot '../seed/msp-groups.csv'),
    [string]$TenantDomain = 'hiamlab.onmicrosoft.com'
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '_common.ps1')
Assert-LabTenant -ExpectedDomain $TenantDomain

$created = 0; $skipped = 0
foreach ($g in Import-Csv $GroupsCsv) {
    $existing = Get-MgGroup -Filter "displayName eq '$(ConvertTo-ODataString $g.DisplayName)'" -Top 1 -Property Id
    if ($existing) { Write-Host "  = $($g.DisplayName) (exists)"; $skipped++; continue }

    $nick = ($g.DisplayName -replace '[^A-Za-z0-9-]', '').ToLower()
    $params = @{
        DisplayName     = $g.DisplayName
        MailEnabled     = $false
        MailNickname    = $nick
        SecurityEnabled = $true
    }
    if ($g.Description) { $params.Description = $g.Description }

    if ($PSCmdlet.ShouldProcess($g.DisplayName, 'Create security group')) {
        New-MgGroup @params | Out-Null
        Write-Host "  + $($g.DisplayName)" -ForegroundColor Green
        $created++
    }
}
Write-Host "`nGroups created: $created, already existed: $skipped"
