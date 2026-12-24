import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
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
ORCID_INTAKE_PATH = Path("research/case-studies/orcid-intake.json")
ORCID_ID = os.getenv("ORCID_ID", "0009-0001-5085-3496")
ORCID_PUBLIC_API_BASE = os.getenv("ORCID_PUBLIC_API_BASE", "https://pub.orcid.org/v3.0").rstrip("/")
ORCID_MEMBER_API_BASE = "https://api.orcid.org/v3.0"


def _fetch_public_orcid_works() -> dict:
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
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get("group"), list):
        raise RuntimeError("Public ORCID works response did not contain a valid group list.")
    return snapshot


def _url_value(value) -> str:
    if isinstance(value, dict):
        return value.get("value", "") or ""
    return value if isinstance(value, str) else ""


def _normalized_url(value: str) -> str:
    parsed = urlparse(value.strip())
    if parsed.scheme != "https" or not parsed.netloc:
        return ""
    return value.strip().rstrip("/").casefold()


def _work_summaries(snapshot: dict) -> list[dict]:
    return [
        summary
        for group in (snapshot.get("group") or [])
        for summary in (group.get("work-summary") or [])
    ]


def _summary_title(summary: dict) -> str:
    title = summary.get("title") or {}
    title = title.get("title") or {}
    value = title.get("value", "")
    return value.strip().casefold() if isinstance(value, str) else ""


def _summary_urls(summary: dict) -> set[str]:
    urls = set()
    url = _normalized_url(_url_value(summary.get("url")))
    if url:
        urls.add(url)
    external_ids = (summary.get("external-ids") or {}).get("external-id") or []
    for external_id in external_ids:
        value = external_id.get("external-id-value", "")
        external_url = _normalized_url(_url_value(external_id.get("external-id-url")))
        if isinstance(value, str) and value.startswith("https://"):
            normalized = _normalized_url(value)
            if normalized:
                urls.add(normalized)
        if external_url:
            urls.add(external_url)
    return urls


def _build_orcid_work(case: dict) -> dict:
    url = case["url"]
    if not isinstance(case.get("title"), str) or not case["title"].strip():
        raise ValueError(f"Case {case['id']} needs a non-empty title.")
    if not isinstance(case.get("focus"), str) or not case["focus"].strip():
        raise ValueError(f"Case {case['id']} needs a non-empty work description.")
    if not isinstance(url, str) or not _normalized_url(url):
        raise ValueError(f"Case {case['id']} needs a valid HTTPS canonical URL.")
    return {
        "title": {"title": {"value": case["title"]}},
        "type": "software",
        "short-description": case["focus"],
        "external-ids": {
            "external-id": [{
                "external-id-type": "uri",
                "external-id-value": url,
                "external-id-url": {"value": url},
                "external-id-relationship": "self",
            }]
        },
        "url": {"value": url},
    }


def _existing_work_match(case: dict, summaries: list[dict]) -> str | None:
    title = case["title"].strip().casefold()
    url = _normalized_url(case["url"])
    for summary in summaries:
        if title and _summary_title(summary) == title:
            return "title"
        if url and url in _summary_urls(summary):
            return "url"
    return None


