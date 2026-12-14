# Report 2: RayneOps Social audit (`RayneOps/media`)

Date: 2026-12-13. Read-only audit. Paths are relative to `RayneOps/media/` unless stated.

## Verdict

A tested **draft-and-approve tool** with a well-built approval state machine. Publishing, scheduling, engagement, platform analytics and payments are simulated or absent. It is honest about this inside the app; the landing page promises more than exists.

## What was executed

Run on a copy of the tracked files; no `.env` or database files were copied.

| Check | Result |
|---|---|
| `pytest` (SQLite, outbound network blocked) | 67 passed |
| `pytest` (PostgreSQL 15) | 67 passed |
| `alembic upgrade head`, `check` (PostgreSQL) | Passed, no drift |
| `tsc --noEmit` (web) | **Failed, 2 errors** in `apps/web/components/ui/Input.tsx` (lines 58, 68) |

`next.config` does not skip type errors, so I expect `next build` and the web Docker image to fail. The build itself was not run. Also not run: live NVIDIA calls, Playwright E2E, Docker builds. The web app was checked by type-check and search, not read line by line.

## Architecture

```mermaid
flowchart LR
  Web[Next.js web :3200] -->|opaque session token| API[FastAPI :4200]
  API --> PG[(PostgreSQL / SQLite)]
  API -->|mock or HTTPS| NV[NVIDIA chat completions]
  API --> AD[MockSocialAdapter: no network]
  W[Celery publish task: never enqueued] --- R[(Redis)]
  SN[LinkedIn / Meta / X]:::missing -.not implemented.-> API
  classDef missing stroke-dasharray: 5 5
```

- **Code:** `apps/api/{main,config,models,schemas,security}.py`, `routers/`, `services/`, `migrations/versions/0001_initial_schema.py`.
- **Git:** tracked in the `RayneOps` repository, no uncommitted changes in `media/`. Two untracked SQLite files exist (`rayneops_social.db`, `apps/api/rayneops_social.db`); they were not opened.

## Feature status

| Capability | Status | Evidence / limit |
|---|---|---|
| AI content generation | Implemented but unverified (live); tested with mock and stubbed NVIDIA | `services/ai_service.py`. Always one batch of four posts; no single post or regenerate |
| Brand context | Partially implemented | Generation uses name, industry, description, audience, tone, banned words, hashtags |
| Knowledge documents | Partially implemented | **Stored but never used in generation.** Also unused: products and services, goals, terminology, topics to avoid |
| Content calendar | Working and tested | Dates are set automatically, one per day from tomorrow |
| Drafts and approvals | Working and tested | Edits after approval require re-approval |
| Scheduling | Not implemented | `publish_content_task` is never enqueued and there is no beat schedule. Posting schedules cannot be saved (the UI says so) |
| Publishing: LinkedIn, Facebook, Instagram, X | Mocked or simulated | `services/social_adapters.py`; items end as `SIMULATED_PUBLISHED` |
| Social account connection | Not implemented | No OAuth; `social_connections` table unused |
| Media generation | Mocked or simulated | Fixed stock image URLs |
| Engagement monitoring | Mocked or simulated | One hard-coded item, labelled sample |
| Analytics and campaign reporting | Partially implemented | Counts of own posts; platform metrics are `null`. No campaigns |
| Permissions and multi-user | Partially implemented | OWNER/ADMIN/EDITOR/VIEWER enforced; no invites |
| Billing and subscriptions | Mocked or simulated | No charge; trial expiry is never enforced |
| Email | Partially implemented | Brevo client exists; nothing calls it |
| Audit log | Implemented but unverified | Rows are written; no endpoint reads them |

## One content workflow, traced

1. **Onboarding:** `POST /onboarding/business-profile/{org}` and `brand-guidelines/{org}`.
2. **Generation:** `POST /calendar/generate/{org}` makes four sequential model calls inside the request. All must succeed or nothing is saved.
3. **Review:** `PATCH /calendar/item/{id}` edits the caption and bumps the revision.
4. **Approval:** `POST /calendar/approve/{id}` (owner or admin) records the approved revision.
5. **Publication:** `POST /publishing/trigger/{id}`, started by a person. `publish_item` checks status and revision, then the mock adapter returns a fake post ID. **Nothing is posted.**
6. **Reporting:** `GET /analytics/summary/{org}` counts simulated publishes separately from real ones.

## Security and reliability

Working: Argon2id, hashed revocable sessions with expiry and logout, timing-equalised login, tenant checks that return 404, production config guards, live modes refused at startup.

Gaps (from code):

- No rate limiting on any route.
- Trial and quota are not enforced, so any registered user can generate indefinitely at your NVIDIA cost.
- `publish_item` has no row lock; two concurrent requests could publish twice once a real adapter exists.
- Token in `localStorage` (7 days). No email verification or password reset.
- `social_connections.auth_data` is plain JSON; encrypt it before storing any token.
- No delete or retention path for knowledge or content.
- No retries for publishing.

## Claims to correct

`apps/web/app/page.tsx` says you can schedule approved posts, track performance metrics and configure a saved weekly schedule. None of these work today. "Train your AI on your business" holds only for the structured profile fields, not uploaded knowledge.

## To publish for real on one platform (estimate: 5 to 7 engineer-weeks)

1. Fix the type errors; use knowledge documents in generation.
2. LinkedIn OAuth, encrypted token storage, publish adapter, idempotency and locking.
3. Scheduler (Celery beat), retries, failure notification.
4. Quotas, rate limits, team invites.

Platform app review is an external lead time that is not in the estimate. Each further platform adds roughly 2 to 3 weeks.
