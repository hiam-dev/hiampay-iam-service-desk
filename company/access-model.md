# Target Access Model

What every Hiam Pay employee **should** have, produced by applying [`access-matrix.md`](access-matrix.md) and [`standards.md`](standards.md) to the HR export as of **2026-12-15**. Full per-person detail: [`access-model.csv`](access-model.csv) (GitHub renders it as a searchable table).

This is the target state. The inherited MSP directory doesn't match it yet, and closing that gap ticket by ticket is the work. For people hired after the snapshot, apply the same rules.

## Access levels

| Level | People | Meaning |
|---|---|---|
| **Privileged** | 10 | Admin account (`adm-`, PIM eligible), PIM-eligible AWS prod admin, or payment approval. Reviewed quarterly. |
| **Sensitive** | 71 | Apps with customer PII, financial, KYC, or HR data, or source code. |
| **Standard** | 32 | Birthright plus low-sensitivity apps only. |
| **None** | 3 | Leaver or ended contract: disabled, no access. |
| **Total** | **116** | |

## By department

| Department | People | Standard | Sensitive | Privileged | No access |
|---|---|---|---|---|---|
| Executive | 6 | 4 | 1 | 1 | – |
| Engineering | 27 | – | 22 | 4 | 1 |
| IT & Security | 5 | 1 | – | 4 | – |
| Data & Analytics | 8 | – | 7 | – | 1 |
| Product | 6 | 6 | – | – | – |
| Design | 4 | 4 | – | – | – |
| Risk & Compliance | 8 | 6 | 2 | – | – |
| Finance | 7 | – | 6 | 1 | – |
| Legal | 2 | 2 | – | – | – |
| Sales | 15 | – | 14 | – | 1 |
| Marketing | 7 | 7 | – | – | – |
| Customer Support | 14 | – | 14 | – | – |
| People | 5 | – | 5 | – | – |
| Workplace | 2 | 2 | – | – | – |

## Groups

