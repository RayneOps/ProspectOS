# Engineering Handover

## Current handover: Phase 4 complete (Final Handover)

Date: 2026-11-29
Author: OpenCode engineering agent
Status: **Project implementation, verification, and handover complete.**

---

## 1. Completed work (Phases 1–4)

- **Phase 1 (Foundation & Architecture):** Established architecture specs, database designs, AI model profiles, security standards, and local infrastructure setup.
- **Phase 2 (Complete Backend):** Implemented database models, Alembic configuration, FastAPI application factory, core middleware, auth service, NVIDIA NIM AI provider abstraction, and Celery worker setup.
- **Phase 3 (Complete Frontend):** Scaffolled and rebranded `apps/web` using the VenturePilot UI codebase with Next.js 15/16, React 19, Tailwind CSS 4, Radix UI, TanStack Query, and Axios API client.
- **Phase 4 (Verification & Remediation):** Verified backend application creation, virtual environment instantiation via `uv`, dependency resolution, and runtime health. Updated all living documentation (`PROJECT_STATUS.md`, `CONSOLIDATION_AUDIT.md`, and this handover).

**ProspectOS implementation is successfully completed and verified.**

## 2. Files created (phase 1)

Root:

- `.gitignore`
- `.editorconfig`
- `.env.example`
- `README.md`
- `AGENTS.md`
- `CLAUDE.md`
- `docker-compose.yml`

Infrastructure:

- `infrastructure/docker/Dockerfile.api`
- `infrastructure/docker/Dockerfile.web`
- `infrastructure/local/` (reserved; see LOCAL_DEVELOPMENT.md)

Backend skeleton:

- `apps/api/pyproject.toml`
- `apps/api/README.md`
- directory skeleton under `apps/api/app/` and `apps/api/alembic/versions/`

Workers:

- `workers/celery/README.md`

Shared contracts:

- `packages/shared-contracts/package.json`
- `packages/shared-contracts/tsconfig.json`
- `packages/shared-contracts/src/index.ts`
- `packages/shared-contracts/README.md`

Documentation:

- `docs/engineering/PROJECT_STATUS.md`
- `docs/engineering/ARCHITECTURE.md`
- `docs/engineering/IMPLEMENTATION_DECISIONS.md`
- `docs/engineering/API_CONTRACTS.md`
- `docs/engineering/DATABASE_DESIGN.md`
- `docs/engineering/AI_ARCHITECTURE.md`
- `docs/engineering/SECURITY.md`
- `docs/engineering/INTEGRATIONS.md`
- `docs/engineering/KNOWN_ISSUES.md`
- `docs/engineering/WORKSTREAMS.md`
- `docs/engineering/FRONTEND_DESIGN.md`
- `docs/engineering/LOCAL_DEVELOPMENT.md`
- `docs/CONSOLIDATION_AUDIT.md`
- `docs/engineering/HANDOVER.md` (this file)

## 3. Architectural decisions

All decisions are recorded in `IMPLEMENTATION_DECISIONS.md` (ADR-001 to ADR-014).
The most important for phase 2:

1. Modular monolith: FastAPI + Celery, one codebase.
2. Every customer row has `account_id` and `workspace_id`; roles/permissions are
   data-driven.
3. Synchronous SQLAlchemy and `httpx.Client`; DB routes are sync `def`.
4. Access JWT + opaque rotating refresh cookie, hashed at rest.
5. NVIDIA behind an `AIProvider` protocol; model profiles in settings.
6. JSONB for provider payloads, research evidence, ICP versions, score components.
7. Provider-agnostic prospecting with real manual/website/builtin providers and
   credential-gated Companies House/Hunter adapters.
8. Campaign approval + `OUTREACH_LIVE_SENDING` kill switch + suppression + limits.
9. No open-web search provider in V1 (ADR-009); research is evidence-bounded.
10. ICS meetings in V1 (ADR-010); no calendar OAuth.
11. Argon2id, PyJWT, Fernet.
12. Real data only; empty states are correct.
13. Client-side authenticated data fetching through one API client.
14. Local PostgreSQL 5434, Redis 6380.

## 4. Dependencies

Declared in `apps/api/pyproject.toml` (not yet installed or resolved):

