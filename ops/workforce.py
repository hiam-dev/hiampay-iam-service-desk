#!/usr/bin/env python3
"""Hiam Pay workforce engine: runs the simulated company's HR lifecycle.

Every night, before the ticket engine, this script moves the company forward one
business day: offers get accepted, people resign, get fired, get promoted, transfer,
go on leave and come back, contractors are extended or let go, interns arrive and
leave. HR (hr/employees.csv) changes first, one `HRIS:` commit per change, exactly
like a Workday export. Whether IT ever hears about each change is decided here too,
and sealed: most changes become a lifecycle ticket, some arrive late, a few never
arrive at all. Rules and rates: hr/workforce-plan.md.

Commands (run from the repo root):
  run      [--date D] [--commit]      advance HR through business date D (default: today ET)
  due      [--date D]                 JSON: lifecycle tickets to open tonight (weekly cap applied)
  mark     N-0001 [N-...] --issue N   record that a ticket was opened for these notices
  drift    [--date D]                 JSON: changes that never reached IT (for discovery arcs)
  found    N-0001 --issue N           record that a silent change was discovered
  who      "<job title>"              current holder of a role (with fallback)
  pulse                               regenerate README company pulse + hr/org-chart.md
  validate                            check HR data invariants
  simulate --until D                  dry run on a scratch copy and print stats
"""
import argparse, base64, csv, hashlib, io, json, random, re, shutil, subprocess, sys, tempfile, unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
REPO = Path(__file__).resolve().parent.parent

FIELDS = ["employee_id", "legal_first_name", "legal_last_name", "preferred_name", "job_title", "department",
          "cost_center", "manager_id", "work_location", "worker_type", "start_date", "end_date", "status",
          "termination_type", "last_hr_change"]
EVENT_FIELDS = ["event_id", "recorded_on", "effective_on", "event_type", "employee_ids", "summary"]
CATALOG_FIELDS = ["job_title", "department", "job_family", "level", "track", "next_title", "reports_to", "hire_weight"]

HQ, REMOTE = "Brooklyn HQ (DUMBO)", "Remote - US"
CEO, CTO, PLAYER = "HP10001", "HP10002", "HP10009"
NEVER_LEAVE = {CEO, CTO, PLAYER}  # co-founders and you
# People the scenarios lean on, plus app owners and approvers in company/access-model.md.
CORE = {"HP10001", "HP10002", "HP10003", "HP10006", "HP10007", "HP10008", "HP10010", "HP10011", "HP10013",
        "HP10037", "HP10050", "HP10054", "HP10058", "HP10062", "HP10072", "HP10086", "HP10092", "HP10105"}
CORE_FROM = date(2027, 2, 1)          # no core-persona departures before the audit window opens
SEED_PROTECT_UNTIL = date(2027, 3, 1)  # people in the MSP seed findings stay put until then

HOLIDAYS = {date(*d) for d in [
    (2026, 12, 24), (2026, 12, 25), (2026, 12, 31), (2027, 1, 1), (2027, 1, 18), (2027, 2, 15), (2027, 5, 31),
    (2027, 6, 18), (2027, 7, 5), (2027, 9, 6), (2027, 11, 25), (2027, 11, 26), (2027, 12, 24), (2027, 12, 31),
    (2028, 1, 17), (2028, 2, 21), (2028, 5, 29), (2028, 6, 19), (2028, 7, 4), (2028, 9, 4), (2028, 11, 23),
    (2028, 11, 24), (2028, 12, 25)]}
QUIET = [(date(2026, 12, 21), date(2027, 1, 1)), (date(2027, 12, 20), date(2027, 12, 31)),
         (date(2028, 12, 18), date(2028, 12, 29))]                 # holiday weeks: fewer events, no start dates
LIGHT_DAYS = {date(2026, 12, 16), date(2026, 12, 17), date(2026, 12, 18), date(2027, 1, 15)}  # no P1 firings
PROMO_CYCLES = [date(2027, 3, 1), date(2027, 9, 1), date(2028, 3, 1), date(2028, 9, 1)]

RATES = {
    "voluntary": 0.13, "involuntary": 0.045,       # annual, per employee (~15% total attrition after protections)
    "leave": 0.03, "transfer": 0.06,               # annual, per eligible employee
    "backfill": 0.85, "backfill_transfer": 0.70,   # share of departures that get a replacement req
    "fill_days": 28, "fill_days_senior": 55,       # mean business days from req open to offer accepted
    "promo_share": 0.07,                           # share of eligible employees promoted per cycle
    "internal_promo": 0.45,                        # manager leaves -> a senior report takes the role
    "rescind": 0.004, "rehire": 0.06, "contractor_req": 0.12,
    "growth_base": 115, "growth_per_year": 25, "lookahead_days": 75, "max_new_reqs_per_day": 2,
    "extend": 0.45, "convert": 0.15,               # contractor decisions (rest: contract ends)
}
GROWTH_WEIGHTS = {"Engineering": 26, "Sales": 14, "Customer Support": 13, "Risk & Compliance": 11,
                  "Data & Analytics": 8, "Product": 5, "Finance": 5, "Marketing": 5, "People": 4,
                  "Design": 3, "IT & Security": 3, "Legal": 1, "Workplace": 1}
COST_CENTERS = {"Executive": "CC-100", "Engineering": "CC-200", "IT & Security": "CC-210",
                "Data & Analytics": "CC-220", "Product": "CC-300", "Design": "CC-310",
                "Risk & Compliance": "CC-400", "Finance": "CC-500", "Legal": "CC-510", "Sales": "CC-600",
                "Marketing": "CC-610", "Customer Support": "CC-700", "People": "CC-800", "Workplace": "CC-810"}
REMOTE_SHARE = {"Customer Support": 0.45, "Sales": 0.35, "Engineering": 0.40, "Data & Analytics": 0.45}

# Notice to IT: how each kind of change reaches the desk (or doesn't).
SILENT = {"leaver": 0.15, "contract_end": 0.35, "extension": 0.10, "transfer": 0.20, "title_only": 0.30,
          "manager_change": 0.50, "leave_start": 0.25, "leave_return": 0.25, "intern_end": 0.15}
LATE = {"joiner": 0.15, "leaver": 0.15}
MISSED_JOINER = 0.06  # nobody tells IT; the manager raises an incident on day 1
WEEKLY_CAP_MIN, MAX_PER_NIGHT = 120, 2

PEOPLE_OPS = ["People Operations Coordinator", "People Operations Specialist", "HR Business Partner",
              "Senior HR Business Partner", "Head of People"]
HRBP = ["HR Business Partner", "Senior HR Business Partner", "Head of People"]
HEAD_OF_PEOPLE = ["Head of People", "Chief Operating Officer"]
GRC = ["GRC Analyst", "Senior GRC Analyst", "Chief Compliance Officer"]
IT_DIRECTOR = ["Director of IT & Security", "Chief Technology Officer & Co-founder"]
ROLE_FALLBACK = {
    "IT Support Specialist": ["Senior IT Support Specialist", *IT_DIRECTOR],
    "Security Engineer": ["Senior Security Engineer", *IT_DIRECTOR],
    "Identity & Access Management Analyst": ["Identity & Access Management Engineer", *IT_DIRECTOR],
    "Director of IT & Security": IT_DIRECTOR[1:], "HR Business Partner": HRBP[1:],
    "People Operations Coordinator": PEOPLE_OPS[1:], "Head of People": HEAD_OF_PEOPLE[1:], "GRC Analyst": GRC[1:],
    "Controller": ["Chief Financial Officer"], "Engineering Manager, Platform & SRE": ["VP of Engineering", "Chief Technology Officer & Co-founder"],
}
DEPT_HEADS = {"Finance": ["Controller", "Chief Financial Officer"], "Legal": ["General Counsel"],
              "Workplace": ["Chief Operating Officer"], "Executive": ["Chief Executive Officer & Co-founder"]}

# Job families -> apps (mirrors company/access-matrix.md) so the engine knows when a move changes access.
FAMILY_ACCESS = {
    "Software Engineering": "GitHub Jira AWS-Dev", "SRE & Platform": "GitHub Jira AWS-Dev AWS-Prod",
    "Eng Management": "GitHub Jira AWS-Prod-RO", "Data Engineering": "GitHub Jira AWS-Dev Snowflake",
    "Data Analysis": "Jira Snowflake", "Data Management": "Jira Snowflake", "Product Management": "Jira Figma",
    "Product Design": "Jira Figma", "Design Management": "Jira Figma", "IT Support": "Jira", "Identity": "Jira",
    "IT Management": "Jira", "Security Engineering": "Jira GitHub AWS-Prod-RO", "Sales": "Salesforce",
    "Sales Operations": "Salesforce", "Sales Management": "Salesforce", "Marketing": "HubSpot",
    "Marketing Management": "HubSpot", "Support": "Zendesk", "Support Management": "Zendesk",
    "Accounting": "NetSuite", "Accounts Payable": "NetSuite", "Accounts Receivable": "NetSuite",
    "Treasury": "NetSuite", "FP&A": "NetSuite Snowflake", "Accounting Management": "NetSuite NetSuite-Approver",
    "Fraud Analysis": "Snowflake", "People": "Workday", "People Management": "Workday",
}
TRANSFER_PATHS = {
    "Support": [("Sales", "Sales Development Representative"), ("Sales", "Sales Operations Analyst"),
                ("Risk & Compliance", "KYC Analyst"), ("Product", "Associate Product Manager")],
    "Sales": [("Marketing", "Marketing Specialist"), ("Sales", "Solutions Engineer")],
    "Data Analysis": [("Finance", "FP&A Analyst"), ("Risk & Compliance", "Fraud Risk Analyst"),
                      ("Product", "Product Manager")],
    "Software Engineering": [("Product", "Technical Product Manager"), ("Data & Analytics", "Data Engineer"),
                             ("IT & Security", "Security Engineer"), ("Engineering", "Site Reliability Engineer")],
    "Marketing": [("Sales", "Sales Development Representative")],
    "Compliance": [("Risk & Compliance", "GRC Analyst"), ("Risk & Compliance", "Fraud Risk Analyst")],
    "Accounts Payable": [("Finance", "Staff Accountant")], "Accounting": [("Finance", "FP&A Analyst")],
    "Sales Operations": [("Finance", "FP&A Analyst")], "Product Design": [("Marketing", "Brand Designer")],
    "People": [("Workplace", "Workplace Coordinator")], "Workplace": [("People", "People Operations Coordinator")],
}
CONVERT_TITLE = {"Frontend Engineer": "Software Engineer II", "Data Engineer": "Data Engineer",
                 "Support Specialist": "Support Specialist", "Content Writer": "Content Marketing Manager",
                 "Data Annotation Specialist": "Data Analyst", "Security Consultant": "Security Engineer"}

