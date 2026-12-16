# Scenario Catalog

The menu the ticket engine draws from. Each archetype is a pattern, not a script: the engine fills it with real people from `hr/employees.csv`, real groups from the directory, and whatever has already happened in earlier tickets.

**Lab scope:** Entra ID P2 · AD DS on `DC01` (`ad.hiam.dev`) + Entra Cloud Sync · AWS IAM Identity Center · Salesforce Developer Edition (free) · Entra SAML Toolkit test app. Custom domain `hiam.dev` is available for UPN/verified-domain work (Hardell controls its DNS). Anything else (Exchange/M365 mail, Intune, Defender, Entra ID Governance add-on features like Lifecycle Workflows, Okta, Jamf, CyberArk) is either **routed** to the right team or run as a **tabletop** ticket, where the deliverable is a written runbook or decision.

## Lifecycle (JML)

These mostly arrive as **lifecycle tickets**, raised by real HR changes from `ops/workforce.py` (see [`hr/workforce-plan.md`](../hr/workforce-plan.md)). In the nightly scenario slot they only appear as **discoveries**: something HR already says that never reached IT.

| ID | Archetype | Typical requester | Skills |
|---|---|---|---|
| JML-01 | New hire, normal notice | People Ops | Create user to standard, birthright and role access |
| JML-02 | New hire, starts tomorrow (late notice) | Hiring manager | Prioritization, same as JML-01 under SLA pressure |
| JML-03 | New hire whose name collides with an existing employee | People Ops | Naming standard, UPN collision handling |
| JML-04 | Transfer / promotion (mover) | HRBP or new manager | Add new access, **remove old access**, manager update |
| JML-05 | Voluntary leaver (scheduled last day) | People Ops | Disable, revoke sessions, remove access, delete-after plan |
| JML-06 | Involuntary leaver (urgent, during meeting) | Head of People | P1 sequencing: privileged first, sessions, devices handoff |
| JML-07 | Contractor end date reached / extension | Sponsor | Sponsor approval + HR update; expiry handling |
| JML-08 | Intern conversion to full-time, or contractor converting to employee (new employee ID) | Manager / People Ops | Mover + employeeType change; one person, one account |
| JML-09 | Leave of absence start / return | People Ops | Policy on LOA, privileged removal |
| JML-10 | Rehire of a former employee | People Ops | Restore vs. new account, old access must **not** come back |
| JML-11 | Manager change after a manager leaves (interim, then the backfill) | HRBP | Manager attribute, access-review reviewers, approval chains |
| JML-12 | Offer withdrawn before the start date | People Ops | Disable a pre-created account, keep it out of groups |
| JML-13 | Re-org: a new department | Director of IT & Security / Head of People | Dynamic group rules, matrix update, bulk movers (PRJ) |
| JML-14 | New hire nobody told IT about | Hiring manager | Day-1 incident, root cause, process fix |

## Access requests

| ID | Archetype | Skills |
|---|---|---|
| ACC-01 | App access for a role that's in the matrix | Group-based access, matrix lookup |
| ACC-02 | App access outside the matrix | Approval routing, time-bound access |
| ACC-03 | "Give her the same access as Bob" | Push back on access mirroring, least privilege |
| ACC-04 | Privileged access request (AWS prod admin, NetSuite approver) | PIM for Groups, approvals, SoD check |
| ACC-05 | Access package for a recurring need (contractors, Snowflake) | Entitlement management: catalogs, policies, expiration |
| ACC-06 | External partner or auditor needs access | B2B guest, sponsor, expiry, access review for guests |
| ACC-07 | Shared mailbox or calendar delegation | **Route** to Messaging team (not IAM) |

## Authentication & recovery

| ID | Archetype | Skills |
|---|---|---|
| AUTH-01 | Lost or replaced phone, locked out of MFA | Identity verification, Temporary Access Pass |
| AUTH-02 | Account locked / password reset | SSPR config, verification, smart lockout |
| AUTH-03 | Roll out phishing-resistant MFA for a group | Auth methods policy, FIDO2/passkeys, registration campaign |
| AUTH-04 | User can't sign in, error code in screenshot | Sign-in log troubleshooting, CA "what if" |