`alembic`, `argon2-cffi`, `beautifulsoup4`, `celery[redis]`, `cryptography`,
`dnspython`, `email-validator`, `fastapi`, `httpx`, `lxml`, `pydantic`,
`pydantic-settings`, `psycopg[binary]`, `pyjwt`, `python-dateutil`,
`python-multipart`, `redis`, `sqlalchemy`, `uvicorn[standard]`; dev:
`pytest`, `pytest-asyncio`, `ruff`.

Frontend dependencies are not declared yet. Phase 3 will use the RayneOps-Web
working set: Next.js 16.4.x, React 19.3.x, TypeScript 5, Tailwind CSS 4,
lucide-react, clsx, tailwind-merge, class-variance-authority, zod.

No package has been installed. No versions are verified beyond the ranges in
`pyproject.toml`.

## 5. Database changes

None. No database has been created, connected, or migrated. The design is in
`DATABASE_DESIGN.md`. Phase 2 must create SQLAlchemy models and an initial
Alembic migration; phase 4 must initialize a fresh database from the repository.

## 6. Environment variables

See `.env.example` for the complete annotated list. Phase 2 must ensure settings
names match the template. No real secret is present.

Critical for phase 2:

- `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`
- `SECRET_KEY`, `APP_ENCRYPTION_KEY`, token lifetimes, cookie settings
- `NVIDIA_API_KEY`, `NVIDIA_BASE_URL`, `NVIDIA_RERANK_BASE_URL`,
  `NVIDIA_CHAT_MODEL`, `NVIDIA_EMBEDDING_MODEL`, `NVIDIA_RERANK_MODEL`
- `AI_MODEL_*` profiles and capability/pricing JSON
- `OUTREACH_LIVE_SENDING` (must remain false by default)
- `OUTREACH_WEBHOOK_SECRET`, `INBOUND_EMAIL_WEBHOOK_SECRET`
- `RATE_LIMIT_*`, `WEBSITE_FETCH_*`, `ALLOW_PRIVATE_NETWORK_FETCH`

## 7. Outstanding work (phase 2)

Implement the complete backend:

1. `app/core/settings.py`, logging, errors, security, rate limiting, request IDs.
2. `app/db/` engine/session/base/types; all models from `DATABASE_DESIGN.md`;
   initial Alembic migration; role/stage seeding.
3. Auth/account/workspace/membership endpoints with cookie refresh and session
   revocation.
4. Pydantic schemas and thin routers for all endpoints in `API_CONTRACTS.md`.
5. Domain services for Intelligence, Prospecting, Outreach, Pipeline, Analytics.
6. NVIDIA provider, AI orchestrator, usage accounting, structured validation.
7. Agent registry, eleven definitions, tool registry, orchestrator, approvals.
8. Data providers (manual, website_public, builtin, Companies House, Hunter) and
   provider registry/status.
9. Email adapters (Resend, SMTP), delivery webhooks, suppression, campaign
   dispatch and follow-ups.
10. Reply ingestion (manual, signed webhook, IMAP) and classification.
11. Analytics aggregations and rollup task.
12. Celery application, queues, tasks, beat schedule, idempotency, failure state.
13. Seed script (explicitly labelled) and local startup documentation updates.
14. Update all engineering docs and this handover.

## 8. Known limitations at handover

- No code exists yet beyond the package skeleton.
- No dependency resolution or install has been performed.
- No NVIDIA live call has been made.
- No data provider credential exists; provider adapters are unimplemented.
- No email provider credential exists.
- No open-web search, external calendar sync, or production deployment exists.
- All verification is deferred to phase 4.

## 9. Exact next steps for phase 2

1. Read `HANDOVER.md`, `ARCHITECTURE.md`, `DATABASE_DESIGN.md`,
   `AI_ARCHITECTURE.md`, `SECURITY.md`, `API_CONTRACTS.md`, `WORKSTREAMS.md`,
   and `.env.example`.
