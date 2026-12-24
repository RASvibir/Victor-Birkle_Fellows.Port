# Gemini scheduled studies and report handoff

_Operating snapshot: 2026-12-24_

## Current state

- Production `main` contains the five-case architecture and ORCID publisher. The GitHub Pages deployment for the merge completed successfully.
- `cases.json` remains authoritative for all five cases. Only `case-myrizzume` is currently marked `verified` and `orcid_published`; the other four cases remain unverified.
- `orcid-publish.yml` can create missing works only for verified cases with passing reports. It checks public ORCID works by title and URL, and never edits or deletes existing works.
- The publisher and case check-in runs initially ended `action_required`. After approval, the case check-in completed successfully. The publisher also completed successfully but created no works: the existing MyRizzume URL matched and was skipped.
- In the successful publisher run, `ORCID_MEMBER_TOKEN` and `ORCID_DEFAULT_VISIBILITY` were present as empty values. No ORCID write was attempted. The ORCID account's default visibility was not verified, and no Gemini workflow run has yet confirmed that `GEMINI_API_KEY` is configured.
- Publisher activation requires the account default visibility set to Everyone, repository variable `ORCID_DEFAULT_VISIBILITY=public`, and repository Actions secret `ORCID_MEMBER_TOKEN` from an authorized ORCID 3-legged OAuth token with `/activities/update`.

## Schedule and workflow roles

| Workflow | Cadence | Gemini may write | Purpose |
| --- | --- | --- | --- |
| `biweekly-gemini-case-studies.yml` | 1st and 15th, 15:00 UTC | Case reports and `orcid-intake.json` only | Review available case evidence, update reports, and prepare ORCID candidates for human eligibility review. |
| `monthly-gemini-research.yml` | 1st, 18:00 UTC | `updates.md` only | Research public standards and external benchmarks. |
| `case-check-in.yml` | 1st and 15th, 14:00 UTC | Generated tracker and BibTeX only | Validate reports and regenerate outputs. |
| `orcid-publish.yml` | Weekly, on case/report changes, or after a successful Gemini run | No GitHub writes | Add missing ORCID works from verified `cases.json` entries only. |

The Gemini workflows never receive `ORCID_MEMBER_TOKEN`. The publisher is a separate job and does not read the ORCID intake queue; a queue entry is a review packet, not authorization to publish.

## Evidence contract for studies and reports

Use only repository evidence or first-party data explicitly supplied for the run. Do not infer metrics from public websites, external benchmarks, or incomplete dashboards. For each first-party measurement, include:

```json
{
  "case_id": "case-...",
  "reporting_window_utc": {
    "start": "YYYY-MM-DD",
    "end": "YYYY-MM-DD"
  },
  "metric": "descriptive metric name",
  "value": null,
  "unit": "unit",
  "numerator": null,
  "denominator": null,
  "sample_size": null,
  "source": "approved dashboard, export, or repository path",
  "collection_method": "query or measurement method",
  "comparison": "baseline or prior window, if supplied",
  "caveats": []
}
```

Keep the raw source path or query, time window, denominator, and known limitations with every reported number. If a value or its provenance is absent, leave it unmeasured and state exactly what input is missing. Do not add PII, raw user submissions, credentials, API keys, or access tokens.

### Reporting format

Before editing, compare the existing report with the new evidence. Preserve its structure and prior verified findings; append a dated interval note only for a material new result. A first-party measurement should use a compact table with: **Metric**, **Result**, **UTC window**, **Sample/denominator**, **Source and method**, and **Caveats**. Keep observed values separate from interpretation. If there is no new evidence, leave the report unchanged and list the missing inputs in the Gemini run summary instead of repeating boilerplate. Never report a missing value as zero.

The biweekly run summary belongs in the Gemini run response, not a new repository file. It should name cases reviewed, report paths changed and evidence added, missing inputs by case, ORCID candidates queued for human review, and whether no new evidence was available. The monthly benchmark summary should list sources added and the cases they inform.

### Case-specific inputs to request

- **MyRizzume:** counts for paste/upload, audit completion, checkout initiation, and checkout completion over the same UTC window; denominators, event source, and any instrumentation gaps. Do not infer conversion or revenue from pass prices.
- **FieldPress:** verified stack and publishing flow; publishing-duration samples; latency percentiles and measurement location; field Core Web Vitals (LCP, INP, CLS) with date range, device split, and sample count.
- **imbrgr:** Vercel build and deployment durations, asset sizes, interaction latency, and error numerator/denominator by window; cite the Vercel or first-party telemetry source.
- **ChoreForm:** repeat-use/retention cohort definitions and denominators, sync success/conflict counts, mobile/desktop split, and UX study method/sample size.
- **uXu archive:** archive date/reason, source revision, known architecture/trade-offs, and carryover lessons. Mark historical traffic as unavailable unless a cited first-party record is provided.

### External benchmarks

For each external claim, record the source title, publisher, version or publication date, exact HTTPS URL, access date, relevant threshold/text, and why it applies. Label it **external**. Never phrase a published threshold as a product measurement or claim that a system meets it without first-party evidence.

## ORCID intake format

When a case has enough documented evidence to prepare a possible software work, add a candidate to `research/case-studies/orcid-intake.json`. Copy identity fields from `cases.json`; do not invent or alter them. A candidate has this shape:

```json
{
  "case_id": "case-...",
  "title": "exact title from cases.json",
  "canonical_url": "exact HTTPS URL from cases.json",
  "work_type": "software",
  "short_description": "exact focus from cases.json",
  "external_identifier": {
    "type": "uri",
    "value": "exact canonical URL",
    "relationship": "self"
  },
  "sources": [
    {
      "title": "source title",
      "url": "https://...",
      "accessed": "YYYY-MM-DD"
    }
  ],
  "review_status": "pending_human_review"
}
```

Include at least two distinct HTTPS sources, and ensure the report passes the completion gate. Do not include an `orcid_eligibility` field or set a case to verified. Do not put ORCID API payloads, tokens, or visibility claims in this file. The maintainer reviews the candidate and supporting evidence; only a maintainer may update eligibility in `cases.json`. Once marked verified, the separate publisher may create the work if it is missing. Existing ORCID works are not updated automatically.

## Write boundaries

The biweekly Gemini job may change only `research/case-studies/reports/<case-id>.md` and `research/case-studies/orcid-intake.json`. The monthly benchmark job may change only `research/case-studies/updates.md`. Both jobs validate the allowlist before committing.

Never edit `cases.json`, `case-progress.md`, `orcid_works.bib`, `index.html`, root `README.md`, `research/index.html`, or workflow permissions/secrets. Do not change report status or ORCID eligibility. Use only the read-only MCP tools `list_case_progression` and `validate_case_report`; do not call sync/export or Member API tools. If inputs are insufficient or a source cannot be verified, leave claims unchanged and clearly report the missing data.
