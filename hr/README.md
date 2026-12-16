# HR System of Record (Workday export)

`employees.csv` is a nightly export from Workday. **It is the source of truth for who works here.** The directory should match it.

People Ops updates this file when someone is hired, transfers, changes title, goes on leave, or leaves. Every change is a commit starting with `HRIS:`, so `git log -- hr/employees.csv` is your HR change feed. (In the simulation, People Ops is [`ops/workforce.py`](../ops/workforce.py), following [`workforce-plan.md`](workforce-plan.md).)

**HR changing doesn't mean IT was told.** Most changes come with a ticket. Some come late, and a few never come at all. Reconciling this file against the directory is how you find those.

| Column | Meaning |
|---|---|
| `employee_id` | Immutable ID (`HPxxxxx`). Maps to Entra `employeeId`. |
| `legal_first_name`, `legal_last_name` | Legal name |
| `preferred_name` | What they go by. Used for UPN and display name. |
| `job_title`, `department`, `cost_center` | Current role |
| `manager_id` | `employee_id` of their manager (for contractors, their sponsor) |
| `work_location` | `Brooklyn HQ (DUMBO)` or `Remote - US` |
| `worker_type` | `Employee`, `Contractor`, or `Intern` |
| `start_date`, `end_date` | Contract and intern end dates are known in advance. Leavers get an `end_date` when terminated. |
| `status` | `Active`, `Pending Start`, `Leave`, or `Terminated` |
| `termination_type` | Leavers only: `Voluntary`, `Involuntary`, `Contract End`, `Internship End`, or `Offer Withdrawn` (never started) |
| `last_hr_change` | Most recent change, as `date: description` |

A rehire keeps their old `employee_id`. A contractor who converts to an employee gets a new one, and their contractor record ends.

## Other HR files

| File | What it is |
|---|---|
| [`events.csv`](events.csv) | Every HR change: when it was recorded, when it takes effect, who it affects |
| [`job-catalog.csv`](job-catalog.csv) | Job architecture: title, department, job family, level, the next step on the ladder, who the role reports to |
| [`org-chart.md`](org-chart.md) | Generated nightly: who holds each key role, headcount by department, management chain |
| [`workforce-plan.md`](workforce-plan.md) | How the company runs: hiring, attrition, promotions, transfers, leave, and how changes reach IT |
