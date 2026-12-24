# MyRizzume (case-myrizzume)

- **Live / Archive URL:** https://myrizzume.me
- **Status:** orcid_published
- **ORCID eligibility:** verified
- **Last Updated:** 2026-12-24

## Problem & Architecture
MyRizzume audits resumes using Groq LPU inference, stores backend data in Neon, and sells one-time, auto-expiring passes through Stripe in the $3–$30 range. The system keeps inference, persistence, and payment responsibilities in separate services.

## First-Party Analytics & Evidence (Verified by Victor)
No first-party funnel measurements are recorded in this report yet. Do not infer traffic, conversion, callback rates, or ROI. The next measurement should cover paste/upload → audit → checkout, with a stated sample size and observation window.

## External Industry Benchmarks (Separate from Personal Claims)
Use public Web Vitals guidance as an external benchmark; it is not a measurement of this product.

## Next-Interval Steering Experiment
Instrument first-party events for paste/upload, audit completion, and checkout initiation/completion, then report the funnel only after collecting a documented sample.

## Backend API Subdomain (Infrastructure)
- **Endpoint:** `https://api.myrizzume.me` (DNS and health status require verification)
- **Purpose:** Backend API for the MyRizzume web property.
- **Health Check / Status:** Not verified; record a real health endpoint and observation date before reporting availability.

## Sources/References
1. https://console.groq.com/docs/quickstart
2. https://neon.tech/docs/introduction
3. https://docs.stripe.com/payment-links
