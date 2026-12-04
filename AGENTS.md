# AGENTS.md — OpenCode project instructions

Read this file and `docs/engineering/HANDOVER.md` before changing anything.
`CLAUDE.md` is the equivalent portable guidance file.

## Mission

Implement ProspectOS, the RayneOps Autonomous GTM Operating System, through four
sequential phases: (1) foundation and architecture, (2) complete backend,
(3) complete frontend, (4) verification, remediation, and handover.

## Hard rules

- Real functionality only. Never present placeholders, mocks, or fabricated
  data as working features.
- Provider adapters only. NVIDIA model ids come from settings, never literals in
  business logic. Data providers are registered adapters.
- Backend enforces authorization; every customer-owned record has account and
  workspace ownership.
- Secrets never enter source control, logs, API responses, or the browser.
- Alembic migrations for every schema change.
- No production deployment or production database work.
- Phases 1–3: do not run tests, builds, lint, type checks, or automated checks.
  Phase 4 is the only verification phase. Report only commands actually run.
- Update the engineering docs and `HANDOVER.md` at the end of each phase.
- Keep changes scoped. Do not rewrite working code without documenting why.

## Repository map

```
apps/api/app/
  api/v1/        versioned routers (thin)
  core/          settings, security, errors, logging, rate limits
  db/            engine, session, base
  models/        SQLAlchemy models
  schemas/       Pydantic request/response contracts
  services/      domain services and orchestration
  repositories/  reusable query helpers where useful
  integrations/  data, email, calendar, webhook providers
  ai/            provider abstraction, NVIDIA NIM, prompts, usage
  agents/        registry, orchestrator, tool registry, definitions
  tasks/         Celery tasks
  worker/        Celery application
apps/web/src/
  app/           App Router routes
  components/    reusable UI and feature components
  lib/           API client, auth, workspace, formatting
workers/celery/  worker operations notes and start scripts
docs/engineering mandatory living documentation
packages/shared-contracts  OpenAPI snapshot and cross-app enums
```

## API conventions

- Base path `/api/v1`.
- Bearer access token; refresh via httpOnly cookie.
- `X-Workspace-Id` selects the workspace; membership is validated server-side.
- Lists: `{items,total,page,page_size}`.
- Errors: `{error:{code,message,details,request_id}}`.
- Mutations that can take time create a `BackgroundTask` and return `202` with
  the task record.
- Campaign sending requires an approved campaign, explicit launch, and the
  `OUTREACH_LIVE_SENDING` kill switch.

## Safety

Do not let agents send communications, change settings, or take consequential
actions without the configured permission and approval policy. Treat automated
replies (out-of-office, bounces) as non-buying signals. Respect suppression and
unsubscribe records.