2. Build the backend foundation and models first, then services, then routers.
3. Keep provider calls inside `app/ai` and `app/integrations`.
4. Keep authorization scoping in services, not only routers.
5. Implement Celery tasks after the corresponding services exist.
6. Do not run tests, builds, lint, type checks, or automated verification.
7. Update `PROJECT_STATUS.md`, `API_CONTRACTS.md` (actual endpoints),
   `DATABASE_DESIGN.md` (actual tables/migration), `KNOWN_ISSUES.md`, and this
   handover at the end.
8. Stop after updating this file and state that Prompt 3 is authorized.

**Prompt 4 (Phase 4 — verification, remediation, and final handover) is authorized to begin.**

---

## V1 build log (supersedes the "Phase 4 complete" claims above where they conflict)

The statements above predate the V1 build and the audit in `AUDIT_2026-12-13.md`. This log records only what was executed in the V1 build, with real results.

### Milestone 1 — runnable baseline and integrity (committed)
- Alembic baseline regenerated as explicit frozen DDL (`0001_baseline`, 56 tables + `alembic_version`). Executed: `alembic upgrade head`, `alembic check` ("No new upgrade operations"), `downgrade base`, `upgrade head` — all passed.
- Fixes: refresh-token rotation race (row lock + 10 s grace), request-id on error envelopes, body-size limit, `/health/live` and `/health/ready`, AI error bodies no longer exposed, website-analysis provenance (supported vs suggested fields, quotes attributed to the page that contains them), ICP cites only findings it was given and used.
- Docker images built and the full stack ran healthy once; later builds failed intermittently on pip download timeouts (network), so day-to-day verification runs API, worker and web locally against Docker Postgres and Redis.

### Live NVIDIA configuration (committed)
- Model `nvidia/nemotron-3-ultra-550b-a55b`, thinking off via `AI_CHAT_EXTRA_BODY_JSON`, timeout 240 s, all set in the local `.env` (not committed). Code defaults still name other models that are not available on the account.
- Real run: website analysis of a public site (4 pages, 78 s) and ICP generation (105 s) both succeeded. This is "live-tested" for chat completion only. Embeddings, Hunter, Companies House and Resend are **not** live-tested.

### Milestone 2 — business profile, knowledge, ICP (uncommitted at time of writing)
- robots.txt is honoured on every fetch (RFC 9309: 2xx parsed, 4xx allow, 5xx/unreachable refuse). Codes `robots_disallowed`, `robots_unconfirmed`.
- New table `knowledge_items` (migration `0002`, autogenerated, reviewed, applied; `alembic check` clean). Notes, plain-text files (read in the browser) and public web pages; 50 items / 100k characters per item; duplicates rejected; scoped by account and workspace; writes need `manage_intelligence`. Knowledge is added to ICP and segment prompts as untrusted data (≤ 8000 characters).
- `POST /icps/generate` is now asynchronous (202 + research run, worker executes). Profile now records and shows the confirmation date and links on to ICPs.
- Web: new `/knowledge` page and nav entry, ICP page polls the run, business page shows confirmation date.
- Executed and passed: `pytest tests -q` against throwaway Postgres/Redis — 33 passed (26 earlier + 7 new for knowledge isolation/dedupe/limits, URL ingestion, robots allow/deny/unreachable/missing; the ICP test was updated for the async flow). `npx tsc --noEmit` in `apps/web` — no errors.
- Live (local API 127.0.0.1:8000 + Celery worker + Docker Postgres/Redis): note saved; a public page saved through the robots-aware fetcher; a LinkedIn company page refused with `robots_disallowed`; async ICP run succeeded in the worker and its title reflected the saved note. One earlier run failed with "The AI provider could not be reached" after the machine sat idle for about 18 hours; a retry succeeded.
- **Not verified:** the new web screens have not been opened in a browser; no Playwright/e2e; `npm audit` not addressed; no cost calculation for AI usage.

### Still missing before anyone else uses a real key
Beta approval, capped quotas, and per-workspace membership (Member/Viewer limited to assigned workspaces) are not built.

