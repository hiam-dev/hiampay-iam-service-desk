# IAM Service Desk: Hiam Pay

**I run identity and access management for a simulated, growing fintech of about 115 people.** The company runs on its own: people are hired, promoted, transferred, go on leave, resign, and get let go, and the HR record changes first. Every morning, new tickets land in this repo's Issues: a new hire, a leaver the last IT provider missed, a lost MFA device, an auditor's evidence request, an "urgent" request that doesn't add up. I work each ticket in a real Microsoft Entra ID P2 tenant (plus Active Directory and AWS IAM Identity Center), then close it with evidence and a write-up.

The closed tickets below are the portfolio.

> Hiam Pay and everyone in it are fictional. The tenant, the configuration, the scripts, and the work are real.

## What's real and what's simulated

| Real | Simulated |
|---|---|
| Entra ID P2 tenant: users, groups, Conditional Access, PIM, access reviews, entitlement management, Identity Protection | The company, its people, and its HR system (`hr/employees.csv`), which moves on its own every day ([`ops/workforce.py`](ops/workforce.py)) |
| AD DS domain `ad.hiam.dev` on a Proxmox-hosted Windows Server 2025 DC (homelab), synced to Entra with Cloud Sync | Requesters, approvers, and their replies |
| AWS IAM Identity Center and a Salesforce Developer Edition org for real SAML SSO + SCIM provisioning | SaaS apps without a free tier (NetSuite, Workday, …): access is modeled as group membership |
| Microsoft Graph PowerShell automation in [`directory/scripts`](directory/scripts) | Tickets, generated daily by an AI scenario engine following public rules in [`ops/ENGINE.md`](ops/ENGINE.md) |

## How it works

```
workforce engine ──► Workday (hr/employees.csv) ──► lifecycle tickets ─┐
 (hires, leavers,         HRIS: commits             (most changes)     │
  promotions, …)                │                                      ▼
                                └─ ~1 in 10 never reach IT    GitHub Issues ◄── daily scenario ticket
                                   (reconciliation finds them)        │
                                                                      ▼
     requesters reply in character ──► I work it in Entra / AD / AWS ──► evidence + write-up
                                                                      │
                                              peer review on close ──► ticket log below
```

- **Source of truth:** HR. When someone is hired, moves, or leaves, the HR record changes first (`HRIS:` commits). Usually a ticket follows. Sometimes it's late, and sometimes nobody tells IT at all, just like a real company. The rules are public: [`hr/workforce-plan.md`](hr/workforce-plan.md).
- **Inherited mess:** I took over from an outgoing MSP whose directory doesn't match HR or our standards. Finding and fixing that drift is part of the job.
- **Standards I work to:** [`company/standards.md`](company/standards.md) · [`company/access-matrix.md`](company/access-matrix.md) · [`company/access-model.md`](company/access-model.md) (who should have what)
- **Not every ticket should be done as asked.** Some are social engineering, SoD conflicts, or belong to another team. Knowing when to push back is part of the job too.

## Skills exercised

Joiner/mover/leaver lifecycle · RBAC and group-based access · Conditional Access · MFA and Temporary Access Pass recovery · Privileged Identity Management (roles and groups) · access reviews · entitlement management · B2B guest access · Identity Protection · SAML SSO · hybrid identity (AD DS + Entra Cloud Sync) · AWS IAM Identity Center · workload identities · audit evidence for SOC 2 / PCI DSS · Microsoft Graph PowerShell automation

## Company pulse

A snapshot of the company, refreshed every morning by the workforce engine.

<!-- PULSE:START -->
**110 active · 1 on leave · 2 starting soon · 8 open roles** · as of Jan 01, 2027

| | This month | Since the desk opened (Dec 7, 2026) |
|---|---|---|
| Joiners (first days) | 0 | 2 |
| Movers (promotions, transfers, conversions) | 0 | 1 |
| Leavers | 0 | 1 |

Latest HR changes:

- Dec 28: Contract extension - Hugo Takahashi to 2027-03-31
- Dec 24: Noor Singh left (internship end, last day 2026-12-23)
- Dec 21: Offer accepted: Yuki Hargrove, Support Specialist (Customer Support), starts 2027-01-19
- Dec 21: Owen Fitzgerald started as Software Engineer
- Dec 17: Zainab Pacheco moved from Engineering (QA Engineer) to Product (Technical Product Manager)
- Dec 16: Arjun Mehta left (contract end, last day 2026-11-30)

Full feed: [`hr/events.csv`](hr/events.csv) · org chart: [`hr/org-chart.md`](hr/org-chart.md) · rules: [`hr/workforce-plan.md`](hr/workforce-plan.md)
<!-- PULSE:END -->

## Ticket log

<!-- TICKET-LOG:START -->
**0 resolved · 8 open · 0 write-ups** · updated Jan 01, 2027

| # | Type | Pri | Ticket | Skills | Opened | Status | Write-up |
|---|---|---|---|---|---|---|---|
| [#9](https://github.com/hiam-dev/hiampay-iam-service-desk/issues/9) | INC | P3 | Tasha Greene moved to Sales in November but still shows up as Support | `mover` `hygiene` `sc-300` | Dec 31 | 🟡 open |  |
| [#8](https://github.com/hiam-dev/hiampay-iam-service-desk/issues/8) | CHG | P3 | Add hiam.dev as a sign-in suffix in Active Directory | `hybrid` `sc-300` | Dec 30 | 🟡 open |  |
| [#7](https://github.com/hiam-dev/hiampay-iam-service-desk/issues/7) | REQ | P3 | New hire starting Monday, January 4 - Sofia Romero (Risk & Compliance) | `joiner` `sc-300` `lifecycle` | Dec 30 | 🟡 open |  |
| [#6](https://github.com/hiam-dev/hiampay-iam-service-desk/issues/6) | REQ | P3 | Keep Hugo Takahashi on through March - contractor extension | `leaver` `sc-300` `lifecycle` | Dec 30 | 🟡 open |  |
| [#5](https://github.com/hiam-dev/hiampay-iam-service-desk/issues/5) | AUD | P3 | SOC 2 dry run: show me leavers since October 1 | `leaver` `audit-evidence` `sc-300` | Dec 29 | 🟡 open |  |
| [#4](https://github.com/hiam-dev/hiampay-iam-service-desk/issues/4) | REQ | P3 | Internship ended - Noor Singh (Risk Engine) | `leaver` `sc-300` `lifecycle` | Dec 29 | 🟡 open |  |
| [#3](https://github.com/hiam-dev/hiampay-iam-service-desk/issues/3) | REQ | P2 | New hire can't sign in - Owen Fitzgerald (Payments API) | `joiner` `sc-300` `lifecycle` | Dec 29 | 🟡 open |  |
| [#1](https://github.com/hiam-dev/hiampay-iam-service-desk/issues/1) | PRJ | P3 | Day 1: Set up the hiampay directory from the MSP handoff | `automation` `hygiene` | Dec 15 | 🟡 open |  |
<!-- TICKET-LOG:END -->

## Repo map

| Path | What's there |
|---|---|
| [`company/`](company) | Company profile, access matrix, target access model, identity standards |
| [`hr/`](hr) | HR system of record (the source of truth), its change log, job catalog, org chart, and workforce plan |
| [`directory/`](directory) | MSP handoff seed data + Graph PowerShell scripts |
| [`tickets/`](tickets) | My write-ups (`<issue#>-<slug>.md`) and evidence |
| [`ops/`](ops) | The ticket engine's rules, scenario catalog and state, plus the workforce engine that runs the company |
