#!/usr/bin/env bash
set -euo pipefail

CASE_ID="${1:-case-myrizzume}"
NEW_STATUS="${2:-in_progress}"
TITLE="${3:-MyRizzume}"
URL="${4:-https://myrizzume.me}"
TODAY="$(date -u +%Y-%m-%d)"
REPORT_PATH="research/case-studies/reports/${CASE_ID}.md"

# 1. Scaffold report from template if it does not exist yet
if [ ! -f "$REPORT_PATH" ]; then
  cp research/case-studies/report-template.md "$REPORT_PATH"
  sed -i '' "s|{{TITLE}}|${TITLE}|g" "$REPORT_PATH"
  sed -i '' "s|{{CASE_ID}}|${CASE_ID}|g" "$REPORT_PATH"
  sed -i '' "s|{{URL}}|${URL}|g" "$REPORT_PATH"
  sed -i '' "s|{{STATUS}}|${NEW_STATUS}|g" "$REPORT_PATH"
  sed -i '' "s|{{DATE}}|${TODAY}|g" "$REPORT_PATH"
  echo "Scaffolded $REPORT_PATH"
fi

# 2. Update status in cases.json for the matching case block using python3
python3 - <<PY
import json
from pathlib import Path

p = Path("research/case-studies/cases.json")
data = json.loads(p.read_text(encoding="utf-8"))
for c in data["cases"]:
    if c["id"] == "${CASE_ID}":
        c["status"] = "${NEW_STATUS}"
p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

# 3. Regenerate human-readable case-progress.md
lines = [
    "# Case-Study Progress Tracker",
    "",
    f"_Last updated: ${TODAY}_",
    "",
    "| Case ID | System | Status | ORCID Eligibility | Next Action |",
    "| :--- | :--- | :--- | :--- | :--- |",
]
for c in data["cases"]:
    lines.append(f"| \`{c['id']}\` | {c['title']} | \`{c['status']}\` | \`{c['orcid_eligibility']}\` | {c['next_action']} |")
Path("research/case-studies/case-progress.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("Updated cases.json and case-progress.md")
PY