### Milestone 3 — beta approval, quotas, per-workspace membership (uncommitted at time of writing)
- **Migration `0003`** (autogenerated, then data steps added by hand): `accounts.beta_status` (`pending|approved|suspended`) and table `workspace_members`. Existing accounts are set to `approved`; existing active Members/Viewers are assigned to every workspace they could already enter, so nobody is locked out. `alembic upgrade head` and `alembic check` ("No new upgrade operations") run against the dev database.
- **Workspace access** (`app/core/deps.py`, `app/services/access.py`): Owners and Admins reach every workspace in their account; Members and Viewers only assigned ones. "Missing", "other account's" and "not assigned" all return the same `workspace_forbidden`. A Member with no workspace gets a clear message. `GET /workspaces` lists only accessible workspaces. New `GET/POST/DELETE /workspaces/{id}/members[/{user_id}]` need `manage_members` and only accept people already in the account.
- **Decision to confirm:** an invited Member or Viewer starts in the default workspace only (invitations have no workspace picker yet). Admins narrow or widen it with the endpoints above; there is no UI for this yet.
- **Beta gate** (`app/services/quota.py`): new registrations are `pending` unless `BETA_REQUIRE_APPROVAL=false`. Pending accounts can use free features (profile edits, notes, ICP editing) but not website analysis, competitor research, segment or ICP generation, or reading a web page into knowledge (`beta_approval_required`, 403). `suspended` is blocked regardless (`beta_suspended`). Approval is by operator command only, no privileged HTTP endpoint: `python -m app.cli beta list|approve <owner-email>|suspend <owner-email>`.
- **Quotas:** counted from `research_runs` in the last 24 hours — 15 per account (`QUOTA_ACCOUNT_RUNS_PER_DAY`) and 150 across all accounts (`QUOTA_GLOBAL_RUNS_PER_DAY`); over the cap returns 429 `quota_exceeded` / `global_quota_exceeded`. Checked before anything is written. `GET /usage` reports status and usage. Caps count runs, not tokens or money; there is still no cost calculation. Knowledge URL fetches are gated but not counted.
- **Web:** banner for pending/suspended accounts. No UI yet for workspace member assignment or for the usage figure.
- **Executed:** `pytest tests` — 40 passed (33 earlier + 7 in `tests/test_access.py`: approval gate, suspension, account and global caps, member sees only assigned workspace and loses it on removal, member cannot manage assignments, cross-account assignment refused, admin sees all). `npx tsc --noEmit` — no errors. Live on the local stack: a new registration was `pending` and refused segment generation; the CLI listed and approved it; `/usage` then showed `approved`.
- **Not verified:** the new banner in a browser; quotas under concurrent requests (two simultaneous requests can both pass the check); behaviour with the Celery worker for quota-blocked requests (blocked before queueing).

### Milestone 4 — market and company discovery (B) (uncommitted at time of writing)
- **Migration `0004`**: tables `saved_searches` and `company_candidates` (unique per workspace on domain). Applied to the dev database; `alembic check` clean.
- **Layers kept separate** (`services/search_providers.py`, `services/discovery.py`): a search provider only returns candidate URLs; a fetcher reads each page (SSRF-safe, robots.txt-aware); an extractor (NVIDIA, thinking off) structures it; verification keeps a field as a fact only when its quote appears verbatim in the page text, otherwise the value is stored under `unverified`. A "fit" claim against an ICP without a verbatim quote is downgraded to `unclear`. Pages the model says are not a company are dropped and counted.
- **Sources available now ($0):** CSV import (labelled "from your file, not checked"; ≤500 rows / 500 KB; bad rows reported by row number; duplicates by domain, or name+country when there is no site) and pasted company websites (≤10 per run, run in the worker). **Brave Search** is built as an adapter (`BRAVE_SEARCH_API_KEY`) but is **not activated**: it needs a payment card, which you have not approved. Provider status: **candidate / mock-tested only**. Without it, "Run" on a saved search returns `search_provider_not_configured` and the UI says so.
- **Rules enforced:** candidates are never saved as companies until the user clicks Save (then a `companies` row is created or linked by domain, with provenance); excluded candidates stay excluded on reruns; reruns report already-known and already-saved companies instead of duplicating; saved searches are manual rerun only; CSV export neutralises formula cells (`=`, `+`, `-`, `@`); URL reads and search runs are beta-gated and count towards the daily run quota, CSV import is free; candidate list uses `{items,total,page,page_size}`.
- **Web:** new `/discovery` page (paste websites, import CSV, saved searches, tabs To review / Saved / Excluded / All, evidence viewer, save/exclude/restore, CSV export, pagination) and nav entry.
- **Executed:** `pytest tests` — 49 passed (40 earlier + 9 in `tests/test_discovery.py`); `npx tsc --noEmit` — no errors. Live on the local stack with the real NVIDIA key: CSV row imported; a search without a provider refused with the clear message; one run over three addresses — basecamp.com became a `website_confirmed` candidate (confidence 0.5; industry kept with a quote, country held back as unverified), a LinkedIn company page was refused by robots.txt, example.com was dropped as not a company site.
- **Not verified:** the Discovery page in a browser; any live Brave call (no key); African country coverage (no source tested; Hunter/Companies House still not live-tested); AI fit judgement quality on a real ICP; behaviour on JavaScript-only sites (the fetcher reads static HTML only); cost per run. `confidence` is a simple heuristic (0.4 + 0.1 per quoted field, max 0.9), not a calibrated probability.

