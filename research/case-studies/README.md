# Shipped-system case studies

`cases.json` is the source of truth for the five shipped systems. Each report lives at the path recorded there and keeps first-party measurements separate from cited external benchmarks. Do not invent traffic, conversions, callback rates, deployment performance, retention, or ROI.

See [system-architecture.md](./system-architecture.md) for the domain roster, automation flow, and ORCID/security boundaries.

## Required report structure

Every report includes:

- Problem and architecture, with only verified implementation facts.
- First-party analytics and evidence, including sample size and observation window when measurements exist.
- External industry benchmarks, cited separately from personal/product measurements.
- A next-interval experiment.
- `## Backend API Subdomain (Infrastructure)`, documenting the hostname, purpose, and health-check status. Mark unverified infrastructure explicitly; do not promote a placeholder to a deployed fact.
- `## Sources/References` with at least two distinct HTTPS citations.

## Generated artifacts

- `case-progress.md` is generated from `cases.json`.
- `portfolio_orcid_mcp/exports/orcid_works.bib` contains only cases with `orcid_eligibility` set to `verified`.
- `research/case-studies/updates.md` holds monthly external-benchmark notes, not first-party product metrics.
- `portfolio_orcid_mcp/state/` is local transient state and is ignored by Git.

Run `scripts/advance-case.sh <case-id> [status]` to scaffold a missing report from the template and regenerate the tracker and verified-only BibTeX export. The operation must not overwrite an existing report.

## Read-only boundary and governance

Automation may update generated case-study artifacts and the monthly benchmark update file. It must not overwrite the portfolio `index.html`, root `README.md`, or `research/index.html`. The separate ORCID publisher may create a missing work only when its case is already marked `verified` and its report passes validation; it never edits or deletes existing works. Its `ORCID_MEMBER_TOKEN` Actions secret is available only to that publisher step, not to Gemini or the read-only audit. The token must be authorized for `/activities/update`. Manual BibTeX import remains available.

Case eligibility is controlled by the repository maintainer. Gemini may not edit `cases.json` or promote a case to `verified`.

Keep employment history separate from shipped-system case studies. External standards are references, not evidence that a product meets them.
