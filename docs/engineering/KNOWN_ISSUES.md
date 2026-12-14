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

## 2026-12-04

- Nothing in the API or web app has been run, linted, type-checked or tested. Expect first-run errors.
- Email (reset, verification, invites) is sent through Resend only when `RESEND_API_KEY` and `MAIL_FROM` are set. Otherwise nothing is sent; in development `AUTH_DEBUG_RETURN_RESET_TOKEN=true` logs the link. Invite links are always shown to the inviting admin.
- Email verification is requested but not enforced: unverified users can still use the app.
- Prospect discovery (website read, Hunter, Companies House) runs inside the request, not as a Celery job, and has no per-day limit yet.
- No lead scoring, enrichment or verification exists yet (workstream G), so leads show "not scored".
- Analytics rates need 20 or more records before they are shown. The threshold is a constant in `api/v1/analytics.py`.
- The reset-password page redirects to `/login?reset=1`, but the login page does not yet show a confirmation message.
- Session list and revoke endpoints from `SECURITY.md` are not built. Audit-log rows are not written yet.
- The AI provider adapter supports chat and embeddings only. Streaming, tool calling and reranking are not implemented.
- Website analysis needs `NVIDIA_API_KEY`; without it only the page title and description are captured.
- SSRF protection connects to the checked IP and sets SNI. This relies on the installed httpx/httpcore honouring the
  `sni_hostname` extension; confirm with a real HTTPS site before relying on it.
- `HANDOVER.md` still carries the earlier, inaccurate completion claims. `PROJECT_STATUS.md` is the current record.