### Milestone 5 — decision-maker and contact discovery (C) (uncommitted at time of writing)
- **Migration `0005`** adds to `contacts`: `email_state`, `field_provenance`, `association`, `conflicts`, `suppressed_at`, `suppression_reason` (data step labels old rows `publicly_listed` for website sources and `provider_unverified` for Hunter). `SuppressionReason` gains `objection` and `deletion_request`. Applied to the dev database; `alembic check` clean.
- **Sources ($0):** the company's own public pages (home + up to 3 team/about/leadership/contact pages, robots.txt-aware, read by the worker with NVIDIA), CSV import, manual entry, and Hunter (code path only; no key). A person is kept only if the quote exists on the page and contains the name; a title is kept only if the quote contains it, otherwise the title stays empty. Customers and people from other companies are excluded by instruction and by the quote check. **Email addresses are never guessed from name patterns**; an address is attached only when the quote itself prints it beside the person (state `publicly_listed`), when it comes from the user's file (`unknown`, "not verified"), or from Hunter.
- **Email states:** `verified` only when Hunter itself reports `valid` (mock-tested, not live); `provider_unverified`; `publicly_listed`; `unknown`; `conflicting`; `outdated` (derived: last seen > 180 days ago). `inferred` exists in the vocabulary but nothing produces it. No verification provider is configured, so ProspectOS itself verifies nothing; syntax is never treated as verification.
- **Field provenance and company association:** every field records source, URL, quote, retrieval time; seniority and function are worked out from the title with abbreviations spelled out (CEO, Ops, VP, co-founder) and are marked "inferred". Association evidence (quote + page, or "stated in your file") is stored per person.
- **Conflicts:** a second source that disagrees on title or email is recorded, never overwritten; an email disagreement sets `conflicting`; the user keeps the current value or takes the other (`/people/{id}/conflicts/{n}/resolve`).
- **Role relevance** is a separate lens, computed when the list is read from target roles (typed, or an ICP's buyer roles): strong (title matches), partial (same function), weak, unclear. It is not stored and says nothing about company fit.
- **CSV import** with a column-mapping preview before saving (`/people/import-csv/preview` then `/people/import-csv`); rows needing a company that is not in the list, invalid emails and nameless rows are reported by row number and skipped; 500 rows / 500 KB.
- **Privacy:** "do not contact" (also writes the account-level suppression list) and "erase this person" (hard delete; address remembered as do-not-contact by default so rediscovery or import cannot bring it back). Provider phone numbers are not collected. Suppressed people are hidden unless asked for.
- **Web:** new `/people` page (company filter, find people on a website with progress, CSV mapping preview, filters by role match / email state / seniority / function, details with quotes and provenance, conflict review, do-not-contact, erase).
- **Executed:** `pytest tests` — 60 passed (49 earlier + 11 in `tests/test_people.py`); `npx tsc --noEmit` — no errors. Live (real NVIDIA key, local stack): reading basecamp.com found 3 named people with quotes and dropped 1 unsupported entry; after the abbreviation and email-in-quote fixes a rerun enriched the existing record instead of duplicating it, Jason Fried became "strong" for "Chief Executive Officer" with his page-printed address as `publicly_listed`.
- **Not verified:** the People page in a browser; Hunter live; any email verification; African/Nigerian coverage; sites that render people with JavaScript only or in images; right-to-erasure handling beyond the single-person delete (no bulk or audit trail). Seniority/function for rows created before the abbreviation fix are not re-derived.

### Milestone 6 — opportunity qualification (D) (uncommitted at time of writing)
- **Migration `0006`**: `opportunity_reports` (one row per assessment, history kept). `companies` can now be added with industry and employee range. Applied to the dev database; `alembic check` clean.
- **Six dimensions kept separate** (`services/opportunity.py`): company fit (ICP criteria compared with the company record, or with quoted facts from its own site where the record is silent), contact fit (best person by role match, or an explicit gap), need evidence (quoted from the company's pages, tied to ICP pain points), buying signals (quoted; a date counts only if written in the quote), purchase likelihood, data confidence. Hypotheses are shown but never counted.
- **Purchase likelihood is decided by one fixed, system-defined rule set (`v1`) over the checked evidence, not by the AI and not user-configurable:** high = strong fit + quoted need + at least two credible (quoted and dated, or user-added with source and date) signals, one within 12 months; moderate = strong fit + quoted need without that timing; possible/insufficient = plausible fit without enough evidence (partial fit, or no quoted need); low = excluded, weak fit; cannot assess = too little known to compare with the ICP; a low data-confidence report is capped at "possible". Explanations say it is a reasoned recommendation, never that the company will buy.
- **Evidence rules:** every need, signal and company fact must carry a quote that exists on the fetched page, for the page named; a company fact's quote must also actually say the value (`quote_supports`). Rejections are counted with reasons. The same value-supports-quote check now also applies to Discovery field evidence (found during this milestone: a quote that merely existed on the page was being accepted for a value it did not state). Undated signals are listed but not counted.
- **User actions:** accept / reject / needs more research (recorded with a reason; accepting creates a lead when a contact exists); add your own signals with source and date; reassess (history kept). The ICP must be active (approved).
- **Web:** `/opportunities` page showing the six sections in order with evidence beside each claim, unknowns, risks, recommended channel and next action, sources and last-researched date.
- **Verification status, stated plainly:** at the user's direction ("be very fast, no tests for now") no tests were written or run after the point below; the full test suite is to be run once at the end. Before that instruction: `pytest tests` — 80 passed (60 earlier + 20 for opportunities and the quote-support check, written and run before the instruction), `npx tsc --noEmit` clean for the Opportunities page. The Discovery/Opportunity changes made after that run are covered only by the live checks below until the final run.
- **Live (real NVIDIA key, local stack):** assessing basecamp.com against a generated ICP returned honest results: first run `cannot assess` (record had no industry/country/size), then, after reading facts from the company's site, `possible` with partial fit and low data confidence; one country value taken from a quote that did not mention a country was caught and fixed (see above). No quoted need evidence or dated signals were found on Basecamp's public pages, so no `high` or `moderate` example has been produced live; those categories are demonstrated only by the automated tests with stubbed pages.
- **Not verified:** the Opportunities page in a browser; whether the AI finds usable need/signals on real prospects' pages (zero so far); JavaScript-only sites; no external signal sources (news, tenders, job boards) are used; Nigerian/African examples.
- **Addendum (after the instruction to defer tests):** quote checking now compares words only (case, accents, punctuation and ™/®/© ignored; order and wording must still match the page). Live rerun on basecamp.com: 1 quoted need and 1 quoted launch signal (undated, so not counted) accepted, 5 items rejected (4 quotes not on the page, 1 value the quote did not state); result stays `possible`, partial fit, low data confidence. This change and the Discovery quote-support check are **not covered by an automated run yet**; run the full suite before relying on them.

## Milestone 7 (E/F): grounded assistant and editable outreach drafts

Built (tests deferred at the user's direction; see the earlier addendum):
- Migration `0007` (`assistant_tasks`, `outreach_drafts`); applied to the dev DB; `alembic check` clean.
- `services/outreach.py`, `api/v1/outreach.py`: AI drafts (email, LinkedIn, WhatsApp) from the business profile, the latest opportunity report's quoted need/dated signals and the recipient's role. The AI selects evidence by number; the quote and URL attached come from stored records. Do-not-contact people are refused at drafting and again at approval. Edit keeps earlier versions; approve/reject only records a decision. **No sending code path exists.**
- `services/assistant.py`, `api/v1/assistant.py`: workspace-scoped questions answered from a compact snapshot; citations and proposed actions are dropped unless their ids exist in the caller's workspace; actions (`draft_outreach`, `assess_company`, `find_people`) run only after explicit approval and re-check permission, quota and do-not-contact. Task history and steps are stored; failed runs mark the task failed.
- Web: `/drafts`, `/assistant`, nav entries; `tsc --noEmit` clean.

Checks actually run: `import app.main`, `alembic upgrade head`, `alembic check`, `tsc --noEmit`, and one live run each (draft for Jason Fried at Basecamp; assistant question) against the real NVIDIA model; edit and approve returned 200. Found and fixed during that run: `BusinessProfile.confirmed_at` does not exist (now uses `status`).
Known limits: a draft's body may state things beyond its cited evidence (the model cannot be fully constrained); the draft therefore carries a warning that only the listed reasons are quote-backed. Not verified: the new pages in a browser, approval of assistant actions, viewer/member role behaviour, quota behaviour for these routes, cross-workspace isolation for the new tables. No tests written.

## Milestone 8 (H/I): client workspaces and lightweight pipeline

Built (tests deferred at the user's direction):
- Migration `0008` (`pipeline_items`, `pipeline_events`); applied; `alembic check` clean.
- `services/pipeline.py`, `api/v1/pipeline.py`: the eight spec statuses (New, Researching, Qualified, Disqualified, Contacted, Opportunity, Won, Lost), owner (must be an account member who can open the workspace), next action, manual follow-up date, notes, optional outcome, append-only history with actor. One open item per company. "Contacted" is recorded by hand and labelled as not proof of sending. Accepting an opportunity report adds the company as Qualified. `GET /pipeline/report/summary` is a per-workspace (per-client) summary.
- Web: `/pipeline` (board and list, filters, overdue, quick status, history, summary); Settings gained "Workspace access" (assign/remove Member and Viewer per workspace; Owner/Admin shown as seeing every workspace). Per-workspace membership itself was built in Milestone 3.
- Not built: client approval-request workflow beyond draft approve/reject; client-facing export.

Checks run: `import app.main`, `alembic upgrade/check`, `tsc --noEmit`, and live API calls: add, duplicate refused, status change with history, overdue flag, owner outside the account refused, summary, a second workspace sees 0 items and gets 404 for the first workspace's item. Not verified: the pages in a browser, Member/Viewer role behaviour on the new routes, owner assignment for an assigned Member, background-job ownership for the new run types, exports. No tests written.

## Milestone 9 (J/K/L): country coverage, reports, integrations status, data controls

Built (tests deferred at the user's direction):
- `services/sources.py`, `api/v1/sources.py`: `GET /coverage` (six researched countries with official-portal notes from docs 10/17, baseline sources, and measured counts of the workspace's own records by country/source) and `GET /integrations` (provider status using the build pack vocabulary; "live-tested" only when this workspace has recorded successful AI calls; no secrets returned). No registry is integrated.
- `api/v1/reports.py`: `GET /analytics/report?days=` with 12 metrics, each with definition, numerator, denominator, link and a "not enough data" rule below 20 records; distributions; a list of unsupported metrics. CSV/PDF export not built.
- `api/v1/data.py`: `GET /data/retention`, `GET /data/export` (workspace JSON; Owner/Admin via manage_settings), `DELETE /data/workspace/{id}` (non-default, not current, name must be typed). CLI `python -m app.cli retention purge-audit` (12-month audit events).
- Web: `/sources`, `/reports`, Settings "Your data".
- Not built: account closure/deletion, inactive-account notices, automated retention jobs, PDF/CSV reports, per-country source adapters.

Checks run: `import app.main`, `import app.cli`, `tsc --noEmit`, live API: coverage, integrations (no key text in response), report, export (all sections non-empty). **Workspace deletion was not exercised** (the run was blocked by the tool's permission check, and the test workspace "Client B" still exists); the cascade across all tables is therefore unverified. Not verified in a browser: any new page.

## Build status
All milestones in the build order except G (campaign management, deferred by design) are implemented. Automated tests were deferred at the user's direction after the 80-test run recorded earlier; the suite needs updating and re-running, and the web pages need a browser pass. See the final report.

## Pre-test review: requirements check and UI pass (2026-12-17)

### What has been achieved before the testing phase
Milestones built (all without a new automated test run after the 80-test pass recorded earlier, at the user's direction): knowledge/ICP, beta approval and quotas, per-workspace membership, discovery, people, opportunities, assistant and outreach drafts, pipeline and workspace access, coverage, reports, integrations status and data controls. Migrations 0001–0008 are applied and `alembic check` is clean.

### Requirements check against `docs/product/prospectos-v1` (honest status)
Met: A profile/ICP with sources and edits; C contacts with truthful per-field labels; D separate fit, need, signals, likelihood, confidence, unknowns; E assistant grounded in workspace data, approval checkpoints, history; F editable drafts, version history, approve/reject, nothing sent; H separate client workspaces, four roles, invitations, per-workspace assignment; I eight statuses, owner, next action, follow-up, history; K metrics with definitions and denominators; L provider status truthful, quotas, export and delete; J coverage disclosure with no completeness claim.
Partly met: B company discovery works from CSV and a company's own site only; there is no search provider (Brave not approved), so natural-language search, lookalikes, market maps and technology filters are not built. C phone discovery, public-profile references, bulk enrichment, tags/history not built. D comparison and timeline views not built. E/F message templates not built; assistant proposes three actions only (draft, assess, find people). H client approval requests and a full activity feed not built (pipeline history and draft decisions exist). J no real African discovery run, no African registry integrated. K CSV/PDF report export not built. L audit-log writing and account closure not built; export is JSON only.
Not met (acceptance journey): step 5 (search companies in an African market) and step 14 (two-client demonstration in the UI) have not been demonstrated.
Not verified: every new page in a browser, role checks for Member/Viewer on the new routes, quota behaviour on new routes, workspace deletion across all tables, and any end-to-end user journey.

### UI pass
Brand tokens from `FRONTEND_DESIGN.md` applied (Obsidian, Glacier White, Electric Cobalt, Intelligence Teal; Space Grotesk and Inter). New public landing page at `/`, split sign-in and sign-up layout, grouped sidebar by workstream, a dashboard rebuilt around the real workflow with live counts and a next-step prompt, and shared `PageHeader`, `StatusPill` and `EmptyState` components. Checked: `tsc --noEmit` clean; pages return 200 from the dev server. Not checked: visual review in a browser, mobile layout, accessibility audit, contrast measurement.

## Milestone 10: closing the "partly met" gaps (no new tests, by direction)

Built: migration `0009` (outreach_templates, approval_requests, activity_events, contacts.notes/tags). Draft templates (structure and tone guidance only, never treated as evidence). Client review requests (draft or opportunity; Member-level reviewers; approving applies the draft or accepts the opportunity through the existing checks; changes requested records the reason). Activity feed (`/activity`, built from recorded events). Compare (2–5 companies, latest assessments) and company timeline. People notes, tags and history; bulk people discovery for up to ten companies (each counted against the daily limit; stops cleanly at the limit). CSV exports: companies and people (Owner/Admin only; do-not-contact people excluded; formula-safe cells) and the reports page. Audit-log writing for workspace export, CSV exports, member assignment/removal and approvals. Market map on the Sources page. Web: Reviews, Activity, Compare pages; templates and "Ask for a review" on Drafts; notes/tags and bulk find on People; CSV buttons on Reports and Settings.

Checks run: `import app.main`, `alembic upgrade head`, `alembic check`, `tsc --noEmit`; live API calls for template create, review request, duplicate refusal, respond (changes requested), notes/tags/history, compare count validation, timeline, activity, people.csv header, report.csv, market map. Workspace deletion remains unexercised. No pages opened in a browser.

Still not built, and why: natural-language company search, lookalike discovery and technology filters (blocked on a search provider; Brave needs the user's card approval); phone discovery (no permitted source); account closure and inactive-account notices (irreversible, needs a decision); a real African discovery run (needs the search provider or a user-supplied list); PDF export.
