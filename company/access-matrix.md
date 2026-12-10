# Access Matrix & App Catalog

This is the **target** model. The inherited directory doesn't fully match it yet, and closing that gap is part of the job. For these rules applied to every person, see [`access-model.md`](access-model.md).

## 1. Birthright access (everyone gets it on day 1)

| Worker type | Groups | Notes |
|---|---|---|
| Employee | `All Staff`, department group (`SG-<Dept>`) | Department group follows HR `department` |
| Intern | `All Staff`, department group | `employeeType = Intern`, account expires on HR `end_date` |
| Contractor | `Contractors`, department group | Display name ends in ` (Contractor)`. Needs a sponsor (HR `manager_id`) and an end date. **Not** in `All Staff`. |

## 2. Role-based access (granted from department + job title)

| Department / role | Apps (groups) |
|---|---|
| Engineering: individual contributors | `APP-GitHub-Engineering`, `APP-Jira-Users`, `APP-AWS-Dev` |
| Engineering: Platform & SRE | + `APP-AWS-Prod-ReadOnly`. `APP-AWS-Prod-Admin` is **PIM-eligible only**, never standing. |
| Engineering managers, VP Eng | `APP-GitHub-Engineering`, `APP-Jira-Users`, `APP-AWS-Prod-ReadOnly` |
| Data & Analytics: engineers | `APP-GitHub-Engineering`, `APP-Jira-Users`, `APP-AWS-Dev`, `APP-Snowflake-Analysts` |
| Data & Analytics: analysts | `APP-Jira-Users`, `APP-Snowflake-Analysts` |
| Product | `APP-Jira-Users`; product managers also get `APP-Figma-Editors` |
| Design | `APP-Jira-Users`, `APP-Figma-Editors` |
| IT & Security | `APP-Jira-Users`; security engineers also get `APP-GitHub-Engineering`, `APP-AWS-Prod-ReadOnly` |
| Sales | `APP-Salesforce-Users` |
| Marketing | `APP-HubSpot-Users` |
| Customer Support | `APP-Zendesk-Agents` |
| Finance | `APP-NetSuite-Users`; FP&A also gets `APP-Snowflake-Analysts` |
| Risk & Compliance: fraud analysts | `APP-Snowflake-Analysts` |
| People | `APP-Workday-HR` |
| CEO | `APP-Salesforce-Users` |

## 3. Requestable access (needs approval, time-bound where noted)

| Group | Approver(s) | Max duration | Review cadence |
|---|---|---|---|
| `APP-AWS-Prod-Admin` | Diego Marin + Security (Priyanka Desai) | 8h via PIM for Groups | Quarterly |
| `APP-AWS-Prod-ReadOnly` (outside SRE) | Diego Marin | 90 days | Quarterly |
| `APP-NetSuite-Approvers` | Mark Delaney (Controller) + CFO | Standing, reviewed | Quarterly (SOX-readiness) |
| `APP-Snowflake-Analysts` (outside Data/FP&A/Fraud) | Ravi Subramanian | 90 days | Quarterly |
| `APP-Workday-HR` | Danielle Brooks | Standing | Semi-annual |
| `APP-Salesforce-Users` (outside Sales) | Alana Bauer (Sales Ops) | 90 days | Semi-annual |

## 4. Separation of duties (SoD) rules

| Rule | Why |
|---|---|
| Nobody in `APP-NetSuite-Users` who **enters** AP bills may also be in `APP-NetSuite-Approvers` | One person shouldn't be able to create and approve a payment |
| Nobody approves their own access request | Self-approval defeats the control |
| Admin roles are held by `adm-` accounts, never by daily-driver accounts | Limits phishing blast radius |
| Help desk roles can't reset passwords for Global Admins or executives without escalation | Protects highest-value accounts |

## 5. App catalog

| App | Purpose | SSO | Provisioning | Business owner | Data sensitivity |
|---|---|---|---|---|---|
| AWS (IAM Identity Center) | Production and dev cloud | SAML (Jan) | SCIM from Entra (Jan) | Diego Marin | **High** (PCI CDE in prod) |
| GitHub Enterprise | Source code | SAML | Manual (MSP) | Samuel Osei | High |
| Jira | Project tracking | SAML | Manual | Samuel Osei | Low |
| Salesforce | CRM | SAML (Jan) | Manual → SCIM (Jan) | Alana Bauer | Medium (customer PII) |
| Zendesk | Support tickets | SAML | Manual | Yolanda Price | Medium (customer PII) |
| NetSuite | ERP / payments | SAML | Manual | Mark Delaney | **High** (financial) |
| Snowflake | Data warehouse | SAML | Manual | Ravi Subramanian | **High** (KYC + transactions) |
| Workday | HRIS (source of truth for people) | SAML | n/a | Danielle Brooks | **High** (employee PII) |
| HubSpot | Marketing automation | SAML | Manual | Elise Moreau | Low |
| Figma | Design | SAML | Manual | Sage Iyer | Low |

**Lab note:** SSO is built for real against AWS IAM Identity Center, a free Salesforce Developer Edition org, and Microsoft's free Entra SAML Toolkit test app. The other apps are modeled: "granting access" means correct group membership plus evidence.
