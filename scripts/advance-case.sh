#!/usr/bin/env bash
set -euo pipefail

CASE_ID="${1:-case-myrizzume}"
NEW_STATUS="${2:-}"

python3 - "$CASE_ID" "$NEW_STATUS" <<'PY'
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, "portfolio_orcid_mcp")
import case_tools

case_id, requested_status = sys.argv[1:3]
cases_path = Path("research/case-studies/cases.json")
data = json.loads(cases_path.read_text(encoding="utf-8"))
case = next((item for item in data["cases"] if item["id"] == case_id), None)
if case is None:
    raise SystemExit(f"Unknown case ID: {case_id}")

allowed_statuses = {"proposed", "in_progress", "complete", "orcid_published"}
if requested_status and requested_status not in allowed_statuses:
    raise SystemExit(f"Invalid status: {requested_status}")
if requested_status == "orcid_published" and case["orcid_eligibility"] != "verified":
    raise SystemExit("A case must be verified before it can be marked orcid_published.")
if requested_status == "complete":
    validation = json.loads(case_tools.validate_case_report(case_id))
    if not validation.get("ready_for_complete"):
        raise SystemExit(f"Report does not meet the completion gate: {validation}")
if requested_status:
    case["status"] = requested_status

report_path = Path(case["report_path"])
today = datetime.now(timezone.utc).date().isoformat()
if not report_path.exists():
    template = Path("research/case-studies/report-template.md").read_text(encoding="utf-8")
    values = {
        "TITLE": case["title"],
        "CASE_ID": case["id"],
        "URL": case["url"],
        "STATUS": case["status"],
        "DATE": today,
    }
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(template, encoding="utf-8")
    print(f"Scaffolded {report_path}")
elif requested_status:
    report = report_path.read_text(encoding="utf-8")
    report, status_count = re.subn(
        r"(?m)^- \*\*Status:\*\* .+$",
        f"- **Status:** {case['status']}",
        report,
        count=1,
    )
    report, date_count = re.subn(
        r"(?m)^- \*\*Last Updated:\*\* .+$",
        f"- **Last Updated:** {today}",
        report,
        count=1,
    )
    if status_count != 1 or date_count != 1:
        raise SystemExit(f"Report metadata is incomplete: {report_path}")
    report_path.write_text(report, encoding="utf-8")

cases_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print(case_tools.sync_portfolio_data())
PY
