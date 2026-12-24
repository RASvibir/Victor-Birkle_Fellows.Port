import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

try:
    from mcp.server import MCPServer
    mcp = MCPServer("case-study-steward")
except ModuleNotFoundError:
    class _NoOpMCP:
        def tool(self):
            return lambda fn: fn
        def run(self, **kwargs):
            raise RuntimeError("Install the 'mcp' package to run case_tools.py as an MCP server.")
    mcp = _NoOpMCP()

CASES_PATH = Path("research/case-studies/cases.json")
PROGRESS_PATH = Path("research/case-studies/case-progress.md")
BIB_OUT = Path("portfolio_orcid_mcp/exports/orcid_works.bib")
ORCID_ID = os.getenv("ORCID_ID", "0009-0001-5085-3496")
ORCID_PUBLIC_API_BASE = os.getenv("ORCID_PUBLIC_API_BASE", "https://pub.orcid.org/v3.0").rstrip("/")


@mcp.tool()
def list_case_progression() -> str:
    """Return the current status of all shipped-system case studies."""
    return CASES_PATH.read_text(encoding="utf-8")


@mcp.tool()
def validate_case_report(case_id: str) -> str:
    """Require the infrastructure section and two HTTPS citations under Sources/References."""
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    case = next((c for c in data["cases"] if c["id"] == case_id), None)
    if not case:
        return json.dumps({"case_id": case_id, "error": "Case not found."})
    report = Path(case["report_path"])
    if not report.exists():
        return json.dumps({"case_id": case_id, "error": f"Report missing: {report}"})
    text = report.read_text(encoding="utf-8")
    has_backend_heading = bool(
        re.search(r"^##\s+Backend API Subdomain \(Infrastructure\)\s*$", text, re.M)
    )
    sources = re.search(
        r"^##\s+(?:Sources/References|Sources|References)\s*$"
        r"(.*?)(?=^##\s+|\Z)",
        text,
        re.M | re.S,
    )
    urls = set()
    if sources:
        urls = {
            url.rstrip(".,;:")
            for url in re.findall(r"https://[^\s)\]>]+", sources.group(1))
        }
    passed = has_backend_heading and sources is not None and len(urls) >= 2
    return json.dumps({
        "case_id": case_id,
        "has_backend_api_heading": has_backend_heading,
        "has_sources_heading": sources is not None,
        "https_citation_count": len(urls),
        "ready_for_complete": passed,
    }, indent=2)


@mcp.tool()
def sync_portfolio_data() -> str:
    """Regenerate the case progress tracker and verified-only ORCID BibTeX export."""
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    today = datetime.now(timezone.utc).date().isoformat()
    lines = [
        "# Case-Study Progress Tracker",
        "",
        f"_Last updated: {today}_",
        "",
        "| Case ID | System | Status | ORCID Eligibility | Next Action |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for case in data["cases"]:
        lines.append(
            f"| `{case['id']}` | {case['title']} | `{case['status']}` | "
            f"`{case['orcid_eligibility']}` | {case['next_action']} |"
        )
    PROGRESS_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    export_verified_orcid_bibtex()
    return json.dumps({
        "case_count": len(data["cases"]),
        "progress_path": str(PROGRESS_PATH),
        "bibtex_path": str(BIB_OUT),
    }, indent=2)


@mcp.tool()
def export_verified_orcid_bibtex() -> str:
    """Export ONLY verified case studies into portfolio_orcid_mcp/exports/orcid_works.bib."""
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    verified = [c for c in data["cases"] if c.get("orcid_eligibility") == "verified"]
    blocks = [
        f"@software{{{c['id']},\n  title = {{{c['title']}}},\n  url = {{{c['url']}}},\n  note = {{{c['focus']}}}\n}}"
        for c in verified
    ]
    BIB_OUT.parent.mkdir(parents=True, exist_ok=True)
    BIB_OUT.write_text("\n\n".join(blocks) + ("\n" if blocks else ""), encoding="utf-8")
    return f"Exported {len(verified)} verified ORCID works to {BIB_OUT}."


@mcp.tool()
def audit_orcid_diff() -> str:
    """Fetch one public ORCID works snapshot and compare it with verified cases."""
    if ORCID_PUBLIC_API_BASE != "https://pub.orcid.org/v3.0":
        raise ValueError("ORCID_PUBLIC_API_BASE must be https://pub.orcid.org/v3.0.")
    endpoint = f"{ORCID_PUBLIC_API_BASE}/{ORCID_ID}/works"
    headers = {"Accept": "application/vnd.orcid+json"}
    token = os.getenv("ORCID_PUBLIC_READ_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(endpoint, headers=headers)
    try:
        with urlopen(request, timeout=20) as response:
            snapshot = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError) as exc:
        raise RuntimeError(f"Unable to fetch public ORCID works snapshot: {exc}") from exc

    registry_titles = set()
    for group in snapshot.get("group", []):
        for work in group.get("work-summary", []):
            title = work.get("title", {}).get("title", {}).get("value")
            if title:
                registry_titles.add(title.strip().casefold())

    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    verified = [case for case in data["cases"] if case.get("orcid_eligibility") == "verified"]
    missing = [case["id"] for case in verified if case["title"].strip().casefold() not in registry_titles]
    return json.dumps({
        "orcid_id": ORCID_ID,
        "snapshot_url": endpoint,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "verified_case_count": len(verified),
        "missing_verified_case_ids": missing,
    }, indent=2)


@mcp.tool()
def push_orcid_member(work_json: str, human_approval: str) -> str:
    """Publish one work only after explicit local approval and Member API credentials."""
    expected_approval = f"I approve publishing this work to ORCID {ORCID_ID}"
    if human_approval != expected_approval:
        raise PermissionError(f"Explicit confirmation must exactly match: {expected_approval}")
    token = os.getenv("ORCID_MEMBER_TOKEN")
    if not token:
        raise RuntimeError("ORCID_MEMBER_TOKEN is required for a local, human-approved Member API write.")
    api_base = os.getenv("ORCID_MEMBER_API_BASE", "https://api.orcid.org/v3.0").rstrip("/")
    if api_base != "https://api.orcid.org/v3.0":
        raise ValueError("ORCID_MEMBER_API_BASE must be https://api.orcid.org/v3.0.")
    work = json.loads(work_json)
    if not isinstance(work, dict) or not work:
        raise ValueError("work_json must contain a non-empty ORCID work object.")

    request = Request(
        f"{api_base}/{ORCID_ID}/work",
        data=json.dumps(work).encode("utf-8"),
        headers={
            "Accept": "application/vnd.orcid+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/vnd.orcid+json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            return json.dumps({
                "status": response.status,
                "location": response.headers.get("Location"),
                "orcid_id": ORCID_ID,
            }, indent=2)
    except (HTTPError, URLError) as exc:
        raise RuntimeError(f"ORCID Member API write failed: {exc}") from exc


if __name__ == "__main__":
    mcp.run(transport="stdio")