FIRST = ("Aaliyah Abena Adrian Akira Alejandro Amani Ana Andre Anjali Arash Ari Asha Aurora Ayesha Bao Beatriz "
         "Bianca Camila Chidi Chloe Cyrus Dalia Daniela Dev Diana Elijah Emil Emma Farah Felix Gabriel Gemma Hamza "
         "Harper Hiro Ibrahim Iris Isabel Jamal Javier Jin Joanna Jordan Kai Kamala Karim Keanu Kenji Kiara Laila "
         "Leila Liam Lina Luca Lucia Mateo Mei Mira Nadia Naveen Nia Nikhil Nora Obinna Olga Omari Pablo Petra "
         "Priscilla Rafi Rania Rohan Rosa Ruth Salma Samir Sanjay Sara Selena Seo-yeon Shira Soren Talia Tomas "
         "Tyler Valentina Wen Xavier Yara Yasmin Yuki Zara Ziggy").split()
LAST = ("Abara Achebe Alvarez Amari Arslan Asante Bakshi Bellamy Brandt Calloway Castellanos Chandra Cheng Ciccone "
        "Dagher Dalton Delacroix Diallo Dimitrov Duarte Ekwueme Ellison Farrow Ferreira Galloway Gonzaga Haidari "
        "Halvorsen Ibarra Ikeda Ivanova Jaramillo Kaczmarek Kapoor Kimura Kowal Lacroix Lindgren Lund Macedo "
        "Maldonado Marquez Mbeki Mirza Molnar Nakashima Navarro Nwachukwu Obuya Ochoa Okonkwo Ostrowski Paredes "
        "Pereira Quint Rahimi Ramaswamy Rasmussen Rhee Rocha Rourke Sadiq Salgado Serrano Shapiro Sorensen Tadesse "
        "Takeda Thibault Toussaint Uchenna Valencia Varga Vasquez Wainwright Weller Whitfield Yamamoto Yilmaz "
        "Zamora Zielinski").split() + ["O'Neill", "Núñez", "García-López", "Ó Briain", "Søndergaard", "Nguyễn"]
NICKNAMES = {"Alexander": "Alex", "Katherine": "Kate", "Elizabeth": "Liz", "Michael": "Mike",
             "Christopher": "Chris", "Rebecca": "Becca", "Oluwaseun": "Seun", "Abdulrahman": "Abdul",
             "Jonathan": "Jon", "Benjamin": "Ben", "Margaret": "Maggie", "Nicholas": "Nick",
             "Samantha": "Sam", "Victoria": "Tori", "Theodore": "Teddy", "Gabriela": "Gabi",
             "Muhammad": "Mo", "Anastasia": "Ana", "José": "Pepe", "Zoë": "Zoe"}


# ---------------------------------------------------------------- date helpers
def d(s): return date.fromisoformat(s) if s else None
def iso(x): return x.isoformat() if x else ""
def is_bd(x): return x.weekday() < 5 and x not in HOLIDAYS
def quiet(x): return any(a <= x <= b for a, b in QUIET)


def add_bd(x, n):
    while not is_bd(x):
        x += timedelta(days=1)
    while n > 0:
        x += timedelta(days=1)
        if is_bd(x):
            n -= 1
    return x


def sub_bd(x, n):
    while not is_bd(x):
        x -= timedelta(days=1)
    while n > 0:
        x -= timedelta(days=1)
        if is_bd(x):
            n -= 1
    return x


def start_monday(x):
    x += timedelta(days=(7 - x.weekday()) % 7)
    while quiet(x) or quiet(x + timedelta(days=4)):
        x += timedelta(days=7)
    return x + timedelta(days=1) if x in HOLIDAYS else x


def add_months_friday(x, months):
    m, y = x.month - 1 + months, x.year
    y, m = y + m // 12, m % 12 + 1
    day = min(x.day, [31, 29 if y % 4 == 0 else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1])
    out = date(y, m, day)
    while out.weekday() != 4 or out in HOLIDAYS:
        out -= timedelta(days=1)
    return out


def quarter(x): return f"{x.year}Q{(x.month - 1) // 3 + 1}"
def seal(obj): return base64.b64encode(json.dumps(obj, ensure_ascii=False).encode()).decode()
def unseal(s): return json.loads(base64.b64decode(s).decode())


def fold(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z\-]", "", s)


