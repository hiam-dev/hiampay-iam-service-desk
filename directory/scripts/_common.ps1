# Shared helpers for the Hiam Pay lab scripts. Dot-source this file; don't run it directly.

$script:LabTenantDomain = 'hiamlab.onmicrosoft.com'

function Assert-LabTenant {
    <# Refuses to continue unless we're signed in to the lab tenant. Protects every other tenant you can sign in to. #>
    param([string]$ExpectedDomain = $script:LabTenantDomain)
    $ctx = Get-MgContext
    if (-not $ctx) { throw 'Not connected to Microsoft Graph. Run ./00-Connect-Lab.ps1 first.' }
    $domains = (Get-MgOrganization).VerifiedDomains.Name
    if ($domains -notcontains $ExpectedDomain) {
        throw "Signed in to the wrong tenant (verified domains: $($domains -join ', ')). Expected $ExpectedDomain. Nothing was changed."
    }
}

function Assert-VerifiedDomain {
    <# UPNs can only use a domain the tenant has verified. #>
    param([Parameter(Mandatory)][string]$Domain)
    $verified = (Get-MgOrganization).VerifiedDomains.Name
    if ($verified -notcontains $Domain) {
        throw "$Domain isn't verified in this tenant yet (verified: $($verified -join ', ')). Verify it in Entra (Settings > Domain names) first, or pass -UpnSuffix with a verified domain."
    }
}

function ConvertTo-ODataString {
    param([Parameter(Mandatory)][string]$Value)
    $Value -replace "'", "''"
}

function New-RandomPassword {
    <# Random, never shown, never stored. Seeded users must go through a TAP or reset to sign in. #>
    $bytes = [byte[]]::new(24)
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    'Bp!' + [Convert]::ToBase64String($bytes) + '7x'
}

function Invoke-WithRetry {
    <# New objects take a few seconds to show up everywhere in Entra; retry instead of failing. #>
    param([Parameter(Mandatory)][scriptblock]$Script, [int]$Attempts = 6, [int]$DelaySeconds = 3)
    for ($i = 1; $i -le $Attempts; $i++) {
        try { return & $Script }
        catch {
            if ($i -eq $Attempts) { throw }
            Start-Sleep -Seconds ($DelaySeconds * $i)
        }
    }
}

function Get-LabGroupId {
    param([Parameter(Mandatory)][string]$DisplayName, [hashtable]$Cache = @{})
    if ($Cache.ContainsKey($DisplayName)) { return $Cache[$DisplayName] }
    $g = Get-MgGroup -Filter "displayName eq '$(ConvertTo-ODataString $DisplayName)'" -Top 1 -Property Id
    if ($g) { $Cache[$DisplayName] = $g.Id; return $g.Id }
    return $null
}
