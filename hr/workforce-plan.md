# Workforce Plan: how Hiam Pay runs

Hiam Pay doesn't wait for tickets. Every night at about 12:10 AM ET, before the ticket engine, [`ops/workforce.py`](../ops/workforce.py) moves the company forward one business day. Offers get accepted, people resign, get let go, get promoted, transfer, go on leave and come back, contractors get extended or end, and interns come and go. HR changes first, as one `HRIS:` commit per change to [`employees.csv`](employees.csv), the same way a Workday export would. Whether IT ever hears about a change is decided separately, and most of the time it does.

These are the rules the engine follows. The rates are realistic for a ~120-person Series B fintech. Randomness is seeded per day, so a night can be re-run and produce the same result. The engine's future plans are sealed in `ops/workforce-state.json`, so the company can still surprise you.

## Headcount plan

| | |
|---|---|
| **Growth** | About 115 → 140 people by the end of 2027 (+25 a year). Recruiting opens requisitions about 75 days ahead of the target. |
| **Where the growth goes** | Engineering 26% · Sales 14% · Customer Support 13% · Risk & Compliance 11% · Data 8% · Product, Finance, Marketing 5% each · People 4% · Design, IT & Security 3% each · Legal, Workplace 1% each |
| **Time to fill** | About 6 weeks from opening a role to an accepted offer; about 11 weeks for managers and department heads |
| **Start dates** | A Monday 2–5 weeks after the offer (Tuesday if Monday is a holiday). No start dates in holiday weeks. |
| **Backfills** | 85% of departures are replaced; 70% of roles left behind by a transfer |
| **Contractors** | About 12% of new roles in Engineering, Data, Support and Marketing go to agency contractors (Fernlow Staffing) on 3- or 6-month contracts |
| **Rescinded offers** | About 2–3% of new hires withdraw in their last week before starting |
| **Rehires** | When a former voluntary leaver from the same department exists, about 6% of offers go to them |

## Attrition

| | Rate | Notes |
|---|---|---|
| **Voluntary** (resignations) | ~13% a year | Support ×1.5, Sales ×1.4, executives ×0.4. Higher in Jan–Feb (after bonuses), lower in December. Notice is usually 2 weeks (sometimes 1 or 3). |
| **Involuntary** (terminations) | ~4.5% a year | Higher in the first year of tenure. Effective immediately. Never on the light curriculum days (Dec 16–18, Jan 15). |

When a manager leaves, their reports move to the manager's manager as an interim. When the backfill starts, they move to the new manager. In about 45% of cases the most senior report steps up into the role instead.

## Moves

| Event | How often | What it looks like |
|---|---|---|
| **Promotion cycles** | Mar 1 and Sep 1 | About 7% of eligible employees (12+ months in role, with a next step in [`job-catalog.csv`](job-catalog.csv)). Most are title-only. Some change manager (SDR → Account Executive) or job family. |
| **Transfers** | ~6% a year of eligible individual contributors | Realistic paths: Support → Sales, KYC or APM · Data Analyst → FP&A or Fraud · Software Engineer → Security, Data, TPM or SRE · and more |
| **Leave** | ~3% a year | Parental leave 12–16 weeks, other leave of absence 4–14 weeks, with a scheduled return |
| **Contractor decisions** | 3 weeks before each end date | 45% extended (3 or 6 months) · 15% convert to employee (with a new employee ID) · 40% end |
| **Interns** | Summer 2027 cohort | Offers in Feb–Apr, starting Mon Jun 7 and ending Fri Aug 13. About a quarter accept full-time offers. |
| **Re-org** | Once, spring 2027 | Details arrive when the company announces it |

## Who can leave

- **Never:** the co-founders (Marisol Vance, Tobias Lindqvist) and you.
- **Core personas:** the people the desk relies on: Renata, Kofi, Priyanka, Danielle, Rosa Pham, Theresa, Mark, Diego, Carmen, plus app owners and executives. From **Feb 1, 2027** they can be promoted, go on leave, or leave, with at most **one departure per quarter**. When one leaves, GRC opens a ticket to reassign whatever they owned or approved. The current holder of every role is in [`org-chart.md`](org-chart.md).
- **You:** eligible for promotion to **Identity & Access Management Engineer** at the Sep 1, 2027 cycle, or a later one, once the repo has **30+ ticket write-ups**. Your own record change arrives as a ticket, and you can't approve your own access.
- **Held steady:** people in a ticket from the last 21 days, people with a lifecycle ticket still on its way, people named in the MSP handoff findings (until Mar 1, 2027), and anyone caught up in the re-org while it's in progress.

## How changes reach IT

HR always changes first. Then someone tells IT, or not:

| Change | Who tells IT, and when | How it goes wrong |
|---|---|---|
| New hire | People Ops portal, 5–10 business days before the start date | 15%: hiring manager the day before (P2) · 6%: nobody, and the manager raises an incident on day 1 |
| Resignation | People Ops, 1–3 business days after it's submitted | 15%: told after the last day · 15%: never |
| Termination | Head of People, Teams call, during the meeting (P1) | Always arrives |
| Promotion with an access or manager change | New manager, within 2 business days | — |
| Title-only promotion | The HRBP's cycle list (P4) | 30% of names left off the list |
| Transfer | New manager, within 2 business days | 20%: never |
| Manager change after a departure | HRBP (P4) | 50%: never |
| Leave start / return | People Ops | 25%: never |
| Contractor extension / end | The sponsor | Extension 10% never · end 35% never |
| Contractor → employee, intern → full-time | People Ops or manager | Always arrives |
| Intern cohort | One project ticket about 2 weeks before they start | Intern last day: 15% never |
| Offer withdrawn | People Ops, same day (P2) | Always arrives |

Overall, **about 1 in 10 changes never reach IT**. They're still in the HR feed (`git log -- hr/employees.csv`, [`events.csv`](events.csv)). Reconciling HR against the directory (GOV-04) is how you catch them. If you don't, an access review, an auditor's sample, or a former employee's sign-in might.

## Workload

- Lifecycle tickets come **in addition to** the nightly scenario ticket: about 8–10 a month, roughly an hour a week on average.
- **Weekly cap:** 120 minutes of lifecycle tickets per week (Mon–Sun), and at most 2 a night. Anything over the cap waits for the next night, soonest deadline first. P1 terminations and project tickets (re-org, intern cohort) go out regardless.
- Holiday weeks (Dec 21–Jan 1) run at 40% of the normal pace.

## Files

| File | What it is |
|---|---|
| [`employees.csv`](employees.csv) | The HR export, source of truth |
| [`events.csv`](events.csv) | Every HR change, recorded and effective dates |
| [`job-catalog.csv`](job-catalog.csv) | Job architecture: titles, families, levels, career ladders, who each role reports to |
| [`org-chart.md`](org-chart.md) | Generated nightly: key contacts, headcount by department, management chain |
| [`../ops/workforce.py`](../ops/workforce.py) | The engine |
| [`../ops/workforce-state.json`](../ops/workforce-state.json) | Open roles, scheduled changes, and sealed plans (spoilers) |

## Poking at it

Run these on your Mac, from the repo root (Python 3.9+):

```bash
python3 ops/workforce.py validate
```

```bash
python3 ops/workforce.py who "Director of IT & Security"
```

`simulate` plays the company forward on a scratch copy and prints the stats. It also spoils what's coming, so only run it if you want to know:

```bash
python3 ops/workforce.py simulate --until 2027-12-31
```
