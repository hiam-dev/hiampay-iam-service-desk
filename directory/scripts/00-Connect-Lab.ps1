#Requires -Version 7.0
<#
.SYNOPSIS
    Installs the Microsoft Graph modules (first run only) and signs in to the Hiam Pay lab tenant.
.EXAMPLE
    ./00-Connect-Lab.ps1
#>
[CmdletBinding()]
param(
    [string]$TenantDomain = 'hiamlab.onmicrosoft.com'
)

$modules = @(
    'Microsoft.Graph.Authentication'
    'Microsoft.Graph.Users'
    'Microsoft.Graph.Groups'
    'Microsoft.Graph.Identity.DirectoryManagement'
    'Microsoft.Graph.Identity.Governance'
    'Microsoft.Graph.Identity.SignIns'
)
foreach ($m in $modules) {
    if (-not (Get-Module -ListAvailable -Name $m)) {
        Write-Host "Installing $m (first run only)..."
        Install-Module $m -Scope CurrentUser -Force -AllowClobber
    }
}

$scopes = @(
    'User.ReadWrite.All'
    'Group.ReadWrite.All'
    'Directory.ReadWrite.All'
    'RoleManagement.ReadWrite.Directory'
    'User-LifeCycleInfo.ReadWrite.All'     # employeeHireDate
    'UserAuthenticationMethod.Read.All'    # evidence exports
    'AuditLog.Read.All'                    # last sign-in in evidence exports
)

Connect-MgGraph -TenantId $TenantDomain -Scopes $scopes -NoWelcome
$ctx = Get-MgContext
Write-Host "Connected to tenant $($ctx.TenantId) as $($ctx.Account)" -ForegroundColor Green
