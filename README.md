# IAM Service Desk: Hiam Pay

**I run identity and access management for a simulated 115-person fintech.** Every night, a new ticket lands in this repo's Issues: a new hire, a leaver the last IT provider missed, a lost MFA device, an auditor's evidence request, an "urgent" request that doesn't add up. I work each ticket in a real Microsoft Entra ID P2 tenant (plus Active Directory and AWS IAM Identity Center), then close it with evidence and a write-up.

The closed tickets below are the portfolio.

> Hiam Pay and everyone in it are fictional. The tenant, the configuration, the scripts, and the work are real.

## What's real and what's simulated

| Real | Simulated |
|---|---|
| Entra ID P2 tenant: users, groups, Conditional Access, PIM, access reviews, entitlement management, Identity Protection | The company, its people, and its HR system (`hr/employees.csv`) |
| AD DS domain `ad.hiam.dev` on a Proxmox-hosted Windows Server 2025 DC (homelab), synced to Entra with Cloud Sync | Requesters, approvers, and their replies |
| AWS IAM Identity Center and a Salesforce Developer Edition org for real SAML SSO + SCIM provisioning | SaaS apps without a free tier (NetSuite, Workday, …): access is modeled as group membership |
| Microsoft Graph PowerShell automation in [`directory/scripts`](directory/scripts) | Tickets, generated nightly by an AI scenario engine following public rules in [`ops/ENGINE.md`](ops/ENGINE.md) |

## How it works

```
Workday (hr/employees.csv) ──► nightly ticket (GitHub Issue) ──► I work it in Entra / AD / AWS
                                       ▲                                        │
     requesters reply in character ────┘          evidence + write-up ◄─────────┘
                                                        │
                                       peer review comment on close ──► ticket log below
```

- **Source of truth:** HR. When someone is hired, moves, or leaves, the HR record changes first (`HRIS:` commits) and a ticket follows.
- **Inherited mess:** I took over from an outgoing MSP whose directory doesn't match HR or our standards. Finding and fixing that drift is part of the job.
- **Standards I work to:** [`company/standards.md`](company/standards.md) · [`company/access-matrix.md`](company/access-matrix.md) · [`company/access-model.md`](company/access-model.md) (who should have what)
- **Not every ticket should be done as asked.** Some are social engineering, SoD conflicts, or belong to another team. Knowing when to push back is part of the job too.

## Skills exercised

Joiner/mover/leaver lifecycle · RBAC and group-based access · Conditional Access · MFA and Temporary Access Pass recovery · Privileged Identity Management (roles and groups) · access reviews · entitlement management · B2B guest access · Identity Protection · SAML SSO · hybrid identity (AD DS + Entra Cloud Sync) · AWS IAM Identity Center · workload identities · audit evidence for SOC 2 / PCI DSS · Microsoft Graph PowerShell automation

## Ticket log

<!-- TICKET-LOG:START -->
**0 resolved · 1 open · 0 write-ups** · updated Dec 15, 2026

| # | Type | Pri | Ticket | Skills | Opened | Status | Write-up |
|---|---|---|---|---|---|---|---|
| [#1](https://github.com/hicloud1906/hiampay-iam-service-desk/issues/1) | PRJ | P3 | Day 1: stand up the Hiam Pay directory from the MSP handoff | `automation` `hygiene` | Dec 15 | 🟡 open |  |
<!-- TICKET-LOG:END -->

## Repo map

| Path | What's there |
|---|---|
| [`company/`](company) | Company profile, access matrix, target access model, identity standards |
| [`hr/`](hr) | HR system-of-record export (the source of truth) |
| [`directory/`](directory) | MSP handoff seed data + Graph PowerShell scripts |
| [`tickets/`](tickets) | My write-ups (`<issue#>-<slug>.md`) and evidence |
| [`ops/`](ops) | The ticket engine's rules, scenario catalog, and state |
