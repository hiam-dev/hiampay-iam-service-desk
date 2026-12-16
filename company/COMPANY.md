# Hiam Pay — Company Profile

> **Fictional company.** Hiam Pay, its people, and its vendors are invented for this lab. Any resemblance to real companies or people is coincidental.

## The business

Hiam Pay is a Brooklyn-born B2B payments company: an API and dashboard that small businesses use to send invoices, collect card and ACH payments, and pay out vendors. Founded in 2021, Series B, about **115 people**: most at the DUMBO office, the rest remote across the US.

Because it moves money, Hiam Pay lives under a lot of scrutiny:

| Obligation | Why it matters for identity |
|---|---|
| **SOC 2 Type II** — audit window opens **Feb 1, 2027** | Auditors will sample joiners/leavers, access reviews, and privileged access for the whole window |
| **PCI DSS** (card data environment in AWS prod) | Unique IDs, MFA for admin and remote access, access to cardholder data limited to need-to-know, terminated users revoked immediately |
| **BSA/AML + state money-transmitter licenses** | Examiners ask who can see customer KYC data and approve payouts |
| **SOX-readiness** (private company, so SOX doesn't apply yet) | The CFO wants SoD in NetSuite and quarterly certification of financial-system access before any IPO talk |

## Why the IAM role exists

Until November 2026, IT was outsourced to **Quillfield IT** (an MSP). The SOC 2 Type I report came back with three identity exceptions:

1. Terminated users still had active accounts and app access
2. No evidence of periodic access reviews
3. Shared and generic accounts with no owner

Hiam Pay ended the MSP contract and hired an in-house **Identity & Access Management Analyst**: that's you, **Hardell Imbert**, starting **Monday, Dec 7, 2026**. Your job is to keep the directory accurate, run Joiner/Mover/Leaver (JML), and get identity audit-ready before Feb 1.

The MSP handed over a directory export (`directory/seed/`). **It is not clean.** HR's system of record (`hr/employees.csv`) is the source of truth. Where the two disagree, HR wins, unless HR is wrong, which also happens.

## Who's who (the people you'll hear from most)

| Person | Role | You'll hear from them about… |
|---|---|---|
| **Renata Okafor** | Director of IT & Security (your manager) | Priorities, projects, escalations |
| **Kofi Mensah** | IT Support Specialist | Tier 1 hand-offs: lockouts, lost phones, "can you just add them to the group" |
| **Priyanka Desai** | Security Engineer | Risky sign-ins, alerts, incident response |
| **Danielle Brooks** | Head of People | New hires, terminations, transfers, leave |
| **Rosa Pham** | GRC Analyst | Audit evidence, access reviews, policy exceptions |
| **Theresa Nwosu** | Chief Compliance Officer | Who can see KYC data, regulator requests |
| **Mark Delaney** | Controller | NetSuite access, SoD, month-end urgency |
| **Diego Marin** | Eng Manager, Platform & SRE | AWS access, on-call, break-glass |
| **Carmen Ruiz** | Executive Assistant to the CEO | Requests "on behalf of Marisol" |
| **Marisol Vance** | CEO | Rarely. If a ticket claims to be from her, verify it. |

People change jobs and leave here, like anywhere else. This table shows who held each role when you started. The current holder of every role, or the interim if it's vacant, is in [`hr/org-chart.md`](../hr/org-chart.md). Full roster: `hr/employees.csv`.

## IT & identity landscape

| Layer | What's there now | Where it's headed |
|---|---|---|
| **Identity provider** | Microsoft Entra ID (lab tenant `hiamlab.onmicrosoft.com`), Entra ID P2 | Entra stays the single IdP for workforce identity |
| **Domain** | Everything runs under `hiam.dev`: cloud sign-ins are `first.last@hiam.dev`, and the on-prem AD domain is `ad.hiam.dev` | Same domain everywhere. When AD is synced, on-prem UPNs use the `hiam.dev` suffix so they match the cloud. Mail (MX) records belong to the Messaging team; IAM only adds verification TXT records. |
| **Directory objects** | ~115 cloud-only users and assigned security groups left by the MSP | HR-driven lifecycle, dynamic groups for birthright access, access packages for requestable access |
| **Admin access** | Standing role assignments, an MSP Global Admin account | PIM: eligible-only, approval for sensitive roles, two break-glass accounts only |
| **Conditional Access** | None documented | MFA everywhere, phishing-resistant MFA for admins, block legacy auth, risk-based policies |
| **On-prem** | AD domain `ad.hiam.dev` on `DC01` (badge system, printers, a legacy finance app). Not synced. | **Hybrid identity project starting mid-December:** AD becomes the source of authority for workforce accounts, synced to Entra with Cloud Sync |
| **AWS** | AWS Organization + IAM Identity Center (us-east-1). Federation with Entra is half-finished. | SAML + SCIM from Entra (January project). Permission sets mapped 1:1 to `APP-AWS-*` groups. No IAM users for humans. |
| **SaaS** | Salesforce, Zendesk, GitHub, Jira, NetSuite, Snowflake, Workday, HubSpot, Figma. Mostly local logins set up by the MSP. | SSO through Entra for all of them (January project). Access is granted by group membership only, with SCIM provisioning where the app supports it. |
| **Email & collaboration** | Microsoft 365 mail, owned by the separate Messaging team | Out of scope for IAM. Route mailbox requests to Messaging. |

## Ticket conventions

- **REQ**: service request (access, new account, change to a user)
- **INC**: something is broken or someone is blocked
- **CHG**: a planned change to identity configuration (policy, PIM, CA, SSO)
- **AUD**: audit or compliance evidence request
- **SEC**: security-driven: risky user, suspicious request, incident
- **PRJ**: multi-step project, split across several tickets

Priorities: **P1** (business stopped or active security risk, 4h) · **P2** (person blocked, 1 business day) · **P3** (normal, 3 business days) · **P4** (housekeeping, 10 business days).
