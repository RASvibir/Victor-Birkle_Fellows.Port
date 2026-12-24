# Portfolio and ORCID maintenance

The MCP server exposes local case progress, report validation, deterministic exports, a public ORCID drift audit, and a separately gated Member API write tool. Start the server from the repository root with:

```bash
uv run --project portfolio_orcid_mcp python portfolio_orcid_mcp/case_tools.py
```

The default transport is stdio. The optional public read token is scoped to `/read-public`; public audits fetch one snapshot from `https://pub.orcid.org/v3.0/{ORCID_ID}/works`. The weekly GitHub Actions audit has `contents: read`, may receive only `ORCID_PUBLIC_READ_TOKEN`, and never receives a Member API token.

`push_orcid_member` requires a local `ORCID_MEMBER_TOKEN`, `ORCID_MEMBER_API_BASE=https://api.orcid.org/v3.0`, a valid ORCID work object, and the exact confirmation `I approve publishing this work to ORCID 0009-0001-5085-3496`. It is not called by CI. Member credentials must never be added to GitHub Actions secrets or logs. Direct writes also require a token authorized for `/activities/update`.

The generated BibTeX file is an export for human review and manual import; it contains only cases marked `verified`. No automated job writes ORCID records.

## Environment variables

| Variable | Use |
| --- | --- |
| `ORCID_ID` | Public ORCID identifier; defaults to `0009-0001-5085-3496`. |
| `ORCID_PUBLIC_API_BASE` | Read-only public API base; defaults to `https://pub.orcid.org/v3.0`. |
| `ORCID_PUBLIC_READ_TOKEN` | Optional `/read-public` token for public API calls. |
| `ORCID_MEMBER_API_BASE` | Local-only Member API base; must be `https://api.orcid.org/v3.0`. |
| `ORCID_MEMBER_TOKEN` | Local-only credential for explicit `/activities/update` writes. Never set in CI. |
| `GEMINI_API_KEY` | GitHub Actions secret used by the monthly external benchmark research workflow. |
