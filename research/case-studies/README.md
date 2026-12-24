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

Automation may update generated case-study artifacts and the monthly benchmark update file. It must not overwrite the portfolio `index.html`, root `README.md`, or `research/index.html`. ORCID Actions use only `pub.orcid.org/v3.0` and never receive `ORCID_MEMBER_TOKEN`. Member API writes require local credentials, `/activities/update`, and an explicit human confirmation; the supported default publication route remains manual BibTeX import with visibility set by the record owner.

Keep employment history separate from shipped-system case studies. External standards are references, not evidence that a product meets them.
