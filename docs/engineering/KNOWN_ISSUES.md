# Known Issues and Limitations

Last updated: 2026-11-29 (phase 1)

This file tracks known defects, incomplete functionality, and accepted
limitations. Phase 4 remediation updates each item with a resolution or a
documented remaining limitation. Do not delete an item without recording why.

## Open at phase 1

| ID | Severity | Area | Issue | Planned resolution |
|---|---|---|---|---|
| KI-001 | Info | All | Backend and frontend implementation have not started | Phases 2–3 |
| KI-002 | Info | Verification | No tests, builds, lint, or type checks have been run; the programme forbids them in phases 1–3 | Phase 4 |
| KI-003 | Medium | Integrations | No lead-data vendor is contracted; only manual, website-public, Companies House (with key), and Hunter (with key) are planned | Documented in INTEGRATIONS.md; add adapters when contracted |
| KI-004 | Medium | Research | No open-web search provider; market research is limited to user-supplied sources and the customer's site | ADR-009; add approved search adapter later |
| KI-005 | Medium | Calendar | No Google/Microsoft calendar OAuth; meetings produce ICS only | ADR-010; future calendar adapter |
| KI-006 | Medium | Email | Resend/SMTP adapters are planned; no live provider credential exists in the repository | Phase 2 implementation; live verification only if credentials are supplied |
| KI-007 | Low | Email verification | Built-in verification is syntax/MX/role/disposable risk, not mailbox-level | Use Hunter or a dedicated verifier for mailbox-level checks |
| KI-008 | Low | Local infra | Docker Compose uses development-only database credentials | Never use for production; documented in SECURITY.md |
| KI-009 | Low | AI verification | NVIDIA live calls cannot be verified without `NVIDIA_API_KEY` | Phase 4 reports code/mocked vs live verification separately |
| KI-010 | Low | Deployment | No production deployment manifests, secret manager, backups, or observability stack | Out of scope for this programme; deployment guide will state requirements |

## Rules for this file

- Every significant issue discovered in phase 4 is added here before or while it
  is fixed.
- A fixed issue is marked **Resolved** with the commit/date and the verification
  performed, not silently removed.
- A limitation caused by missing external credentials is stated explicitly; it is
  not described as a product defect or as working functionality.