# ---------------------------------------------------------------- the company
class Company:
    def __init__(self, root=REPO):
        self.root = Path(root)
        self.p_emp = self.root / "hr/employees.csv"
        self.p_events = self.root / "hr/events.csv"
        self.p_catalog = self.root / "hr/job-catalog.csv"
        self.p_state = self.root / "ops/workforce-state.json"
        self.p_desk = self.root / "ops/desk-state.json"
        self.eol = {x: "\r\n" if b"\r\n" in x.read_bytes() else "\n" for x in (self.p_emp, self.p_events, self.p_catalog)}
        self.people = list(csv.DictReader(open(self.p_emp, newline="", encoding="utf-8")))
        self.by_id = {p["employee_id"]: p for p in self.people}
        self.events = list(csv.DictReader(open(self.p_events, newline="", encoding="utf-8")))
        self.catalog = list(csv.DictReader(open(self.p_catalog, newline="", encoding="utf-8")))
        raw = json.loads(self.p_state.read_text())
        self.state = raw
        self.notices = [dict(unseal(n["sealed"]), id=n["id"]) for n in raw.get("notifications", [])]
        self.plan = unseal(raw["plan_sealed"]) if raw.get("plan_sealed") else {}
        self.salt = unseal(raw["salt_sealed"]) if raw.get("salt_sealed") else "hiampay"
        self.desk = json.loads(self.p_desk.read_text()) if self.p_desk.exists() else {}
        self.cc = dict(COST_CENTERS, **self.state.get("extra_cost_centers", {}))
        self.weights = dict(GROWTH_WEIGHTS, **self.state.get("growth_weights", {}))
        self.snapshots, self.today, self.keep_files = [], None, True

    # ------------------------------------------------------------ serialization
    def dump_csv(self, rows, fields, eol="\n"):
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=fields, lineterminator=eol, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
        return buf.getvalue()

    def dump_state(self):
        st = dict(self.state)
        st["notifications"] = [{"id": n["id"], "sealed": seal({k: v for k, v in n.items() if k != "id"})}
                               for n in self.notices]
        st["plan_sealed"] = seal(self.plan)
        return json.dumps(st, indent=2, ensure_ascii=False) + "\n"

    def files(self):
        return {self.p_emp: self.dump_csv(self.people, FIELDS, self.eol[self.p_emp]),
                self.p_events: self.dump_csv(self.events, EVENT_FIELDS, self.eol[self.p_events]),
                self.p_catalog: self.dump_csv(self.catalog, CATALOG_FIELDS, self.eol[self.p_catalog]),
                self.p_state: self.dump_state()}

    def checkpoint(self, message):
        self.snapshots.append((message, self.files() if self.keep_files else None))

    def persist(self, commit=False):
        if commit:
            for message, files in self.snapshots:
                for path, text in files.items():
                    path.write_bytes(text.encode("utf-8"))
                self.git("add", *[str(p.relative_to(self.root)) for p in files])
                if self.git("diff", "--cached", "--quiet", check=False).returncode:
                    self.git("commit", "-q", "-m", message)
        for path, text in self.files().items():
            path.write_bytes(text.encode("utf-8"))

    def git(self, *args, check=True):
        return subprocess.run(["git", *args], cwd=self.root, check=check, capture_output=True, text=True)

    # ------------------------------------------------------------ lookups
    def name(self, p): return f"{p['preferred_name']} {p['legal_last_name']}"
    def active(self): return [p for p in self.people if p["status"] == "Active"]
    def live(self): return [p for p in self.people if p["status"] in ("Active", "Leave", "Pending Start")]

    def cat(self, title, dept=None):
        rows = [r for r in self.catalog if r["job_title"] == title]
        return next((r for r in rows if r["department"] == dept), rows[0] if rows else None)

    def has_role(self, title, dept):
        return any(r["job_title"] == title and r["department"] == dept for r in self.catalog)

    def family(self, title, dept=None):
        base = re.sub(r" \(Contractor.*\)$", "", title)
        row = self.cat(title, dept) or self.cat(base, dept)
        return row["job_family"] if row else ""

    def track(self, p):
        row = self.cat(p["job_title"], p["department"])
        return row["track"] if row else ("Contractor" if p["worker_type"] == "Contractor" else "IC")

    def level(self, p):
        row = self.cat(p["job_title"], p["department"])
        return int(row["level"]) if row else 2

    def access(self, title, dept=None): return FAMILY_ACCESS.get(self.family(title, dept), "")

    def holders(self, titles, statuses=("Active",)):
        return [p for p in self.people if p["job_title"] in titles and p["status"] in statuses]

    def who(self, titles):
        titles = [titles] if isinstance(titles, str) else list(titles)
        for t in list(titles):
            titles += [x for x in ROLE_FALLBACK.get(t, []) if x not in titles]
        row = self.cat(titles[0])
        if row and row["reports_to"]:
            titles += [x for x in row["reports_to"].split(";") if x not in titles]
        for t in titles:
            h = self.holders([t])
            if h:
                return sorted(h, key=lambda p: p["employee_id"])[0]
        return self.by_id[CEO]

    def dept_head(self, dept):
        for t in DEPT_HEADS.get(dept, []):
            if self.holders([t]):
                return self.holders([t])[0]
        heads = [p for p in self.active() if p["department"] == dept and self.track(p) == "Head"]
        return heads[0] if heads else self.by_id[CEO]

    def reports(self, mid, statuses=("Active", "Leave", "Pending Start")):
        return [p for p in self.people if p["manager_id"] == mid and p["status"] in statuses]

    def pick_manager(self, title, dept, rng, prefer=None):
        if prefer and self.by_id.get(prefer, {}).get("status") == "Active":
            return prefer
        row = self.cat(title, dept)
        titles = [t for t in (row["reports_to"].split(";") if row and row["reports_to"] else [])]
        h = sorted(self.holders(titles), key=lambda p: p["employee_id"])
        if h:
            return rng.choice(h)["employee_id"]
        return self.dept_head(dept)["employee_id"]

    def tenure(self, p, on): return (on - d(p["start_date"])).days if p["start_date"] else 0

    def in_role(self, p, on):
        since = self.state.setdefault("role_since", {}).get(p["employee_id"]) or p["start_date"]
        return (on - d(since)).days

    def next_id(self):
        return f"HP{max(int(p['employee_id'][2:]) for p in self.people) + 1}"

    def seq(self, kind, prefix):
        s = self.state.setdefault("seq", {})
        s[kind] = s.get(kind, 0) + 1
        return f"{prefix}-{s[kind]:04d}"

    def upn(self, p): return f"{fold(p['preferred_name'])}.{fold(p['legal_last_name'])}"

    def rng(self, on):
        h = hashlib.sha256(f"{self.salt}|{iso(on)}".encode()).hexdigest()
        return random.Random(int(h[:16], 16))

    # ------------------------------------------------------------ protection
    def protected(self, on):
        prot = set(NEVER_LEAVE)
        if on < SEED_PROTECT_UNTIL and self.desk.get("seed_findings_sealed"):
            text = json.dumps(unseal(self.desk["seed_findings_sealed"]))
            prot |= set(re.findall(r"HP\d{5}", text))
            names = set(re.findall(r"[a-z]+\.[a-z]+", text))
            prot |= {p["employee_id"] for p in self.people if self.upn(p) in names}
        for t in self.desk.get("tickets", []):
            if (on - d(t["date"])).days <= 21:
                prot |= set(t.get("people", []))
        for n in self.notices:
            if n["status"] == "pending":
                prot |= set(n["people"])
        rg = self.plan.get("reorg")
        if rg and d(rg["freeze_from"]) <= on <= d(rg["freeze_to"]):
            prot |= {p["employee_id"] for p in self.reorg_members()}
        return prot

    def core_ok(self, pid, on):
        if pid not in CORE:
            return True
        return on >= CORE_FROM and quarter(on) not in self.state.setdefault("core_departures", {})

    # ------------------------------------------------------------ recording
    def event(self, on, etype, ids, summary, effective=None):
        eid = self.seq("event", "EV")
        self.events.append({"event_id": eid, "recorded_on": iso(on), "effective_on": iso(effective or on),
                            "event_type": etype, "employee_ids": ";".join(ids), "summary": summary})
        return eid

    def notice(self, on, kind, archetype, people, events, due, *, typ="REQ", priority="P3", requester=None,
               channel="Service portal", effort=30, deadline=None, silent=False, summary="", notes="",
               labels=(), cap_exempt=False):
        n = {"id": self.seq("notice", "N"), "created": iso(on), "kind": kind, "archetype": archetype,
             "people": list(people), "events": list(events), "due": iso(max(due, on)), "type": typ,
             "priority": priority, "requester": requester or {"role": PEOPLE_OPS}, "channel": channel,
             "effort_min": effort, "deadline": deadline or "", "silent": silent, "summary": summary,
             "notes": notes, "labels": list(labels), "cap_exempt": cap_exempt or priority == "P1",
             "status": "silent" if silent else "pending", "issue": None}
        self.notices.append(n)
        return n

    def hr(self, p, on, change, **fields):
        p.update(fields)
        p["last_hr_change"] = f"{iso(on)}: {change}"

    def commit_msg(self, text, ids):
        return f"HRIS: {text} ({', '.join(ids)})"

    # ------------------------------------------------------------ the nightly run
    def run(self, until):
        last = d(self.state.get("last_run")) or until - timedelta(days=1)
        day = last + timedelta(days=1)
        while day <= until:
            self.run_day(day)
            day += timedelta(days=1)

    def run_day(self, on):
        self.today = on
        self.state["last_run"] = iso(on)
        before = len(self.snapshots)
        rng = self.rng(on)
        self.apply_pending(on)
        self.flip_starts(on)
        self.flip_terminations(on, rng)
        if is_bd(on):
            q = 0.4 if quiet(on) else 1.0
            self.reorg(on, rng)
            self.promotion_cycle(on, rng)
            self.intern_offers(on, rng)
            self.contractor_decisions(on, rng)
            self.intern_decisions(on, rng)
            self.rescinds(on, rng)
            self.attrition(on, rng, q)
            self.leaves(on, rng, q)
            self.transfers(on, rng, q)
            self.fill_reqs(on, rng, q)
            self.open_growth_reqs(on, rng)
        runs = self.state.setdefault("runs", [])
        runs.append({"date": iso(on), "hr_changes": len(self.snapshots) - before,
                     "open_reqs": len(self.state.get("requisitions", []))})
        self.state["runs"] = runs[-30:]

    # --- scheduled changes -------------------------------------------------
    def apply_pending(self, on):
        keep = []
        for item in self.state.get("pending", []):
            if d(item["date"]) > on:
                keep.append(item)
                continue
            p = self.by_id[item["employee_id"]]
            if item["action"] == "return" and p["status"] == "Leave":
                self.hr(p, on, "Return from leave", status="Active")
                self.event(on, "leave_return", [p["employee_id"]], f"{self.name(p)} returned from leave")
                self.checkpoint(self.commit_msg(f"Return from leave - {self.name(p)}", [p["employee_id"]]))
            elif item["action"] == "apply" and p["status"] != "Terminated":
                self.hr(p, on, item["change"], **item["fields"])
                if "job_title" in item["fields"] or "department" in item["fields"]:
                    self.state.setdefault("role_since", {})[p["employee_id"]] = iso(on)
                self.event(on, item["event_type"], [p["employee_id"]], item["summary"])
                self.checkpoint(self.commit_msg(item["summary"], [p["employee_id"]]))
        self.state["pending"] = keep

    def flip_starts(self, on):
        for p in self.people:
            if p["status"] == "Pending Start" and d(p["start_date"]) <= on:
                self.hr(p, on, "Hire effective (first day)", status="Active")
                self.event(on, "start", [p["employee_id"]], f"{self.name(p)} started as {p['job_title']}")
                self.checkpoint(self.commit_msg(f"First day - {self.name(p)}", [p["employee_id"]]))
                self.move_waiting_reports(p, on)

    def flip_terminations(self, on, rng):
        for p in self.people:
            if p["status"] in ("Active", "Leave") and p["end_date"] and d(p["end_date"]) < on:
                ttype = p["termination_type"] or {"Contractor": "Contract End", "Intern": "Internship End"}.get(
                    p["worker_type"], "Voluntary")
                self.hr(p, d(p["end_date"]), f"Termination effective ({ttype.lower()})",
                        status="Terminated", termination_type=ttype)
                self.event(on, "termination_effective", [p["employee_id"]],
                           f"{self.name(p)} left ({ttype.lower()}, last day {p['end_date']})", d(p["end_date"]))
                self.checkpoint(self.commit_msg(f"Termination effective - {self.name(p)}", [p["employee_id"]]))
                self.manager_departure(p, on, rng)
                self.owner_vacancy(p, on)

    # --- org ripple effects ------------------------------------------------
    def manager_departure(self, gone, on, rng):
        reps = self.reports(gone["employee_id"])
        if not reps:
            return
        boss = gone["manager_id"] if self.by_id.get(gone["manager_id"], {}).get("status") == "Active" else CEO
        req = next((r for r in self.state.get("requisitions", []) if r.get("backfill_for") == gone["employee_id"]), None)
        cands = sorted([r for r in reps if r["status"] == "Active" and r["worker_type"] == "Employee"
                        and self.track(r) == "IC" and self.level(r) >= 3 and self.tenure(r, on) >= 540
                        and r["employee_id"] not in self.protected(on)],
                       key=lambda r: (-self.level(r), r["start_date"]))
        if self.track(gone) in ("Manager", "Head") and cands and rng.random() < RATES["internal_promo"]:
            c, old_title = cands[0], cands[0]["job_title"]
            self.hr(c, on, f"Promotion to {gone['job_title']} (from {old_title})", job_title=gone["job_title"],
                    manager_id=boss, department=gone["department"], cost_center=gone["cost_center"])
            self.state.setdefault("role_since", {})[c["employee_id"]] = iso(on)
            ev = self.event(on, "promotion", [c["employee_id"]],
                            f"{self.name(c)} promoted to {c['job_title']} (backfill for {self.name(gone)})")
            self.checkpoint(self.commit_msg(f"Promotion - {self.name(c)} to {c['job_title']}", [c["employee_id"]]))
            changed = self.access(old_title, c["department"]) != self.access(c["job_title"], c["department"])
            self.notice(on, "promotion", "JML-04", [c["employee_id"]], [ev], add_bd(on, rng.randint(0, 2)),
                        requester={"employee_id": boss}, channel="Email", effort=35, labels=["mover"],
                        summary=f"{self.name(c)} promoted into {c['job_title']} after {self.name(gone)} left",
                        notes=("IC to people manager: access changes with the job family. " if changed else "")
                        + f"Old role: {old_title}. Their former peers now report to them.")
            if req:
                req.update(job_title=old_title, manager_id=c["employee_id"], reason=f"Backfill for {c['employee_id']}")
            new_mgr, interim = c["employee_id"], False
            reps = [r for r in reps if r is not c]
        else:
            new_mgr, interim = boss, True
            if req:
                req["reports_waiting"] = [r["employee_id"] for r in reps]
                req["interim"] = boss
        if not reps:
            return
        for r in reps:
            r["manager_id"] = new_mgr
            r["last_hr_change"] = f"{iso(on)}: Manager change to {self.name(self.by_id[new_mgr])}" + (" (interim)" if interim else "")
        ids = [r["employee_id"] for r in reps]
        ev = self.event(on, "manager_change", ids, f"{len(ids)} report(s) of {self.name(gone)} moved to "
                        f"{self.name(self.by_id[new_mgr])}" + (" (interim)" if interim else ""))
        self.checkpoint(self.commit_msg(f"Manager change - reports of {self.name(gone)}", ids))
        self.notice(on, "manager_change", "JML-11", ids, [ev], add_bd(on, rng.randint(1, 4)), priority="P4",
                    requester={"role": HRBP}, channel="Email", effort=15 + 3 * len(ids), labels=["mover", "hygiene"],
                    silent=rng.random() < SILENT["manager_change"],
                    summary=f"Manager attribute update for {len(ids)} people after {self.name(gone)} left",
                    notes="Manager drives access-review reviewers and approvals; update the manager attribute.")

    def move_waiting_reports(self, hire, on):
        for req in self.state.get("filled", []):
            if req.get("hire") != hire["employee_id"] or not req.get("reports_waiting"):
                continue
            moved = [self.by_id[i] for i in req["reports_waiting"]
                     if self.by_id[i]["status"] in ("Active", "Leave") and self.by_id[i]["manager_id"] == req.get("interim")]
            req["reports_waiting"] = []
            if not moved:
                continue
            for r in moved:
                r["manager_id"] = hire["employee_id"]
                r["last_hr_change"] = f"{iso(on)}: Manager change to {self.name(hire)}"
            ids = [r["employee_id"] for r in moved]
            ev = self.event(on, "manager_change", ids, f"{len(ids)} report(s) moved to new manager {self.name(hire)}")
            self.checkpoint(self.commit_msg(f"Manager change - team moves to {self.name(hire)}", ids))
            rng = self.rng(on + timedelta(days=9999))
            self.notice(on, "manager_change", "JML-11", ids, [ev], add_bd(on, 1), priority="P4",
                        requester={"role": HRBP}, channel="Email", effort=15, labels=["mover", "hygiene"],
                        silent=rng.random() < SILENT["manager_change"],
                        summary=f"Team now reports to new manager {self.name(hire)}")

    def owner_vacancy(self, p, on):
        if p["employee_id"] not in CORE:
            return
        self.notice(on, "owner_vacancy", "GOV-08", [p["employee_id"]], [], add_bd(on, 5), typ="AUD",
                    requester={"role": GRC}, channel="Email", effort=40, labels=["access-review", "hygiene"],
                    summary=f"{self.name(p)} ({p['job_title']}) has left: groups, apps and approvals they owned need a new owner",
                    notes="Check company/access-model.md owner/approver columns, PIM approvers and access-review reviewers. "
                          f"Current holder of the role (or interim) is the new owner: use `workforce.py who`.")

    # --- people events -----------------------------------------------------
    def open_req(self, on, dept, title, manager, reason, worker_type="Employee", backfill_for=None):
        self.state.setdefault("requisitions", []).append(
            {"req": self.seq("req", "R"), "opened": iso(on), "department": dept, "job_title": title,
             "manager_id": manager, "worker_type": worker_type, "reason": reason, "backfill_for": backfill_for,
             "reports_waiting": [], "interim": None})

    def attrition(self, on, rng, q):
        prot = self.protected(on)
        month = {1: 1.4, 2: 1.4, 7: 0.9, 8: 0.9, 12: 0.6}.get(on.month, 1.0)
        for p in sorted(self.active(), key=lambda p: p["employee_id"]):
            if (p["employee_id"] in prot or p["worker_type"] != "Employee" or p["end_date"]
                    or self.tenure(p, on) < 30 or not self.core_ok(p["employee_id"], on)):
                continue
            dm = {"Customer Support": 1.5, "Sales": 1.4, "Executive": 0.4}.get(p["department"], 1.0)
            dm *= 0.7 if self.track(p) == "Head" else 1.0
            pv = RATES["voluntary"] / 252 * month * dm * q
            pi = RATES["involuntary"] / 252 * (1.6 if self.tenure(p, on) < 365 else 1.0) * q
            pi *= 0.5 if p["employee_id"] in CORE else 1.0
            if on in LIGHT_DAYS:
                pi = 0
            r = rng.random()
            if r < pi:
                self.fire(p, on, rng)
            elif r < pi + pv:
                self.resign(p, on, rng)

    def resign(self, p, on, rng):
        notice_days = rng.choices([10, 5, 15], [70, 20, 10])[0]
        last = add_bd(on, notice_days)
        self.hr(p, on, f"Resignation submitted (last day {iso(last)})", end_date=iso(last), termination_type="Voluntary")
        ev = self.event(on, "resignation", [p["employee_id"]], f"{self.name(p)} ({p['job_title']}) resigned, last day {iso(last)}", last)
        if p["employee_id"] in CORE:
            self.state.setdefault("core_departures", {})[quarter(on)] = p["employee_id"]
        if rng.random() < RATES["backfill"]:
            self.open_req(on, p["department"], p["job_title"], p["manager_id"], f"Backfill for {p['employee_id']}",
                          backfill_for=p["employee_id"])
        self.checkpoint(self.commit_msg(f"Resignation - {self.name(p)}, last day {iso(last)}", [p["employee_id"]]))
        roll = rng.random()
        silent = roll < SILENT["leaver"]
        late = not silent and roll < SILENT["leaver"] + LATE["leaver"]
        due = add_bd(last, rng.randint(1, 3)) if late else min(add_bd(on, rng.randint(1, 3)), sub_bd(last, 1))
        self.notice(on, "leaver", "JML-05", [p["employee_id"]], [ev], due, requester={"role": PEOPLE_OPS},
                    deadline=f"{iso(last)} 17:00 ET", silent=silent, labels=["leaver"], effort=30,
                    summary=f"Voluntary leaver: {self.name(p)}, last day {iso(last)}",
                    notes=("Notice reached IT after the last day. " if late else "")
                    + ("Has direct reports. " if self.reports(p["employee_id"]) else "")
                    + ("Core persona: their approvals and group ownership move to whoever covers the role. " if p["employee_id"] in CORE else ""))

    def fire(self, p, on, rng):
        self.hr(p, on, "Terminated (involuntary)", status="Terminated", end_date=iso(on), termination_type="Involuntary")
        ev = self.event(on, "termination", [p["employee_id"]], f"{self.name(p)} ({p['job_title']}) terminated (involuntary)")
        if p["employee_id"] in CORE:
            self.state.setdefault("core_departures", {})[quarter(on)] = p["employee_id"]
        if rng.random() < RATES["backfill"] - 0.05:
            self.open_req(on, p["department"], p["job_title"], p["manager_id"], f"Backfill for {p['employee_id']}",
                          backfill_for=p["employee_id"])
        self.checkpoint(self.commit_msg(f"Involuntary termination - {self.name(p)}", [p["employee_id"]]))
        privileged = any(k in self.access(p["job_title"], p["department"]) for k in ("AWS-Prod", "Approver")) \
            or p["department"] == "IT & Security"
        self.notice(on, "leaver_involuntary", "JML-06", [p["employee_id"]], [ev], on, typ="REQ", priority="P1",
                    requester={"role": HEAD_OF_PEOPLE}, channel="Teams call", effort=30, labels=["leaver"],
                    deadline="within 1 hour of notice",
                    summary=f"Involuntary termination happening now: {self.name(p)} ({p['job_title']})",
                    notes=("Holds privileged or production access: remove that first. " if privileged else "")
                    + "Meeting with the employee is in progress; disable, revoke sessions, then remove access.")
        self.manager_departure(p, on, rng)
        self.owner_vacancy(p, on)

    def leaves(self, on, rng, q):
        prot = self.protected(on)
        for p in sorted(self.active(), key=lambda p: p["employee_id"]):
            if (p["employee_id"] in prot or p["worker_type"] != "Employee" or p["end_date"]
                    or self.tenure(p, on) < 180 or not self.core_ok(p["employee_id"], on)):
                continue
            if rng.random() >= RATES["leave"] / 252 * q:
                continue
            parental = rng.random() < 0.5
            weeks = rng.randint(12, 16) if parental else rng.randint(4, 14)
            ret = start_monday(on + timedelta(weeks=weeks))
            kind = "Parental leave" if parental else "Leave of absence"
            self.hr(p, on, f"{kind} start (expected return {iso(ret)})", status="Leave")
            ev = self.event(on, "leave_start", [p["employee_id"]], f"{self.name(p)} started {kind.lower()}, back {iso(ret)}")
            self.state.setdefault("pending", []).append({"date": iso(ret), "employee_id": p["employee_id"], "action": "return"})
            self.checkpoint(self.commit_msg(f"{kind} start - {self.name(p)}", [p["employee_id"]]))
            long = (ret - on).days > 90
            self.notice(on, "leave_start", "JML-09", [p["employee_id"]], [ev], add_bd(on, rng.randint(0, 1)),
                        priority="P3", effort=20, labels=["mover"], silent=rng.random() < SILENT["leave_start"],
                        summary=f"{kind} starting for {self.name(p)} (back {iso(ret)})",
                        notes="Leave longer than 90 days: standard says disable the account. " if long else
                        "Standard: account stays enabled, privileged access removed during leave.")
            self.notice(on, "leave_return", "JML-09", [p["employee_id"]], [], sub_bd(ret, rng.randint(1, 3)),
                        priority="P3", effort=15, labels=["mover"], silent=rng.random() < SILENT["leave_return"],
                        deadline=f"{iso(ret)} 09:00 ET", summary=f"{self.name(p)} returns from leave {iso(ret)}")

    def transfers(self, on, rng, q):
        prot = self.protected(on)
        for p in sorted(self.active(), key=lambda p: p["employee_id"]):
            fam = self.family(p["job_title"], p["department"])
            if (p["employee_id"] in prot or p["worker_type"] != "Employee" or p["end_date"] or fam not in TRANSFER_PATHS
                    or self.in_role(p, on) < 365 or self.track(p) != "IC" or not self.core_ok(p["employee_id"], on)):
                continue
            if rng.random() >= RATES["transfer"] / 252 * q:
                continue
            options = [(dp, t) for dp, t in TRANSFER_PATHS[fam] if self.has_role(t, dp) and t != p["job_title"]]
            if not options:
                continue
            dept, title = rng.choice(options)
            old_dept, old_title, old_mgr = p["department"], p["job_title"], p["manager_id"]
            mgr = self.pick_manager(title, dept, rng)
            self.hr(p, on, f"Transfer from {old_dept} ({old_title}) to {dept} ({title})", job_title=title,
                    department=dept, cost_center=self.cc[dept], manager_id=mgr)
            self.state.setdefault("role_since", {})[p["employee_id"]] = iso(on)
            ev = self.event(on, "transfer", [p["employee_id"]], f"{self.name(p)} moved from {old_dept} ({old_title}) to {dept} ({title})")
            if rng.random() < RATES["backfill_transfer"]:
                self.open_req(on, old_dept, old_title, old_mgr, f"Backfill for {p['employee_id']} (transfer)")
            self.checkpoint(self.commit_msg(f"Transfer - {self.name(p)} to {dept} ({title})", [p["employee_id"]]))
            self.notice(on, "transfer", "JML-04", [p["employee_id"]], [ev], add_bd(on, rng.randint(0, 2)),
                        requester={"employee_id": mgr}, channel="Slack #it-help", effort=40, labels=["mover"],
                        silent=rng.random() < SILENT["transfer"],
                        summary=f"Transfer: {self.name(p)} from {old_dept} to {dept} as {title}",
                        notes=f"Old access ({self.access(old_title, old_dept) or 'birthright only'}) must come off; "
                              f"new role needs {self.access(title, dept) or 'birthright only'}.")

    def promotion_cycle(self, on, rng):
        if on not in PROMO_CYCLES:
            return
        prot = self.protected(on) - set(CORE)  # core personas can be promoted
        elig = [p for p in sorted(self.active(), key=lambda p: p["employee_id"])
                if p["worker_type"] == "Employee" and not p["end_date"] and p["employee_id"] not in prot
                and p["employee_id"] != PLAYER and self.in_role(p, on) >= 365
                and (self.cat(p["job_title"], p["department"]) or {}).get("next_title")]
        k = max(2, round(len(elig) * RATES["promo_share"]))
        chosen = []
        pool = list(elig)
        while pool and len(chosen) < k:
            w = [self.in_role(p, on) for p in pool]
            c = rng.choices(pool, w)[0]
            chosen.append(c)
            pool.remove(c)
        batch, batch_ev, quiet_ones = [], [], []
        for p in chosen:
            old = p["job_title"]
            new = self.cat(old, p["department"])["next_title"]
            fields = {"job_title": new}
            row = self.cat(new, p["department"])
            mgr = self.by_id.get(p["manager_id"])
            if row and row["reports_to"] and mgr and mgr["job_title"] not in row["reports_to"].split(";") \
                    and mgr["employee_id"] != self.dept_head(p["department"])["employee_id"]:
                fields["manager_id"] = self.pick_manager(new, p["department"], rng)
            self.hr(p, on, f"Promotion to {new} (from {old})", **fields)
            self.state.setdefault("role_since", {})[p["employee_id"]] = iso(on)
            ev = self.event(on, "promotion", [p["employee_id"]], f"{self.name(p)} promoted to {new} (from {old})")
            self.checkpoint(self.commit_msg(f"Promotion - {self.name(p)} to {new}", [p["employee_id"]]))
            if self.access(old, p["department"]) != self.access(new, p["department"]) or "manager_id" in fields:
                self.notice(on, "promotion", "JML-04", [p["employee_id"]], [ev], add_bd(on, rng.randint(0, 2)),
                            requester={"employee_id": p["manager_id"]}, channel="Email", effort=25, labels=["mover"],
                            summary=f"Promotion: {self.name(p)} to {new}",
                            notes=("New manager: " + self.name(self.by_id[p["manager_id"]]) + ". ") if "manager_id" in fields else
                            "Role family changes, so access changes.")
            elif rng.random() < SILENT["title_only"]:
                quiet_ones.append((p, ev))
            else:
                batch.append(p["employee_id"])
                batch_ev.append(ev)
        due = add_bd(on, rng.randint(1, 3))
        if batch:
            self.notice(on, "promotion_batch", "JML-04", batch, batch_ev, due, priority="P4",
                        requester={"role": HRBP}, channel="Email", effort=10 + 5 * len(batch), labels=["mover", "hygiene"],
                        summary=f"{on:%B} promotion cycle: {len(batch)} title change(s)",
                        notes="Title-only changes: same job family, so no access change, but jobTitle must match HR.")
        for p, ev in quiet_ones:
            self.notice(on, "promotion_batch", "JML-04", [p["employee_id"]], [ev], due, priority="P4", silent=True,
                        requester={"role": HRBP}, effort=10, labels=["mover", "hygiene"],
                        summary=f"Left off the HRBP's promotion list: {self.name(p)}")
        self.player_promotion(on)

    def player_promotion(self, on):
        p = self.by_id[PLAYER]
        if on < date(2027, 9, 1) or p["job_title"] != "Identity & Access Management Analyst" or p["status"] != "Active":
            return
        writeups = [f for f in (self.root / "tickets").glob("*.md") if re.match(r"^\d+-.+\.md$", f.name)]
        if len(writeups) < 30:
            return
        new = "Identity & Access Management Engineer"
        self.hr(p, on, f"Promotion to {new} (from {p['job_title']})", job_title=new)
        self.state.setdefault("role_since", {})[PLAYER] = iso(on)
        ev = self.event(on, "promotion", [PLAYER], f"{self.name(p)} promoted to {new}")
        self.checkpoint(self.commit_msg(f"Promotion - {self.name(p)} to {new}", [PLAYER]))
        self.notice(on, "promotion", "JML-04", [PLAYER], [ev], add_bd(on, 1), priority="P4",
                    requester={"role": IT_DIRECTOR}, channel="Teams call", effort=20, labels=["mover"],
                    summary=f"Your promotion to {new}: update your own record",
                    notes=f"Earned with {len(writeups)} write-ups. He must not approve or grant his own access: "
                          "any adm- role change is approved by the Director of IT & Security (no self-approval).")

    def contractor_decisions(self, on, rng):
        decided = self.state.setdefault("contract_decided", {})
        for p in sorted(self.active(), key=lambda p: p["employee_id"]):
            if p["worker_type"] != "Contractor" or not p["end_date"] or decided.get(p["employee_id"]) == p["end_date"]:
                continue
            end = d(p["end_date"])
            if end < on or on < sub_bd(end, 15):
                continue
            decided[p["employee_id"]] = p["end_date"]
            sponsor = {"employee_id": p["manager_id"]} if self.by_id.get(p["manager_id"], {}).get("status") == "Active" \
                else {"role": [self.dept_head(p["department"])["job_title"]]}
            r = rng.random()
            base = re.sub(r" \(Contractor.*\)$", "", p["job_title"])
            if r < RATES["extend"]:
                new_end = add_months_friday(end, rng.choice([3, 6]))
                self.hr(p, on, f"Contract extended to {iso(new_end)}", end_date=iso(new_end))
                ev = self.event(on, "contract_extension", [p["employee_id"]], f"{self.name(p)} contract extended to {iso(new_end)}")
                self.checkpoint(self.commit_msg(f"Contract extension - {self.name(p)} to {iso(new_end)}", [p["employee_id"]]))
                self.notice(on, "extension", "JML-07", [p["employee_id"]], [ev], add_bd(on, rng.randint(0, 2)),
                            requester=sponsor, channel="Email", effort=15, labels=["leaver"],
                            silent=rng.random() < SILENT["extension"], deadline=f"{iso(end)} 17:00 ET",
                            summary=f"Contractor extension: {self.name(p)} through {iso(new_end)}",
                            notes="Extension needs the sponsor's approval and the updated HR end date (both now exist).")
            elif r < RATES["extend"] + RATES["convert"] and base in CONVERT_TITLE:
                title, start = CONVERT_TITLE[base], start_monday(end + timedelta(days=1))
                nid = self.next_id()
                new = {k: "" for k in FIELDS}
                new.update(employee_id=nid, legal_first_name=p["legal_first_name"], legal_last_name=p["legal_last_name"],
                           preferred_name=p["preferred_name"], job_title=title, department=p["department"],
                           cost_center=p["cost_center"], manager_id=self.pick_manager(title, p["department"], rng, p["manager_id"]),
                           work_location=p["work_location"], worker_type="Employee", start_date=iso(start),
                           status="Pending Start", last_hr_change=f"{iso(on)}: Offer accepted (conversion from contractor {p['employee_id']})")
                self.people.append(new)
                self.by_id[nid] = new
                ev = self.event(on, "hire", [nid, p["employee_id"]], f"Contractor {self.name(p)} converting to employee "
                                f"({title}) as {nid}, starts {iso(start)}", start)
                self.checkpoint(self.commit_msg(f"Offer accepted - {self.name(p)} converts to employee", [nid, p["employee_id"]]))
                self.notice(on, "conversion", "JML-08", [nid, p["employee_id"]], [ev], sub_bd(start, 5),
                            requester={"role": PEOPLE_OPS}, effort=40, labels=["joiner", "mover"],
                            deadline=f"{iso(start)} 09:00 ET",
                            summary=f"Contractor to employee: {self.name(p)} starts as {title} on {iso(start)}",
                            notes=f"Same person: HR issued a new employee ID ({nid}) and ends contractor record "
                                  f"{p['employee_id']} on {p['end_date']}. One person, one account; contractor-only access must not carry over.")
            else:
                self.notice(on, "contract_end", "JML-07", [p["employee_id"]], [], sub_bd(end, rng.randint(0, 3)),
                            requester=sponsor, channel="Email", effort=25, labels=["leaver"],
                            silent=rng.random() < SILENT["contract_end"], deadline=f"{iso(end)} 17:00 ET",
                            summary=f"Contract ending: {self.name(p)}, last day {iso(end)}")

    def intern_offers(self, on, rng):
        plan = self.plan.get("intern_cohort")
        if not plan:
            return
        for o in plan["offers"]:
            if o["date"] != iso(on) or o.get("done"):
                continue
            o["done"] = True
            start, end = d(plan["start"]), d(plan["end"])
            p = self.new_person(rng, o["title"], o["department"], self.pick_manager(o["title"], o["department"], rng),
                                "Intern", start, on, end)
            ev = self.event(on, "hire", [p["employee_id"]], f"Intern offer accepted: {self.name(p)}, {o['title']}, starts {iso(start)}", start)
            self.checkpoint(self.commit_msg(f"Offer accepted - {self.name(p)} ({o['title']})", [p["employee_id"]]))
            nid = self.state.get("cohort_notice")
            n = next((x for x in self.notices if x["id"] == nid), None)
            if n:
                n["people"].append(p["employee_id"])
                n["events"].append(ev)
                n["effort_min"] = 30 + 10 * len(n["people"])
            else:
                n = self.notice(on, "intern_cohort", "JML-01", [p["employee_id"]], [ev], d(plan["notice_due"]), typ="PRJ",
                                requester={"role": ["Recruiter", "Senior Recruiter"] + PEOPLE_OPS}, effort=40,
                                deadline=f"{plan['start']} 09:00 ET", labels=["joiner", "automation"], cap_exempt=True,
                                summary=f"Summer intern cohort starts {plan['start']}",
                                notes=f"Interns: All Staff + department group, employeeType Intern, accounts expire {plan['end']}. "
                                      "A batch: good place to script creation from HR.")
                self.state["cohort_notice"] = n["id"]

    def intern_decisions(self, on, rng):
        done = self.state.setdefault("intern_decided", {})
        rate = self.plan.get("intern_cohort", {}).get("conversion_rate", 0.25)
        for p in sorted(self.active(), key=lambda p: p["employee_id"]):
            if p["worker_type"] != "Intern" or not p["end_date"] or p["employee_id"] in done:
                continue
            end = d(p["end_date"])
            if end < on or on < sub_bd(end, 5):
                continue
            done[p["employee_id"]] = iso(on)
            title = {"Software Engineering Intern": "Software Engineer", "Data Analytics Intern": "Data Analyst",
                     "Product Design Intern": "Product Designer", "Finance Intern": "Staff Accountant"}.get(p["job_title"])
            if title and rng.random() < rate:
                eff = start_monday(end + timedelta(days=1))
                self.hr(p, on, f"Full-time offer accepted ({title}, effective {iso(eff)})", end_date="")
                ev = self.event(on, "intern_conversion", [p["employee_id"]], f"{self.name(p)} accepted a full-time offer as {title}", eff)
                self.state.setdefault("pending", []).append(
                    {"date": iso(eff), "employee_id": p["employee_id"], "action": "apply", "event_type": "conversion",
                     "change": "Conversion to full-time", "summary": f"Conversion to full-time - {self.name(p)} ({title})",
                     "fields": {"worker_type": "Employee", "job_title": title}})
                self.checkpoint(self.commit_msg(f"Full-time offer accepted - {self.name(p)}", [p["employee_id"]]))
                self.notice(on, "intern_conversion", "JML-08", [p["employee_id"]], [ev], add_bd(on, 1),
                            requester={"employee_id": p["manager_id"]}, channel="Slack #it-help", effort=30,
                            labels=["mover"], deadline=f"{iso(eff)} 09:00 ET",
                            summary=f"Intern to full-time: {self.name(p)} becomes {title} on {iso(eff)}",
                            notes="employeeType changes Intern to Employee; the account must no longer expire at the internship end date.")
            else:
                self.notice(on, "intern_end", "JML-07", [p["employee_id"]], [], sub_bd(end, 1),
                            requester={"employee_id": p["manager_id"]}, channel="Email", effort=20, labels=["leaver"],
                            silent=rng.random() < SILENT["intern_end"], deadline=f"{iso(end)} 17:00 ET",
                            summary=f"Internship ending: {self.name(p)}, last day {iso(end)}")

    def rescinds(self, on, rng):
        planted = set(self.state.get("planted", []))
        for p in sorted(self.people, key=lambda p: p["employee_id"]):
            if p["status"] != "Pending Start" or p["employee_id"] in planted or p["worker_type"] == "Intern":
                continue
            days = (d(p["start_date"]) - on).days
            if not 1 <= days <= 7 or rng.random() >= RATES["rescind"]:
                continue
            self.hr(p, on, "Offer withdrawn before start", status="Terminated", end_date=iso(on), termination_type="Offer Withdrawn")
            ev = self.event(on, "offer_withdrawn", [p["employee_id"]], f"{self.name(p)} withdrew before their {p['start_date']} start")
            self.open_req(on, p["department"], p["job_title"], p["manager_id"], f"Reopened: {p['employee_id']} withdrew")
            self.checkpoint(self.commit_msg(f"Offer withdrawn - {self.name(p)}", [p["employee_id"]]))
            self.notice(on, "rescind", "JML-12", [p["employee_id"]], [ev], on, priority="P2", requester={"role": PEOPLE_OPS},
                        channel="Email", effort=20, labels=["joiner", "leaver"],
                        summary=f"New hire {self.name(p)} won't be starting after all",
                        notes="If the account was already created (it should be by now), it must be disabled and kept out of groups.")

    # --- hiring -------------------------------------------------------------
    def headcount(self):
        return sum(1 for p in self.live() if p["worker_type"] != "Intern")

    def target(self, on):
        days = max(0, (on - date(2026, 12, 15)).days)
        return RATES["growth_base"] + RATES["growth_per_year"] * days / 381

    def open_growth_reqs(self, on, rng):
        reqs = self.state.setdefault("requisitions", [])
        for _ in range(RATES["max_new_reqs_per_day"]):
            if self.headcount() + len(reqs) >= self.target(on + timedelta(days=RATES["lookahead_days"])):
                return
            depts = sorted(self.weights)
            dept = rng.choices(depts, [self.weights[x] for x in depts])[0]
            rows = [r for r in self.catalog if r["department"] == dept and int(r["hire_weight"] or 0) > 0]
            if not rows:
                continue
            emp_rows = [r for r in rows if r["track"] != "Contractor"]
            con_rows = [r for r in rows if r["track"] == "Contractor"]
            use = con_rows if con_rows and rng.random() < RATES["contractor_req"] else emp_rows
            row = rng.choices(use, [int(r["hire_weight"]) for r in use])[0]
            mgr = self.pick_manager(row["job_title"], dept, rng)
            self.open_req(on, dept, row["job_title"], mgr, "Growth",
                          worker_type="Contractor" if row["track"] == "Contractor" else "Employee")

    def fill_reqs(self, on, rng, q):
        reqs = self.state.setdefault("requisitions", [])
        for req in list(reqs):
            row = self.cat(req["job_title"], req["department"]) or {}
            days = RATES["fill_days_senior"] if row.get("track") in ("Head", "Exec", "Manager") else RATES["fill_days"]
            if rng.random() >= q / days:
                continue
            reqs.remove(req)
            self.hire(req, on, rng)

    def hire(self, req, on, rng):
        start = start_monday(on + timedelta(days=14 + rng.randint(0, 21)))
        mgr = self.pick_manager(req["job_title"], req["department"], rng, req["manager_id"])
        if req["manager_id"] and self.by_id.get(req["manager_id"], {}).get("status") != "Active" and req.get("interim"):
            mgr = req["interim"] if self.by_id[req["interim"]]["status"] == "Active" else mgr
        end = add_months_friday(start, rng.choice([3, 6])) if req["worker_type"] == "Contractor" else None
        former = [p for p in self.people if p["status"] == "Terminated" and p["termination_type"] == "Voluntary"
                  and p["department"] == req["department"] and p["end_date"]
                  and 60 <= (on - d(p["end_date"])).days <= 1100 and p["worker_type"] == "Employee"]
        rehire = req["worker_type"] == "Employee" and former and rng.random() < RATES["rehire"]
        if rehire:
            p = rng.choice(sorted(former, key=lambda x: x["employee_id"]))
            prev = f"{p['job_title']}, left {p['end_date']}"
            self.hr(p, on, f"Rehire: offer accepted (previously {prev})", job_title=req["job_title"],
                    department=req["department"], cost_center=self.cc[req["department"]], manager_id=mgr,
                    start_date=iso(start), end_date="", status="Pending Start", termination_type="")
            self.state.setdefault("role_since", {})[p["employee_id"]] = iso(start)
        else:
            p = self.new_person(rng, req["job_title"], req["department"], mgr, req["worker_type"], start, on, end)
        collide = [x for x in self.people if x is not p and self.upn(x) == self.upn(p)]
        ev = self.event(on, "rehire" if rehire else "hire", [p["employee_id"]],
                        f"Offer accepted: {self.name(p)}, {p['job_title']} ({p['department']}), starts {iso(start)}", start)
        self.checkpoint(self.commit_msg(f"Offer accepted - {self.name(p)}, {p['job_title']}", [p["employee_id"]]))
        if req.get("reports_waiting"):
            req["hire"] = p["employee_id"]
            self.state.setdefault("filled", []).append(req)
        roll = rng.random()
        notes = []
        if collide:
            notes.append(f"Username collision with {', '.join(x['employee_id'] + ' (' + x['status'] + ')' for x in collide)}: naming standard applies.")
        if p["legal_first_name"] != p["preferred_name"]:
            notes.append("Legal and preferred first names differ: UPN uses the preferred name.")
        if fold(p["legal_last_name"]) != p["legal_last_name"].lower():
            notes.append("Surname has accents or punctuation: UPN must be plain lowercase ASCII.")
        if p["worker_type"] == "Contractor":
            notes.append(f"Contractor via staffing agency: sponsor is the manager, end date {p['end_date']}.")
        if rehire:
            notes.append(f"Rehire of a former employee ({prev}): old access must not come back.")
        arche = "JML-10" if rehire else "JML-03" if collide else "JML-01"
        dl = f"{iso(start)} 09:00 ET"
        if roll < MISSED_JOINER:
            self.notice(on, "joiner_missed", "JML-14", [p["employee_id"]], [ev], start, typ="INC", priority="P2",
                        requester={"employee_id": mgr}, channel="Slack #it-help", effort=35, labels=["joiner"],
                        deadline="today", summary=f"New hire {self.name(p)} started today and can't sign in",
                        notes="Nobody told IT this person was starting. " + " ".join(notes))
        elif roll < MISSED_JOINER + LATE["joiner"]:
            self.notice(on, "joiner", "JML-02" if arche == "JML-01" else arche, [p["employee_id"]], [ev],
                        start - timedelta(days=1), priority="P2", requester={"employee_id": mgr}, channel="Slack #it-help",
                        effort=30, labels=["joiner"], deadline=dl,
                        summary=f"New hire starting tomorrow: {self.name(p)} ({p['job_title']})", notes=" ".join(notes))
        else:
            self.notice(on, "joiner", arche, [p["employee_id"]], [ev], sub_bd(start, rng.randint(5, 10)),
                        requester={"role": PEOPLE_OPS}, effort=30, labels=["joiner"], deadline=dl,
                        summary=f"New hire: {self.name(p)}, {p['job_title']}, starts {iso(start)}", notes=" ".join(notes))

    def new_person(self, rng, title, dept, mgr, worker_type, start, on, end=None):
        last = rng.choice([p["legal_last_name"] for p in self.people]) if rng.random() < 0.3 else rng.choice(LAST)
        if rng.random() < 0.1:
            legal, pref = rng.choice(sorted(NICKNAMES.items()))
        else:
            legal = pref = rng.choice(FIRST)
        loc = REMOTE if rng.random() < REMOTE_SHARE.get(dept, 0.25) else HQ
        p = {k: "" for k in FIELDS}
        p.update(employee_id=self.next_id(), legal_first_name=legal, legal_last_name=last, preferred_name=pref,
                 job_title=title, department=dept, cost_center=self.cc[dept], manager_id=mgr, work_location=loc,
                 worker_type=worker_type, start_date=iso(start), end_date=iso(end) if end else "",
                 status="Pending Start", last_hr_change=f"{iso(on)}: Offer accepted")
        self.people.append(p)
        self.by_id[p["employee_id"]] = p
        return p

    # --- re-org -------------------------------------------------------------
    def reorg_members(self):
        rg = self.plan.get("reorg")
        if not rg:
            return []
        lead = self.holders([rg["lead_title"], rg["lead_new_title"]], ("Active", "Leave"))
        out = list(lead)
        for l in lead:
            out += [p for p in self.reports(l["employee_id"]) if p["department"] == rg["from_department"]]
        out += [p for p in self.live() if p["job_title"] in rg["move_titles"]]
        return out

    def reorg(self, on, rng):
        rg = self.plan.get("reorg")
        if not rg:
            return
        if iso(on) == rg["announce"] and not rg.get("announced"):
            rg["announced"] = True
            members = self.reorg_members()
            self.notice(on, "reorg", "JML-13", [p["employee_id"] for p in members], [], on, typ="PRJ",
                        requester={"role": IT_DIRECTOR}, channel="Email", effort=90, labels=["mover", "automation"],
                        cap_exempt=True, deadline=f"{rg['effective']} 09:00 ET",
                        summary=f"Org announcement: new {rg['new_department']} department on {rg['effective']}",
                        notes=rg["brief"])
        if iso(on) == rg["effective"] and not rg.get("applied"):
            rg["applied"] = True
            members = self.reorg_members()
            lead = next((p for p in members if p["job_title"] == rg["lead_title"] and p["status"] in ("Active", "Leave")), None)
            self.cc[rg["new_department"]] = rg["cost_center"]
            self.state.setdefault("extra_cost_centers", {})[rg["new_department"]] = rg["cost_center"]
            boss = self.who(rg["lead_reports_to"])["employee_id"]
            for p in members:
                fields = {"department": rg["new_department"], "cost_center": rg["cost_center"]}
                if lead and p is lead:
                    fields.update(job_title=rg["lead_new_title"], manager_id=boss)
                elif lead and p["job_title"] in rg["move_titles"]:
                    fields["manager_id"] = lead["employee_id"]
                self.hr(p, on, f"Re-org: moved to {rg['new_department']}", **fields)
            self.catalog = [r for r in self.catalog if not (r["job_title"] in rg["move_titles"]
                                                             and r["department"] == rg["move_titles_from"])]
            for row in rg["catalog_add"]:
                self.catalog.append(row)
            for k, v in rg["growth_weights"].items():
                self.weights[k] = v
                self.state.setdefault("growth_weights", {})[k] = v
            ids = [p["employee_id"] for p in members]
            ev = self.event(on, "reorg", ids, f"Re-org: {rg['new_department']} department created ({len(ids)} people)")
            self.checkpoint(self.commit_msg(f"Re-org - {rg['new_department']} created ({len(ids)} records)", ids[:3] + (["..."] if len(ids) > 3 else [])))
            self.notice(on, "reorg_effective", "JML-13", ids, [ev], on, typ="CHG", priority="P2",
                        requester={"role": IT_DIRECTOR}, channel="Slack #it-help", effort=45, labels=["mover"],
                        cap_exempt=True, summary=f"{rg['new_department']} is live in HR today",
                        notes="HR records changed this morning. Dynamic groups keyed on department now evaluate differently.")

    # ------------------------------------------------------------ ticket engine interface
    def person_brief(self, pid):
        p = self.by_id[pid]
        m = self.by_id.get(p["manager_id"])
        return {"employee_id": pid, "name": self.name(p), "username_hint": self.upn(p), "job_title": p["job_title"],
                "department": p["department"], "manager": self.name(m) if m else "", "worker_type": p["worker_type"],
                "status": p["status"], "start_date": p["start_date"], "end_date": p["end_date"],
                "work_location": p["work_location"], "last_hr_change": p["last_hr_change"]}

    def resolve(self, req):
        if "employee_id" in req:
            p = self.by_id[req["employee_id"]]
            if p["status"] != "Active":
                p = self.by_id.get(p["manager_id"]) or self.by_id[CEO]
                if p["status"] != "Active":
                    p = self.by_id[CEO]
        else:
            p = self.who(req["role"])
        return {"employee_id": p["employee_id"], "name": self.name(p), "title": p["job_title"], "department": p["department"]}

    def week_minutes(self, on):
        monday = on - timedelta(days=on.weekday())
        return sum(int(t.get("effort_min") or 0) for t in self.desk.get("tickets", [])
                   if t.get("lifecycle") and monday <= d(t["date"]) <= on and not t.get("cap_exempt"))

    def due(self, on):
        pend = sorted([n for n in self.notices if n["status"] == "pending" and d(n["due"]) <= on],
                      key=lambda n: (n["priority"] != "P1", n["priority"], n["deadline"] or "9", n["due"], n["id"]))
        used, count, now, later = self.week_minutes(on), 0, [], []
        for n in pend:
            if n["cap_exempt"] or (count < MAX_PER_NIGHT and used + n["effort_min"] <= WEEKLY_CAP_MIN):
                if not n["cap_exempt"]:
                    used += n["effort_min"]
                    count += 1
                item = {k: v for k, v in n.items() if k not in ("silent", "status", "issue")}
                item["requester"] = self.resolve(n["requester"])
                item["people_detail"] = [self.person_brief(x) for x in n["people"] if x in self.by_id]
                now.append(item)
            else:
                later.append({k: n[k] for k in ("id", "archetype", "priority", "due", "deadline", "summary")})
        return {"business_date": iso(on), "weekly_cap_min": WEEKLY_CAP_MIN, "week_minutes_used_before": self.week_minutes(on),
                "open_tonight": now, "deferred": later}

    def drift(self, on):
        out = []
        for n in self.notices:
            if n["status"] == "silent" and (on - d(n["due"])).days >= 10:
                out.append({"id": n["id"], "kind": n["kind"], "summary": n["summary"], "due": n["due"],
                            "people": [self.person_brief(x) for x in n["people"] if x in self.by_id]})
        return {"business_date": iso(on), "undiscovered": out}

    # ------------------------------------------------------------ pulse & org chart
    def pulse(self, on):
        live = self.live()
        active = [p for p in live if p["status"] == "Active"]
        leave = [p for p in live if p["status"] == "Leave"]
        pending = [p for p in live if p["status"] == "Pending Start"]
        reqs = self.state.get("requisitions", [])
        month = iso(on)[:7]
        ev_m = [e for e in self.events if e["effective_on"][:7] == month and e["effective_on"] <= iso(on)]
        since = [e for e in self.events if e["effective_on"] >= "2026-12-07" and e["effective_on"] <= iso(on)]

        def count(evs, kinds):
            return sum(len(e["employee_ids"].split(";")) if e["event_type"] == "reorg" else 1 for e in evs if e["event_type"] in kinds)
        J, M = ("start",), ("promotion", "transfer", "intern_conversion", "conversion", "reorg")
        L = ("termination_effective", "termination")
        recent = sorted([e for e in self.events if e["recorded_on"] <= iso(on)], key=lambda e: (e["recorded_on"], e["event_id"]))[-6:]
        lines = [
            "<!-- PULSE:START -->",
            f"**{len(active)} active · {len(leave)} on leave · {len(pending)} starting soon · {len(reqs)} open roles** · as of {on:%b %d, %Y}",
            "",
            "| | This month | Since the desk opened (Dec 7, 2026) |",
            "|---|---|---|",
            f"| Joiners (first days) | {count(ev_m, J)} | {count(since, J)} |",
            f"| Movers (promotions, transfers, conversions) | {count(ev_m, M)} | {count(since, M)} |",
            f"| Leavers | {count(ev_m, L)} | {count(since, L)} |",
            "",
            "Latest HR changes:",
            "",
        ]
        lines += [f"- {d(e['recorded_on']):%b %d}: {e['summary']}" for e in reversed(recent)]
        lines += ["", "Full feed: [`hr/events.csv`](hr/events.csv) · org chart: [`hr/org-chart.md`](hr/org-chart.md) · "
                  "rules: [`hr/workforce-plan.md`](hr/workforce-plan.md)", "<!-- PULSE:END -->"]
        readme = self.root / "README.md"
        text = readme.read_text()
        block = "\n".join(lines)
        if "<!-- PULSE:START -->" in text:
            text = re.sub(r"<!-- PULSE:START -->.*?<!-- PULSE:END -->", lambda _: block, text, flags=re.S)
            readme.write_text(text)
        (self.root / "hr/org-chart.md").write_text(self.org_chart(on))

    def org_chart(self, on):
        live = self.live()
        out = ["# Hiam Pay Org Chart", "",
               f"_Generated by `ops/workforce.py` from [`employees.csv`](employees.csv) on {on:%b %d, %Y}. Don't edit by hand._", "",
               "## Key contacts", "", "Who holds each role the desk deals with today. If a role is vacant, the interim is shown.", "",
               "| Role | Person | In role since |", "|---|---|---|"]
        roles = ["Chief Executive Officer & Co-founder", "Chief Technology Officer & Co-founder", "Chief Financial Officer",
                 "Chief Operating Officer", "General Counsel", "Executive Assistant to the CEO", "Director of IT & Security",
                 "IT Support Specialist", "Security Engineer", "Identity & Access Management Analyst", "Head of People",
                 "HR Business Partner", "People Operations Coordinator", "Chief Compliance Officer", "GRC Analyst",
                 "Controller", "VP of Engineering", "Engineering Manager, Platform & SRE", "Head of Data", "Design Lead",
                 "Sales Operations Manager", "Head of Marketing", "Director of Customer Support"]
        rs = self.state.get("role_since", {})
        for r in roles:
            h = self.holders([r], ("Active", "Leave"))
            if h:
                for p in sorted(h, key=lambda p: p["employee_id"]):
                    extra = " (on leave)" if p["status"] == "Leave" else ""
                    out.append(f"| {r} | {self.name(p)}{extra} | {rs.get(p['employee_id']) or p['start_date']} |")
            else:
                alt = self.who(r)
                out.append(f"| {r} | _Vacant_ (interim: {self.name(alt)}, {alt['job_title']}) | |")
        out += ["", "## Headcount by department", "", "| Department | Active | On leave | Starting soon | Open roles |", "|---|---|---|---|---|"]
        reqs = Counter(r["department"] for r in self.state.get("requisitions", []))
        depts = sorted({p["department"] for p in live} | set(reqs))
        for dp in depts:
            c = Counter(p["status"] for p in live if p["department"] == dp)
            out.append(f"| {dp} | {c['Active']} | {c['Leave']} | {c['Pending Start']} | {reqs[dp]} |")
        out += ["", "## Management chain", "", "People managers only, with their number of direct reports.", "", "```mermaid", "graph TD"]
        mgrs = [p for p in live if p["status"] in ("Active", "Leave") and self.reports(p["employee_id"])]
        for p in sorted(mgrs, key=lambda p: p["employee_id"]):
            n = len(self.reports(p["employee_id"]))
            out.append(f'  {p["employee_id"]}["{self.name(p)}<br/>{p["job_title"]}<br/>{n} reports"]')
        ids = {p["employee_id"] for p in mgrs}
        for p in sorted(mgrs, key=lambda p: p["employee_id"]):
            if p["manager_id"] in ids:
                out.append(f'  {p["manager_id"]} --> {p["employee_id"]}')
        out += ["```", ""]
        return "\n".join(out)

    # ------------------------------------------------------------ checks
    def validate(self):
        errs = []
        ids = Counter(p["employee_id"] for p in self.people)
        errs += [f"duplicate id {i}" for i, c in ids.items() if c > 1]
        for p in self.people:
            pid = p["employee_id"]
            if p["status"] not in ("Active", "Pending Start", "Leave", "Terminated"):
                errs.append(f"{pid} bad status {p['status']}")
            if p["worker_type"] not in ("Employee", "Contractor", "Intern"):
                errs.append(f"{pid} bad worker_type")
            if p["department"] not in self.cc:
                errs.append(f"{pid} unknown department {p['department']}")
            elif p["cost_center"] != self.cc[p["department"]]:
                errs.append(f"{pid} cost center {p['cost_center']} != {self.cc[p['department']]}")
            if p["status"] != "Terminated" and pid != CEO:
                m = self.by_id.get(p["manager_id"])
                if not m:
                    errs.append(f"{pid} missing manager")
                elif m["status"] == "Terminated":
                    errs.append(f"{pid} reports to terminated {m['employee_id']}")
                elif m["employee_id"] == pid:
                    errs.append(f"{pid} manages self")
            if p["status"] == "Terminated" and not (p["end_date"] and p["termination_type"]):
                errs.append(f"{pid} terminated without end_date/termination_type")
            if p["worker_type"] in ("Contractor", "Intern") and p["status"] != "Terminated" and not p["end_date"] \
                    and not any(x["employee_id"] == pid and x["action"] == "apply" for x in self.state.get("pending", [])):
                errs.append(f"{pid} {p['worker_type']} without end_date")
        for p in self.people:  # cycles
            seen, cur = set(), p
            while cur and cur["manager_id"] and cur["employee_id"] not in seen:
                seen.add(cur["employee_id"])
                cur = self.by_id.get(cur["manager_id"])
            if cur and cur["employee_id"] in seen and cur["manager_id"]:
                errs.append(f"manager cycle at {p['employee_id']}")
                break
        return errs