def _post_orcid_work(work: dict, token: str) -> dict:
    request = Request(
        f"{ORCID_MEMBER_API_BASE}/{ORCID_ID}/work",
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
            if response.status not in {200, 201}:
                raise RuntimeError(f"ORCID Member API returned unexpected status {response.status}.")
            return {
                "status": response.status,
                "location": response.headers.get("Location"),
            }
    except (HTTPError, URLError) as exc:
        raise RuntimeError(f"ORCID Member API write failed: {exc}") from exc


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


def validate_orcid_intake() -> str:
    """Validate Gemini's pending ORCID candidates against case identity and report sources."""
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    cases = {case["id"]: case for case in data["cases"]}
    intake = json.loads(ORCID_INTAKE_PATH.read_text(encoding="utf-8"))
    if not isinstance(intake, dict) or set(intake) != {"candidates"}:
        raise ValueError("ORCID intake must contain only a candidates field.")
    if not isinstance(intake["candidates"], list):
        raise ValueError("ORCID intake candidates must be a list.")

    required_fields = {
        "case_id", "title", "canonical_url", "work_type", "short_description",
        "external_identifier", "sources", "review_status",
    }
    seen_case_ids = set()
    for index, candidate in enumerate(intake["candidates"]):
        label = f"ORCID candidate {index}"
        if not isinstance(candidate, dict) or set(candidate) != required_fields:
            raise ValueError(f"{label} has an invalid shape.")
        case_id = candidate["case_id"]
        if not isinstance(case_id, str) or case_id not in cases:
            raise ValueError(f"{label} references an unknown case.")
        if case_id in seen_case_ids:
            raise ValueError(f"ORCID intake contains duplicate case {case_id}.")
        seen_case_ids.add(case_id)

        case = cases[case_id]
        if case.get("orcid_eligibility") != "unverified":
            raise ValueError(f"ORCID candidate {case_id} must remain unverified.")
        if (
            candidate["title"] != case["title"]
            or candidate["canonical_url"] != case["url"]
            or candidate["short_description"] != case["focus"]
            or candidate["work_type"] != "software"
            or candidate["review_status"] != "pending_human_review"
        ):
            raise ValueError(f"ORCID candidate {case_id} identity or review status differs from cases.json.")
        if candidate["external_identifier"] != {
            "type": "uri",
            "value": case["url"],
            "relationship": "self",
        }:
            raise ValueError(f"ORCID candidate {case_id} has an invalid external identifier.")

        report_result = json.loads(validate_case_report(case_id))
        if not report_result.get("ready_for_complete"):
            raise ValueError(f"ORCID candidate {case_id} report does not pass validation.")
        report = Path(case["report_path"]).read_text(encoding="utf-8")
        source_section = re.search(
            r"^##\s+(?:Sources/References|Sources|References)\s*$"
            r"(.*?)(?=^##\s+|\Z)",
            report,
            re.M | re.S,
        )
        report_urls = {
            url.rstrip(".,;:").rstrip("/")
            for url in re.findall(r"https://[^\s)\]>]+", source_section.group(1))
        } if source_section else set()

        sources = candidate["sources"]
        if not isinstance(sources, list) or len(sources) < 2:
            raise ValueError(f"ORCID candidate {case_id} requires at least two report sources.")
        source_urls = []
        for source in sources:
            if (
                not isinstance(source, dict)
                or set(source) != {"title", "url", "accessed"}
                or not all(
                    isinstance(source.get(key), str) and source[key].strip()
                    for key in ("title", "url", "accessed")
                )
            ):
                raise ValueError(f"ORCID candidate {case_id} contains a malformed source.")
            parsed_url = urlparse(source["url"])
            if parsed_url.scheme != "https" or not parsed_url.netloc:
                raise ValueError(f"ORCID candidate {case_id} source URLs must use HTTPS.")
            if source["url"].rstrip("/") not in report_urls:
                raise ValueError(f"ORCID candidate {case_id} source URL is absent from its report.")
            try:
                if datetime.strptime(source["accessed"], "%Y-%m-%d").date().isoformat() != source["accessed"]:
                    raise ValueError("Access date must use YYYY-MM-DD.")
            except ValueError as exc:
                raise ValueError(
                    f"ORCID candidate {case_id} source access dates must use YYYY-MM-DD."
                ) from exc
            source_urls.append(source["url"].rstrip("/"))
        if len(set(source_urls)) < 2:
            raise ValueError(f"ORCID candidate {case_id} requires two distinct HTTPS sources.")

    return json.dumps({
        "candidate_count": len(intake["candidates"]),
        "candidate_case_ids": sorted(seen_case_ids),
        "review_status": "pending_human_review",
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
    endpoint = f"{ORCID_PUBLIC_API_BASE}/{ORCID_ID}/works"
    snapshot = _fetch_public_orcid_works()
    summaries = _work_summaries(snapshot)
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    verified = [case for case in data["cases"] if case.get("orcid_eligibility") == "verified"]
    missing = [
        case["id"]
        for case in verified
        if _existing_work_match(case, summaries) is None
    ]
    return json.dumps({
        "orcid_id": ORCID_ID,
        "snapshot_url": endpoint,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "verified_case_count": len(verified),
        "missing_verified_case_ids": missing,
    }, indent=2)


def _publish_verified_cases(verified: list[dict]) -> dict:
    if not verified:
        return {"created": [], "skipped": [], "verified_case_count": 0}

    invalid_reports = []
    for case in verified:
        result = json.loads(validate_case_report(case["id"]))
        if not result.get("ready_for_complete"):
            invalid_reports.append(case["id"])
    if invalid_reports:
        raise RuntimeError(
            "Verified cases failed report validation: " + ", ".join(invalid_reports)
        )

    snapshot = _fetch_public_orcid_works()
    summaries = _work_summaries(snapshot)
    candidates = []
    skipped = []
    for case in verified:
        match = _existing_work_match(case, summaries)
        if match:
            skipped.append({"case_id": case["id"], "reason": f"existing {match} match"})
        else:
            candidates.append(case)

    if not candidates:
        return {
            "created": [],
            "skipped": skipped,
            "verified_case_count": len(verified),
        }

    if os.getenv("ORCID_DEFAULT_VISIBILITY", "").casefold() != "public":
        raise RuntimeError(
            "Set the ORCID account's default visibility to Everyone, then set the "
            "ORCID_DEFAULT_VISIBILITY Actions variable to 'public' to confirm."
        )
    token = os.getenv("ORCID_MEMBER_TOKEN")
    if not token:
        raise RuntimeError(
            "Missing ORCID_MEMBER_TOKEN. Add a Member API token with /activities/update "
            "as the ORCID_MEMBER_TOKEN GitHub Actions secret."
        )
    if os.getenv("ORCID_MEMBER_API_BASE", ORCID_MEMBER_API_BASE).rstrip("/") != ORCID_MEMBER_API_BASE:
        raise ValueError(f"ORCID_MEMBER_API_BASE must be {ORCID_MEMBER_API_BASE}.")

    created = []
    for case in candidates:
        result = _post_orcid_work(_build_orcid_work(case), token)
        created.append({"case_id": case["id"], **result})
        summaries.append({
            "title": {"title": {"value": case["title"]}},
            "url": {"value": case["url"]},
        })
    return {
        "created": created,
        "skipped": skipped,
        "verified_case_count": len(verified),
    }


def sync_verified_orcid_works() -> str:
    """Create missing verified software works; never modify existing ORCID works."""
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    verified = [case for case in data["cases"] if case.get("orcid_eligibility") == "verified"]
    return json.dumps(_publish_verified_cases(verified), indent=2)


@mcp.tool()
def push_orcid_member(case_id: str, human_approval: str) -> str:
    """Publish one missing verified case after explicit local confirmation."""
    expected_approval = f"I approve publishing this work to ORCID {ORCID_ID}"
    if human_approval != expected_approval:
        raise PermissionError(f"Explicit confirmation must exactly match: {expected_approval}")
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    case = next((item for item in data["cases"] if item["id"] == case_id), None)
    if case is None:
        raise ValueError(f"Unknown case ID: {case_id}")
    if case.get("orcid_eligibility") != "verified":
        raise ValueError(f"Case {case_id} is not marked verified.")
    result = _publish_verified_cases([case])
    return json.dumps({"orcid_id": ORCID_ID, **result}, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
