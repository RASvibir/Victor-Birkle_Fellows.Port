# Portfolio and ORCID maintenance

The MCP server exposes local case progress, report validation, deterministic exports, a public ORCID drift audit, and a separately gated Member API write tool. Start the server from the repository root with:

```bash
uv run --project portfolio_orcid_mcp python portfolio_orcid_mcp/case_tools.py
```

The default transport is stdio. The optional public read token is scoped to `/read-public`; public audits fetch one snapshot from `https://pub.orcid.org/v3.0/{ORCID_ID}/works`. The weekly GitHub Actions audit is read-only and has `contents: read`.

The separate `orcid-publish.yml` workflow creates only missing works for cases whose `orcid_eligibility` is `verified` and whose reports pass validation. It matches existing works by exact title or canonical URL and never updates or deletes existing works. It runs weekly, after either successful Gemini workflow, after case/report changes on `main`, or by manual dispatch. Gemini's biweekly ORCID intake file is for maintainer review only and does not authorize publishing.

Before enabling writes, add `ORCID_MEMBER_TOKEN` as a repository Actions secret. It must come from the researcher's authorized ORCID 3-legged OAuth flow and include `/activities/update`. The secret is scoped to the publisher step only; it is not passed to Gemini or the read-only audit. The publisher uses the public works endpoint for duplicate checks, then posts a minimal `software` work with the case URL as its URI identifier.

ORCID ignores visibility in API write payloads and applies the record's default visibility. Set the ORCID account's default to **Everyone**, then set the repository Actions variable `ORCID_DEFAULT_VISIBILITY=public` as an explicit confirmation. This variable does not change ORCID settings; the publisher fails closed until it is set. Add `ORCID_MEMBER_TOKEN` as a repository Actions secret from the authorized OAuth flow. A run with a missing verified work fails with setup instructions if either setup value is absent.

See the [ORCID work API schema and POST/PUT contract](https://github.com/ORCID/ORCID-Source/blob/main/orcid-api-web/tutorial/works.md).
The [ORCID record schema](https://info.orcid.org/documentation/integration-guide/orcid-record/) documents that API-supplied visibility is ignored.

`push_orcid_member` remains available for explicitly confirmed local writes. The generated BibTeX file remains an alternative human-review/manual-import path, and contains only cases marked `verified`.

## Environment variables

| Variable | Use |
| --- | --- |
| `ORCID_ID` | Public ORCID identifier; defaults to `0009-0001-5085-3496`. |
| `ORCID_PUBLIC_API_BASE` | Read-only public API base; defaults to `https://pub.orcid.org/v3.0`. |
| `ORCID_PUBLIC_READ_TOKEN` | Optional `/read-public` token for public API calls. |
| `ORCID_MEMBER_API_BASE` | Member API base; must be `https://api.orcid.org/v3.0`. |
| `ORCID_MEMBER_TOKEN` | Repository Actions secret used only by the verified-work publisher; requires `/activities/update`. |
| `ORCID_DEFAULT_VISIBILITY` | Repository Actions variable set to `public` only after the ORCID account default is set to Everyone. |
| `GEMINI_API_KEY` | GitHub Actions secret used by the monthly external benchmark research workflow. |