# ---------------------------------------------------------------- CLI
def today_et(): return datetime.now(ET).date()


def simulate(until, start=None):
    tmp = Path(tempfile.mkdtemp())
    for sub in ("hr", "ops", "tickets"):
        shutil.copytree(REPO / sub, tmp / sub)
    shutil.copy(REPO / "README.md", tmp / "README.md")
    co = Company(tmp)
    co.keep_files = False
    desk = co.desk
    day = d(co.state["last_run"]) + timedelta(days=1)
    stats, monthly, heads = Counter(), defaultdict(Counter), {}
    opened, deferred_days = [], 0
    while day <= until:
        co.run_day(day)
        due = co.due(day)
        for n in due["open_tonight"]:
            desk.setdefault("tickets", []).append({"issue": 0, "date": iso(day), "people": n["people"],
                                                   "lifecycle": n["id"], "effort_min": n["effort_min"],
                                                   "cap_exempt": n["cap_exempt"]})
            for x in co.notices:
                if x["id"] == n["id"]:
                    x["status"] = "ticketed"
            opened.append((day, n))
        deferred_days += bool(due["deferred"])
        heads[iso(day)[:7]] = co.headcount()
        day += timedelta(days=1)
    for e in co.events:
        if e["recorded_on"] > co.state.get("sim_from", "2026-12-15"):
            stats[e["event_type"]] += 1
            monthly[e["recorded_on"][:7]][e["event_type"]] += 1
    notices = [n for n in co.notices if n["created"] > "2026-12-15"]
    silent = [n for n in notices if n["silent"]]
    print(f"Simulated through {until}. Headcount (excl. interns) by month: " +
          ", ".join(f"{k}: {v}" for k, v in heads.items()))
    print("\nHR events recorded:", dict(stats))
    print("\nBy month (offers / starts / resignations / firings / promotions / transfers / leave / other):")
    for m, c in sorted(monthly.items()):
        other = sum(c.values()) - sum(c[k] for k in ("hire", "start", "resignation", "termination", "promotion", "transfer", "leave_start", "termination_effective"))
        print(f"  {m}: {c['hire']:>2} / {c['start']:>2} / {c['resignation']:>2} / {c['termination']:>2} / {c['promotion']:>2} / {c['transfer']:>2} / {c['leave_start']:>2} / {other:>2}")
    by_kind = Counter(n["kind"] for n in notices)
    print(f"\nNotices to IT: {len(notices)} ({len(silent)} silent = {len(silent) / max(1, len(notices)):.0%})", dict(by_kind))
    tm = defaultdict(lambda: [0, 0])
    for day_, n in opened:
        tm[iso(day_)[:7]][0] += 1
        tm[iso(day_)[:7]][1] += n["effort_min"]
    print("Lifecycle tickets opened per month (count, minutes):", {k: tuple(v) for k, v in sorted(tm.items())})
    print(f"Nights with something deferred by the weekly cap: {deferred_days}")
    print("Core departures:", co.state.get("core_departures"))
    print("Validation:", co.validate() or "OK")
    return co


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "due", "drift", "pulse", "validate"):
        s = sp.add_parser(name)
        s.add_argument("--date", type=d, default=None)
        if name == "run":
            s.add_argument("--commit", action="store_true")
    for name in ("mark", "found"):
        s = sp.add_parser(name)
        s.add_argument("ids", nargs="+")
        s.add_argument("--issue", type=int, required=True)
    s = sp.add_parser("who")
    s.add_argument("title")
    s = sp.add_parser("simulate")
    s.add_argument("--until", type=d, required=True)
    a = ap.parse_args()
    on = getattr(a, "date", None) or today_et()

    if a.cmd == "simulate":
        simulate(a.until)
        return
    co = Company()
    if a.cmd == "run":
        before = co.state.get("last_run")
        co.run(on)
        co.persist(commit=a.commit)
        co.pulse(on)
        if a.commit:
            co.git("add", "README.md", "hr/org-chart.md", "hr/events.csv", "hr/employees.csv", "hr/job-catalog.csv",
                   "ops/workforce-state.json")
            if co.git("diff", "--cached", "--quiet", check=False).returncode:
                co.git("commit", "-q", "-m", f"workforce: {iso(on)} run")
        changes = [m for m, _ in co.snapshots if m.startswith("HRIS:")]
        print(json.dumps({"business_date": iso(on), "from": before, "hr_changes": changes,
                          "validation": co.validate()}, indent=2))
    elif a.cmd == "due":
        print(json.dumps(co.due(on), indent=2, ensure_ascii=False))
    elif a.cmd == "drift":
        print(json.dumps(co.drift(on), indent=2, ensure_ascii=False))
    elif a.cmd in ("mark", "found"):
        hit = [n for n in co.notices if n["id"] in a.ids]
        for n in hit:
            n["status"] = "ticketed" if a.cmd == "mark" else "found"
            n["issue"] = a.issue
        co.p_state.write_text(co.dump_state())
        print(json.dumps({"updated": [n["id"] for n in hit], "issue": a.issue}))
    elif a.cmd == "who":
        p = co.who(a.title)
        print(json.dumps(co.person_brief(p["employee_id"]), indent=2))
    elif a.cmd == "pulse":
        co.pulse(on)
    elif a.cmd == "validate":
        errs = co.validate()
        print("\n".join(errs) or "OK")
        sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
