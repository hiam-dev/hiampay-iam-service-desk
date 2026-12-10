# Identity Standards

Short and enforceable. When a ticket and this document disagree, follow this document and say so in the ticket.

## Accounts and naming

- **UPN / username:** `preferredname.lastname@hiam.dev`, lowercase, ASCII. Same UPN in Entra and AD. On collision use `preferredname.m.lastname` (middle initial), then a number.
- **Display name:** `Preferred Last`. Contractors: `Preferred Last (Contractor)`.
- **Required attributes:** `employeeId`, `jobTitle`, `department`, `manager`, `employeeType`, `companyName = Hiam Pay`, `usageLocation = US`, `employeeHireDate`, `officeLocation`.
- **One person, one account.** Duplicates are merged or removed after access is reconciled.
- **No shared or generic accounts.** Existing ones get an owner and a retirement plan.

## Joiner / Mover / Leaver SLAs

| Event | Trigger | SLA |
|---|---|---|
| **Joiner** | HR record in `Pending Start` | Account and birthright access ready by **9:00 AM ET on the start date**. Account stays disabled until the start date (or is created the business day before). |
| **Mover** | HR transfer or title change | New access within 1 business day. **Old access removed within 5 business days**, or sooner if the old access was privileged or financial. |
| **Leaver: voluntary** | HR `Terminated`, voluntary | Disable at end of last working day. Revoke sessions. Remove from groups within 24h. Delete after 30 days. |
| **Leaver: involuntary** | HR `Terminated`, involuntary | Disable **within 1 hour** of HR notice, revoke sessions, remove privileged access first. P1. |
| **Contractor end** | HR `end_date` reached | Same as voluntary leaver. Extensions need the sponsor's approval **and** an updated HR end date. |
| **Leave of absence** | HR `Leave` | Account stays enabled unless the leave is longer than 90 days or HR asks. Privileged access is removed during leave. |

## Privileged access

- Admin roles are held by separate `adm-<username>` accounts. Daily accounts hold no directory roles.
- All Entra roles are **PIM eligible-only**: MFA on activation, justification required, max 4h. Global Admin, Privileged Role Admin, and User Admin also require approval from Renata Okafor.
- **Global Administrator:** break-glass accounts only (2), plus PIM-eligible for Renata Okafor.
- Break-glass accounts are excluded from Conditional Access through `CA-Exclude-EA`, monitored for sign-ins, and tested quarterly.
- Vendors and MSPs get no standing access. Use time-bound guest access with a sponsor.

## Authentication and Conditional Access baseline

1. Require MFA for all users (exclude break-glass)
2. Require phishing-resistant MFA for admin roles
3. Block legacy authentication
4. Require MFA for Azure management
5. Block sign-in at high user risk, force secure password change. Require MFA at medium+ sign-in risk.
6. Block access from outside allowed countries (US, plus travel exceptions by ticket)

New policies go in **report-only** first, for at least a day, with the impact reviewed in sign-in logs.

## Account recovery

- Lost or replaced MFA device: verify identity **out-of-band** (video call with ID, or manager confirmation through a known channel), then issue a **Temporary Access Pass** (single-use, 1h). Never read a TAP or password over chat to someone you haven't verified.
- Requests made "on behalf of" executives go through the same verification. Urgency is not verification.

## Service accounts and workload identities

- Prefer managed identities or app registrations with certificates over user accounts used as service accounts.
- Every non-human identity has a named **owner**, a purpose, and a rotation date.
- Secrets max 180 days. Expiring credentials are flagged 30 days ahead.

## Access reviews and evidence

- Quarterly reviews: all privileged roles, `APP-AWS-Prod-*`, `APP-NetSuite-*`, `APP-Snowflake-Analysts`, guests
- Semi-annual reviews: everything else requestable
- Evidence (exports, screenshots, approvals) is attached to the ticket and kept for 1 year
