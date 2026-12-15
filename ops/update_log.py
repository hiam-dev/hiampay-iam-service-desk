"""Regenerate the ticket log in README.md from GitHub Issues labelled `ticket`.

Usage (from repo root):   python3 ops/update_log.py
Testing without GitHub:   python3 ops/update_log.py --from-json issues.json
"""
import json, re, subprocess, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
ET = ZoneInfo("America/New_York")
START, END = "<!-- TICKET-LOG:START -->", "<!-- TICKET-LOG:END -->"
TYPES = {"REQ", "INC", "CHG", "AUD", "SEC", "PRJ"}
SKIP = TYPES | {"ticket", "P1", "P2", "P3", "P4"}


def load():
    if len(sys.argv) > 2 and sys.argv[1] == "--from-json":
        return json.loads(Path(sys.argv[2]).read_text())
    # REST only: GraphQL (gh issue list) isn't available from Claude sessions.
    remote = subprocess.check_output(["git", "remote", "get-url", "origin"], cwd=ROOT, text=True).strip()
    repo = re.sub(r"(\.git)?$", "", remote.split("github.com/")[-1])
    issues, page = [], 1
    while True:
        out = subprocess.check_output(["gh", "api", f"repos/{repo}/issues?state=all&labels=ticket&per_page=100&page={page}"], cwd=ROOT)
        batch = json.loads(out)
        if not batch:
            break
        issues += [dict(number=i["number"], title=i["title"], state=i["state"].upper(), labels=i["labels"],
                        createdAt=i["created_at"], closedAt=i["closed_at"], url=i["html_url"])
                   for i in batch if "pull_request" not in i]
        page += 1
    return issues


def et_date(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(ET).strftime("%b %d") if ts else ""


def main():
    issues = sorted(load(), key=lambda i: i["number"], reverse=True)
    rows = []
    for i in issues:
        labels = [l["name"] for l in i["labels"]]
        typ = next((l for l in labels if l in TYPES), "")
        pri = next((l for l in labels if l in {"P1", "P2", "P3", "P4"}), "")
        skills = " ".join(f"`{l}`" for l in labels if l not in SKIP)
        title = re.sub(r"^\[[A-Z]{3}\]\s*", "", i["title"]).replace("|", "\\|")
        writeups = sorted((ROOT / "tickets").glob(f"{i['number']}-*.md"))
        wu = f"[write-up](tickets/{writeups[0].name})" if writeups else ""
        status = f"✅ {et_date(i['closedAt'])}" if i["state"] == "CLOSED" else "🟡 open"
        rows.append(f"| [#{i['number']}]({i['url']}) | {typ} | {pri} | {title} | {skills} | {et_date(i['createdAt'])} | {status} | {wu} |")

    closed = sum(1 for i in issues if i["state"] == "CLOSED")
    with_wu = sum(1 for r in rows if "write-up" in r)
    block = "\n".join([
        START,
        f"**{closed} resolved · {len(issues) - closed} open · {with_wu} write-ups** · updated {datetime.now(ET):%b %d, %Y}",
        "",
        "| # | Type | Pri | Ticket | Skills | Opened | Status | Write-up |",
        "|---|---|---|---|---|---|---|---|",
        *rows,
        END,
    ])
    text = README.read_text()
    text = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S)
    README.write_text(text)
    print(f"README log updated: {len(issues)} tickets")


if __name__ == "__main__":
    main()