## Conditional Access & protection

| ID | Archetype | Skills |
|---|---|---|
| CA-01 | Baseline policy (MFA all users, block legacy auth) | Report-only, exclusions, break-glass |
| CA-02 | Admin protection (phishing-resistant MFA for roles) | Auth strengths |
| CA-03 | Travel exception / blocked country | Named locations, time-bound exception |
| CA-04 | Risk-based policies | Identity Protection: user and sign-in risk |
| CA-05 | Policy broke something | Sign-in logs, report-only analysis, rollback |

## Privileged access

| ID | Archetype | Skills |
|---|---|---|
| PIM-01 | Move standing admin roles to PIM | Eligible assignments, activation settings, approval |
| PIM-02 | Create admin account for new IT staff | `adm-` account standard, eligible roles |
| PIM-03 | PIM for Groups for AWS prod admin | Group-based JIT, approvals |
| PIM-04 | Break-glass review and test | Exclusions, monitoring, documented test |
| PIM-05 | Vendor/MSP standing access removal | Guest vs. member, role cleanup, evidence |

## Governance & audit

| ID | Archetype | Skills |
|---|---|---|
| GOV-01 | Access review for a privileged or financial group | Access reviews: reviewers, auto-apply, evidence |
| GOV-02 | SoD conflict found | Remediation plus compensating control |
| GOV-03 | Auditor sample request ("show me leavers since Oct 1") | Evidence pull, audit logs, timelines |
| GOV-04 | HR-to-directory reconciliation | Build a repeatable diff script (automation) |
| GOV-05 | Stale / inactive account sweep | signInActivity, policy-based disable |
| GOV-06 | Shared or generic account retirement | Owner, migration plan, comms |
| GOV-07 | Duplicate account merge | Reconcile access, retire duplicate |
| GOV-08 | Owner or approver left the company | Reassign group owners, PIM approvers, access-review reviewers |

## Hybrid identity (project arc)

| ID | Archetype | Skills |
|---|---|---|
| HYB-01 | OU and naming design for `ad.hiam.dev` | AD DS design |
| HYB-02 | Plan the sync (Cloud Sync vs. Connect Sync) | Decision write-up |
| HYB-03 | Deploy Entra Cloud Sync agent and scope | Provisioning agent, scoping filters |
| HYB-04 | UPN suffix / soft-match / hard-match conflict | Source anchor, matching |
| HYB-05 | On-prem lockout or password writeback | Writeback, lockout troubleshooting |
| HYB-06 | Badge system needs AD group for door access | On-prem group management, sync |

## Cloud & workload identities

| ID | Archetype | Skills |
|---|---|---|
| WL-01 | App registration secret expiring | Credential rotation, certificates, owners |
| WL-02 | Service account used as a user (`svc-backup`) | Replace with workload identity, owner |
| WL-03 | AWS permission set for a new team | Identity Center: permission sets, SCIM groups |
| WL-04 | Enterprise app SSO for a new SaaS tool | SAML gallery app, claims, user assignment |
| WL-05 | Consent request for a third-party app | Admin consent workflow, risk review |

## Security

| ID | Archetype | Skills |
|---|---|---|
| SEC-01 | Risky user / impossible travel alert | Identity Protection, investigate and remediate |
| SEC-02 | Suspected compromised account | Revoke sessions, reset, review sign-ins and audit logs |
| SEC-03 | Former employee access discovered | Leaver failure, root cause |
| SEC-04 | Suspicious urgent request (social engineering) | Verification, refusal, reporting |

## Curveball modifiers

About one ticket in seven carries a hidden twist. The engine never announces it.

- The request itself shouldn't be granted (self-approval, SoD conflict, terminated person, impersonation)
- It belongs to another team
- HR data and the requester disagree
- It's a duplicate of an open ticket
- Key information is missing, and the right move is to ask before acting