| Group | Tier | Membership | Owner | Approver | Review | Sensitivity | Target members |
|---|---|---|---|---|---|---|---|
| `All Staff` | Birthright | Dynamic rule: `(user.companyName -eq "Hiam Pay") -and (user.employeeType -in ["Employee","Intern"]) -and (user.accountEnabled -eq true)` | Danielle Brooks | Automatic (HR) | None (rule-based) | Low | 108 |
| `Contractors` | Birthright | Dynamic rule: `(user.companyName -eq "Hiam Pay") -and (user.employeeType -eq "Contractor") -and (user.accountEnabled -eq true)` | Danielle Brooks | Automatic (HR) | None (rule-based) | Low | 5 |
| `SG-Executive` | Birthright | Dynamic rule: `(user.department -eq "Executive") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 6 |
| `SG-Engineering` | Birthright | Dynamic rule: `(user.department -eq "Engineering") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 26 |
| `SG-IT-Security` | Birthright | Dynamic rule: `(user.department -eq "IT & Security") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 5 |
| `SG-Data` | Birthright | Dynamic rule: `(user.department -eq "Data & Analytics") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 7 |
| `SG-Product` | Birthright | Dynamic rule: `(user.department -eq "Product") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 6 |
| `SG-Design` | Birthright | Dynamic rule: `(user.department -eq "Design") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 4 |
| `SG-Risk-Compliance` | Birthright | Dynamic rule: `(user.department -eq "Risk & Compliance") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 8 |
| `SG-Finance` | Birthright | Dynamic rule: `(user.department -eq "Finance") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 7 |
| `SG-Legal` | Birthright | Dynamic rule: `(user.department -eq "Legal") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 2 |
| `SG-Sales` | Birthright | Dynamic rule: `(user.department -eq "Sales") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 14 |
| `SG-Marketing` | Birthright | Dynamic rule: `(user.department -eq "Marketing") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 7 |
| `SG-Support` | Birthright | Dynamic rule: `(user.department -eq "Customer Support") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 14 |
| `SG-People` | Birthright | Dynamic rule: `(user.department -eq "People") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 5 |
| `SG-Workplace` | Birthright | Dynamic rule: `(user.department -eq "Workplace") -and (user.accountEnabled -eq true)` | Department head | Automatic (HR) | None (rule-based) | Low | 2 |
| `APP-Jira-Users` | Role-based | Role rule: Engineering, Data, Product, Design, IT & Security | Samuel Osei | Automatic (role) | None (rule-based) | Low | 48 |
| `APP-GitHub-Engineering` | Role-based | Role rule: Engineering, Data engineers, Security engineers | Samuel Osei | Automatic (role) | None (rule-based) | High | 30 |
| `APP-AWS-Dev` | Role-based | Role rule: Engineering ICs, Data engineers | Diego Marin | Automatic (role) | None (rule-based) | Medium | 25 |
| `APP-AWS-Prod-ReadOnly` | Role-based | Role rule: Platform & SRE, Eng managers, VP Eng, Security engineers | Diego Marin | Diego Marin (outside role) | Quarterly | High | 9 |
| `APP-AWS-Prod-Admin` | Privileged | PIM for Groups: eligible only, 8h max, MFA + justification | Diego Marin | Diego Marin + Priyanka Desai | Quarterly | High | 4 |
| `APP-Salesforce-Users` | Role-based | Role rule: Sales, CEO | Alana Bauer | Alana Bauer (outside role) | Semi-annual | Medium | 15 |
| `APP-HubSpot-Users` | Role-based | Role rule: Marketing | Elise Moreau | Automatic (role) | None (rule-based) | Low | 7 |
| `APP-Zendesk-Agents` | Role-based | Role rule: Customer Support | Yolanda Price | Automatic (role) | None (rule-based) | Medium | 14 |
| `APP-NetSuite-Users` | Role-based | Role rule: Finance | Mark Delaney | Automatic (role) | Quarterly | High | 7 |
| `APP-NetSuite-Approvers` | Privileged | Named: Controller, CFO. SoD: never an AP bill-entry user | Mark Delaney | Mark Delaney + CFO | Quarterly | High | 2 |
| `APP-Snowflake-Analysts` | Role-based | Role rule: Data & Analytics, FP&A, Fraud Risk | Ravi Subramanian | Ravi Subramanian (outside role) | Quarterly | High | 10 |
| `APP-Workday-HR` | Role-based | Role rule: People | Danielle Brooks | Danielle Brooks | Semi-annual | High | 5 |
| `APP-Figma-Editors` | Role-based | Role rule: Design, Product Managers | Sage Iyer | Automatic (role) | None (rule-based) | Low | 9 |
| `CA-Exclude-EA` | Privileged | Named: 2 break-glass accounts only | Renata Okafor | Renata Okafor + CTO | Quarterly | High | 2 |

## Privileged access

Daily accounts hold no directory roles. Everything below is PIM-eligible except payment approvers (standing, reviewed quarterly) and the two break-glass accounts.

| Account | Owner | Role or group | Type | Assignment | Activation and approval |
|---|---|---|---|---|---|
| `aisha.bello@hiam.dev` | Aisha Bello | APP-NetSuite-Approvers | Financial approval | Standing | n/a (SoD-checked, never an AP bill-entry user) |
| `adm-renata.okafor@hiam.dev` | Renata Okafor | Global Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. Approval: Tobias Lindqvist (CTO) |
| `adm-renata.okafor@hiam.dev` | Renata Okafor | Privileged Role Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. Approval: Tobias Lindqvist (CTO) |
| `adm-kofi.mensah@hiam.dev` | Kofi Mensah | Helpdesk Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. No approval |
| `adm-kofi.mensah@hiam.dev` | Kofi Mensah | Authentication Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. No approval |
| `adm-hardell.imbert@hiam.dev` | Hardell Imbert | User Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. Approval: Renata Okafor |
| `adm-hardell.imbert@hiam.dev` | Hardell Imbert | Groups Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. No approval |
| `adm-hardell.imbert@hiam.dev` | Hardell Imbert | Authentication Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. No approval |
| `adm-hardell.imbert@hiam.dev` | Hardell Imbert | Identity Governance Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. No approval |
| `adm-hardell.imbert@hiam.dev` | Hardell Imbert | Conditional Access Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. Approval: Renata Okafor |
| `adm-hardell.imbert@hiam.dev` | Hardell Imbert | Application Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. No approval |
| `adm-hardell.imbert@hiam.dev` | Hardell Imbert | Hybrid Identity Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. Approval: Renata Okafor |
| `adm-hardell.imbert@hiam.dev` | Hardell Imbert | Privileged Role Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. Approval: Renata Okafor |
| `adm-priyanka.desai@hiam.dev` | Priyanka Desai | Security Administrator | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. Approval: Renata Okafor |
| `adm-priyanka.desai@hiam.dev` | Priyanka Desai | Security Reader | Entra directory role | PIM eligible | MFA (phishing-resistant) + justification, max 4h. No approval |
| `nate.zuniga@hiam.dev` | Nate Zuniga | APP-AWS-Prod-Admin | PIM for Groups (AWS prod) | PIM eligible | MFA + justification, max 8h. Approval: Diego Marin + Priyanka Desai |
| `hana.lowe@hiam.dev` | Hana Lowe | APP-AWS-Prod-Admin | PIM for Groups (AWS prod) | PIM eligible | MFA + justification, max 8h. Approval: Diego Marin + Priyanka Desai |
| `theo.nakamura@hiam.dev` | Theo Nakamura | APP-AWS-Prod-Admin | PIM for Groups (AWS prod) | PIM eligible | MFA + justification, max 8h. Approval: Diego Marin + Priyanka Desai |
| `noor.salazar@hiam.dev` | Noor Salazar | APP-AWS-Prod-Admin | PIM for Groups (AWS prod) | PIM eligible | MFA + justification, max 8h. Approval: Diego Marin + Priyanka Desai |
| `mark.delaney@hiam.dev` | Mark Delaney | APP-NetSuite-Approvers | Financial approval | Standing | n/a (SoD-checked, never an AP bill-entry user) |
| `Break-glass account 1` | Renata Okafor (custodian) | Global Administrator | Entra directory role | Permanent active | Excluded from CA via CA-Exclude-EA. FIDO2 key in safe. Sign-in alerts on. Tested quarterly. |
| `Break-glass account 2` | Renata Okafor (custodian) | Global Administrator | Entra directory role | Permanent active | Excluded from CA via CA-Exclude-EA. FIDO2 key in safe. Sign-in alerts on. Tested quarterly. |
