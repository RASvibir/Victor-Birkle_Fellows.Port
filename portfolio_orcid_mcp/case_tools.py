import json
import re
from pathlib import Path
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
BIB_OUT = Path("portfolio_orcid_mcp/exports/orcid_works.bib")


@mcp.tool()
def list_case_progression() -> str:
    """Return the current status of all shipped-system case studies."""
    return CASES_PATH.read_text(encoding="utf-8")


@mcp.tool()
def validate_case_report(case_id: str) -> str:
    """Enforce the completion gate: Sources/References heading + >= 2 HTTPS citations."""
    data = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    case = next((c for c in data["cases"] if c["id"] == case_id), None)
    if not case:
        return f"Case '{case_id}' not found."
    report = Path(case["report_path"])
    if not report.exists():
        return f"Report missing: {report}"
    text = report.read_text(encoding="utf-8")
    has_heading = bool(re.search(r"^##\s+(Sources|References|Sources/References)\b", text, re.M))
    urls = re.findall(r"https://\S+", text)
    passed = has_heading and len(urls) >= 2
    return json.dumps({
        "case_id": case_id,
        "has_sources_heading": has_heading,
        "https_citation_count": len(urls),
        "ready_for_complete": passed,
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


if __name__ == "__main__":
    mcp.run(transport="stdio")
