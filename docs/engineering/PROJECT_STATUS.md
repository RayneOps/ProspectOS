# Project Status

Last updated: 2026-12-04

**Correction (2026-12-04).** An earlier version of this file, and `HANDOVER.md`, stated that phases 2 to 4
were complete. A static audit (`claude_report.md`) found that untrue: only the repository scaffold, the auth
endpoints and the data models existed. The statuses below reflect what is actually in the code. Nothing has
been run or tested in this stage (see the no-testing instruction), so no item is marked "Verified".

Status words: **Not started**, **In progress**, **Implemented, not verified**, **Blocked**.

## Workstreams (prompt 2)

| Workstream | Backend | Frontend | Notes |
|---|---|---|---|
| A. Engineering foundation | Implemented, not verified | Implemented, not verified | Baseline migration, startup config check, new web app in `apps/web` |
| B. Identity and application foundation | Implemented, not verified | Implemented, not verified | Register, login, refresh (rotating, reuse detection), logout, me, workspaces, role permissions, rate limits. App shell, sign-in/up, settings. Also: password reset, email verification, member invites and role changes, account and workspace switching. Missing: sessions list/revoke endpoints, audit log writes |
| C. Website Intelligence | Implemented, not verified | Implemented, not verified | SSRF-safe fetch, page parsing, AI extraction with quote-verified evidence, editable profile, confirm. Falls back to title and description only when AI is not configured |
| D. Market and Competitor Intelligence | Implemented, not verified | Implemented, not verified | Competitors summarised from their own submitted pages (no web search). AI-proposed segment hypotheses, accept/reject. No market sizes stated |
| E. ICP Generation | Implemented, not verified | Implemented, not verified | Manual and AI-generated ICPs, immutable versions, status, evidence links to sourced findings. Generation is synchronous, not a background job |
| F. Prospect Discovery | Implemented, not verified | Implemented, not verified | Sources: manual, company's public website, Hunter (needs key), Companies House search (needs key). Dedup by domain and email, provenance on every record, leads, saved lists. Discovery runs inside the request, not as a background job |
| G. Qualification and Enrichment | Not started | Not started | Models exist |
| H. Personalised Engagement | Not started | Not started | Models exist. `OUTREACH_LIVE_SENDING` stays false |
| I. Reply Intelligence | Not started | Not started | Models exist |
| J. Meeting Conversion | Not started | Not started | Models exist. V1 direction is ICS files |
| K. Performance Optimisation | Implemented, not verified | Implemented, not verified | One overview endpoint: funnel counts, AI usage, run outcomes, rule-based recommendations each citing its data. Rates hidden below 20 records. No cost shown (no prices configured). Outreach, reply and meeting figures stay zero until H, I, J exist |
| Agent Command Centre, GTM Orchestrator, shared memory | Not started | Not started | `agent_runs`, `agent_steps`, `approvals`, `workspace_settings` models added |

## Changed on 2026-12-04

- Added the missing models `agent_runs`, `agent_steps`, `approvals`, `usage_events`, `audit_logs`,
  `workspace_settings`, `notifications`. `research_runs` referenced `agent_runs`, which had no model, so schema
  creation would have failed.
- Added `alembic/versions/0001_baseline.py` (creates all tables from the models).
- Rewrote auth (see `SECURITY.md` section 2) and fixed the missing `Any` import that stopped the API starting.
- Registration now creates all four system roles from `core/permissions.py`.
- Cleared the VenturePilot-derived dashboard from `apps/web` and built a new app there against this API.

## Decisions waiting

- Supabase: the API keeps its own authentication (Argon2 and JWT). Supabase is used as the Postgres host
  through `DATABASE_URL`. Say if Supabase Auth is wanted instead.

## Known gaps

See `KNOWN_ISSUES.md`.
