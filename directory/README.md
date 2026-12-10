# Directory

Hiam Pay's workforce directory lives in Microsoft Entra ID (lab tenant `hiamlab.onmicrosoft.com`).

| Path | What it is |
|---|---|
| `seed/msp-users.csv` | The user export Quillfield IT (the outgoing MSP) handed over. Imported as-is on day 1, **mess included**. |
| `seed/msp-groups.csv` | The groups the MSP created |
| `scripts/` | Microsoft Graph PowerShell to build, snapshot, and reset the lab |

## Scripts

Run these on your **Mac** in PowerShell 7 (`pwsh`). Every script checks that you're signed in to `hiamlab.onmicrosoft.com` before changing anything.

| Script | Does |
|---|---|
| `00-Connect-Lab.ps1` | Installs the Graph modules (first run) and signs you in |
| `01-New-SeedGroups.ps1` | Creates the MSP's groups |
| `02-Import-SeedUsers.ps1` | Creates the MSP's users (as `first.last@hiam.dev`, so verify the domain first), managers, group memberships, and directory roles. `-SkipRoleSeed` leaves the roles out. |
| `03-Remove-LabSeed.ps1` | Resets the lab: deletes all `Hiam Pay` users and the seed groups. Protects you and break-glass. |
| `04-Export-Evidence.ps1` | Saves a before/after snapshot of a user for ticket evidence |

All support `-WhatIf` to preview changes first.

**First run (Mac):**

```bash
brew install --cask powershell
cd ~/path/to/iam-service-desk/directory/scripts
pwsh
```

Then, inside `pwsh`:

```powershell
./00-Connect-Lab.ps1
./01-New-SeedGroups.ps1 -WhatIf
./01-New-SeedGroups.ps1
./02-Import-SeedUsers.ps1
```

## Known state

The MSP's directory is **not** the target state described in `company/access-matrix.md`. Don't fix things in bulk. Fix them through tickets so each change has a request, approval, evidence, and a write-up. If you spot a problem before a ticket does, open your own issue. Finding problems yourself is the job.
