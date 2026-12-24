# Shipped systems: architecture and operating boundaries

This document records the intended system boundaries and automation contracts. Hostnames and service details supplied as plans or placeholders are labeled as such until their DNS, health checks, and implementation are verified. No performance or business metrics are inferred.

## Production and archive properties

| Case | Canonical property | Hosting / focus | API subdomain status |
| --- | --- | --- | --- |
| `case-myrizzume` | [myrizzume.me](https://myrizzume.me) | Groq LPU inference, Neon backend, Stripe one-time auto-expiring passes ($3–$30); measure paste/upload → audit → checkout. | `api.myrizzume.me` is the specified host; verify DNS and health endpoint before claiming availability. |
| `case-fieldpress` | [fieldpress.studio](https://fieldpress.studio) | Publishing pipeline, latency, and Core Web Vitals. | `api.fieldpress.studio` is the specified host; verify DNS and health endpoint. |
| `case-imbrgr` | [imbrgr.vercel.app](https://imbrgr.vercel.app) | Vercel deployment, asset handling, and error-rate telemetry. | API subdomain remains a placeholder; do not infer a hostname from the Vercel URL. |
| `case-choreform` | [choreform.org](https://choreform.org) | State management, retention, and mobile/desktop UX. | `api.choreform.org` is the specified host; verify DNS and health endpoint. |
| `case-uxu-archive` | [rasvibir.github.io/uXu/](https://rasvibir.github.io/uXu/) | Static GitHub Pages archive; post-mortem, trade-offs, and carryover lessons. | No separate API host is verified or required by the documented static archive. |

Cloudflare provides DNS/edge routing for custom domains. Keep each product's API hostname isolated; do not use cross-domain aliases. GitHub Pages hosts the portfolio and the uXu archive, while Vercel hosts imbrgr. Production health, analytics, and API metrics must come from first-party evidence.

## Portfolio repository and generated data

`research/case-studies/cases.json` is the source of truth for all five cases. Individual reports live under `research/case-studies/reports/`; `case-progress.md` and `portfolio_orcid_mcp/exports/orcid_works.bib` are generated artifacts. The BibTeX bundle includes only entries whose `orcid_eligibility` is `verified`.

The progression script scaffolds a missing report and regenerates tracker/export data. It does not overwrite existing reports. Automation must not overwrite `index.html`, `README.md`, or `research/index.html`. Transient MCP state belongs under the ignored `portfolio_orcid_mcp/state/` directory.

## GitHub Actions

| Workflow | Trigger | Contract |
| --- | --- | --- |
| `case-check-in.yml` | Bi-weekly schedule, report/case/template/tool changes, or manual dispatch | Validate the infrastructure and source-citation gate for every report; regenerate and commit only the tracker and verified BibTeX export. |
| `orcid-maintenance.yml` | Weekly schedule or manual dispatch | Fetch exactly one public ORCID works snapshot and report drift against verified cases. It is read-only and has no Member API token. |
| `biweekly-gemini-case-studies.yml` | 1st and 15th monthly or manual dispatch | Use `GEMINI_API_KEY` and read-only case context to update reports and prepare `orcid-intake.json`; never change `cases.json` or ORCID eligibility. |
| `monthly-gemini-research.yml` | Monthly schedule or manual dispatch | Record sourced external benchmarks only in `research/case-studies/updates.md`. It must not update reports, case metrics, or ORCID records. |
| `orcid-publish.yml` | Weekly schedule, case/report changes on `main`, successful Gemini run, or manual dispatch | Create missing verified works only. It never updates or deletes existing works and receives the Member token only in its publisher step. |

## ORCID integration

ORCID iD: `0009-0001-5085-3496`.

- Public reads use `https://pub.orcid.org/v3.0`, optionally with an `ORCID_PUBLIC_READ_TOKEN` scoped to `/read-public`.
- Member writes use `https://api.orcid.org/v3.0` and require researcher authorization through 3-legged OAuth with `/activities/update`.
- `ORCID_MEMBER_TOKEN` is a repository Actions secret used only by `orcid-publish.yml`; it is never provided to Gemini or the read-only audit.
- The publisher reads only cases already marked `verified`, validates their reports, compares title/URL against one public works snapshot, and adds only missing entries. It never modifies or deletes existing works.
- The ORCID API ignores visibility in write payloads and uses the record's default. Set the ORCID account default to `Everyone`, then set the repository Actions variable `ORCID_DEFAULT_VISIBILITY=public`; the workflow requires this confirmation and does not change the account setting.
- Case eligibility is controlled by the repository maintainer; Gemini cannot edit `cases.json` or promote a case to `verified`.
- The generated verified-only BibTeX file remains available for manual review/import.

## Evidence and governance

Keep first-party facts separate from external standards. Reports should state sample sizes and observation windows for real measurements; absent evidence is labeled unmeasured. Employment history remains separate from shipped-system case studies and ORCID scholarly works until verified.

## Environment variable matrix

| Variable | Scope |
| --- | --- |
| `ORCID_ID` | Public identifier; `0009-0001-5085-3496`. |
| `ORCID_PUBLIC_API_BASE` | Read-only base; `https://pub.orcid.org/v3.0`. |
| `ORCID_PUBLIC_READ_TOKEN` | Optional `/read-public` token for public audits. |
| `ORCID_MEMBER_API_BASE` | Member API; `https://api.orcid.org/v3.0`. |
| `ORCID_MEMBER_TOKEN` | Actions secret for the dedicated publisher only; requires `/activities/update`. |
| `ORCID_DEFAULT_VISIBILITY` | Actions variable `public`, set only after the ORCID account default is set to Everyone. |
| `GEMINI_API_KEY` | GitHub secret for biweekly case studies and monthly external benchmark research; rotate if exposed in logs. |
