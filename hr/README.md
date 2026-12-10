# HR System of Record (Workday export)

`employees.csv` is a nightly export from Workday. **It is the source of truth for who works here.** The directory should match it.

People Ops updates this file when someone is hired, transfers, changes title, goes on leave, or leaves. Every change is a commit starting with `HRIS:`, so `git log -- hr/employees.csv` is your HR change feed.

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
| `termination_type` | `Voluntary` / `Involuntary` (leavers only) |
| `last_hr_change` | Most recent change, as `date: description` |
