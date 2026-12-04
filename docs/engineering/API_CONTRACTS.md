# API Contracts

Status: Phase 1 planned contract. Phase 2 implements it and updates this file with
any deviations. The FastAPI OpenAPI document is authoritative for field-level
schemas; this document records conventions, resources, and workflow rules.

Base path: `/api/v1`. All endpoints require a Bearer access token except
`/health/*`, `/auth/register`, `/auth/login`, `/auth/refresh`,
`/auth/forgot-password`, `/auth/reset-password`, and signed provider webhooks.

## Envelopes

List:

```json
{ "items": [], "total": 0, "page": 1, "page_size": 25 }
```

Error:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Human-readable summary",
    "details": [{"field": "email", "message": "Invalid email"}],
    "request_id": "..."
  }
}
```

Common status codes: `400` bad request, `401` unauthenticated, `403`
permission/workspace denied, `404` not found in this workspace, `409` conflict or
provider not configured, `422` schema validation, `429` rate limited, `502`
provider failure, `503` dependency unavailable.

Async mutations return `202` with a `BackgroundTask` object:
`{id, task_type, queue, status, progress, result, error, created_at, completed_at}`.

Pagination query: `page` (1-based), `page_size` (1-100, default 25), `sort`
(`field` or `-field`), plus resource filters documented below.

## Authentication

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/register` | `{email,password,full_name,account_name?}`; creates user, personal account, default workspace, owner membership, default pipeline stages; returns access token and sets refresh cookie |
| POST | `/auth/login` | `{email,password}`; rate limited; returns access token + cookie |
| POST | `/auth/refresh` | reads refresh cookie (or `{refresh_token}` for non-browser clients); rotates; returns access token |
| POST | `/auth/logout` | revokes current session; clears cookie |
| GET | `/auth/me` | user, memberships, current workspace, permissions |
| PATCH | `/auth/me` | `{full_name,timezone}` |
| POST | `/auth/change-password` | `{current_password,new_password}`; revokes other sessions |
| POST | `/auth/forgot-password` | generic success |
| POST | `/auth/reset-password` | `{token,new_password}` |
| GET | `/auth/sessions` | current user's active sessions |
| DELETE | `/auth/sessions/{id}` | revoke one session |
| DELETE | `/auth/sessions` | revoke all other sessions |

## Accounts, workspaces, members

| Method | Path | Notes |
|---|---|---|
| GET | `/accounts` | accounts the user belongs to |
| GET | `/accounts/{id}` | membership required |
| PATCH | `/accounts/{id}` | owner/admin; name only in V1 |
| GET | `/workspaces` | workspaces in accessible accounts |
| POST | `/workspaces` | admin/owner; `{account_id,name,timezone}` |
| GET | `/workspaces/{id}` | |
| PATCH | `/workspaces/{id}` | admin/owner; name/timezone |
| GET | `/workspaces/{id}/members` | |
| POST | `/workspaces/{id}/members` | owner/admin; invite existing user by email with role |
| PATCH | `/workspaces/{id}/members/{membership_id}` | role/status |
| DELETE | `/workspaces/{id}/members/{membership_id}` | cannot remove last owner |
| GET | `/workspaces/{id}/settings` | key/value JSON |
| PUT | `/workspaces/{id}/settings` | upsert keys |
| GET | `/roles` | system roles and permissions |
| GET | `/notifications` | current user, `unread_only` |
| PATCH | `/notifications/{id}/read` | |
| GET | `/search?q=` | companies/contacts/leads/conversations in current workspace |

Workspace selection: `X-Workspace-Id` header. If absent, the user's default
workspace. Every workspace-scoped route also validates the path `{id}` if present.

## Intelligence HQ

| Method | Path | Notes |
|---|---|---|
| GET/POST | `/intelligence/business-profiles` | list/create; one primary per workspace enforced by service |
| GET/PATCH | `/intelligence/business-profiles/{id}` | edit extracted fields |
| POST | `/intelligence/business-profiles/{id}/confirm` | mark confirmed |
| POST | `/intelligence/website/extract` | `{url,business_profile_id?}` -> 202 task; creates research run |
| POST | `/intelligence/research` | `{research_type,query,urls[],icp_id?}` -> 202 task |
| GET | `/intelligence/research-runs` | filter `research_type,status` |
| GET | `/intelligence/research-runs/{id}` | run + findings + sources summary |
| GET | `/intelligence/research-runs/{id}/sources` | |
| GET | `/intelligence/research-runs/{id}/findings` | |
| GET/POST | `/intelligence/competitors` | create manually or from research |
| PATCH/DELETE | `/intelligence/competitors/{id}` | |
| GET/POST | `/intelligence/icps` | |
| GET/PATCH/DELETE | `/intelligence/icps/{id}` | PATCH creates a new version when content changes |
| GET | `/intelligence/icps/{id}/versions` | |
| GET | `/intelligence/icps/{id}/versions/{number}` | |
| POST | `/intelligence/icps/{id}/generate` | AI proposal -> 202 task; does not auto-activate |
| GET/POST | `/intelligence/segments` | |
| PATCH/DELETE | `/intelligence/segments/{id}` | |
| GET/POST | `/intelligence/signals` | |
| POST | `/intelligence/signals/research` | website-derived signal scan -> 202 |

Research responses distinguish `is_inference` and link evidence to
`research_sources`. AI claims without a source are inference, never "verified".

## Prospecting HQ

| Method | Path | Notes |
|---|---|---|
| GET | `/prospecting/providers` | provider registry with `configured`, categories, reason |
| GET/POST | `/prospecting/companies` | manual create with source attribution |
| GET/PATCH/DELETE | `/prospecting/companies/{id}` | |
| POST | `/prospecting/companies/import` | CSV/text domains, idempotent by domain |
| POST | `/prospecting/discover/companies` | `{provider,query,filters,limit}` -> 202 |
| GET/POST | `/prospecting/contacts` | manual create |
| GET/PATCH | `/prospecting/contacts/{id}` | |
| POST | `/prospecting/discover/contacts` | `{provider,company_id,limit,filters}` -> 202 |
| POST | `/prospecting/companies/{id}/enrich` | 202 |
| POST | `/prospecting/contacts/{id}/enrich` | 202 |
| POST | `/prospecting/contacts/{id}/verify` | 202; provider optional |
| GET/POST | `/prospecting/leads` | create from contact or list; dedupe by contact |
| GET/PATCH | `/prospecting/leads/{id}` | status/owner edits |
| POST | `/prospecting/leads/{id}/qualify` | deterministic score + optional AI explanation |
| POST | `/prospecting/leads/qualify-batch` | `{lead_ids}` -> 202 |
| GET | `/prospecting/leads/{id}/score` | latest score + components |
| GET/POST | `/prospecting/lead-lists` | |
| GET/PATCH/DELETE | `/prospecting/lead-lists/{id}` | |
| POST | `/prospecting/lead-lists/{id}/members` | `{lead_ids}`; same-workspace check |
| DELETE | `/prospecting/lead-lists/{id}/members/{lead_id}` | |
| GET | `/prospecting/leads/{id}/enrichment` | records |
| GET | `/prospecting/leads/{id}/verification` | records |
| GET | `/prospecting/signals` | workspace buying signals |

Discovery is provider-backed. No provider -> `409 provider_not_configured`; no
results -> empty list with `provider` metadata. Never fabricated.

## Outreach HQ

| Method | Path | Notes |
|---|---|---|
| GET/POST | `/outreach/templates` | |
| GET/PATCH/DELETE | `/outreach/templates/{id}` | |
| GET/POST | `/outreach/campaigns` | draft |
| GET/PATCH/DELETE | `/outreach/campaigns/{id}` | edits to approved campaigns reset to `pending_approval` |
| POST | `/outreach/campaigns/{id}/steps` | |
| PATCH/DELETE | `/outreach/campaigns/{id}/steps/{step_id}` | |
| POST | `/outreach/campaigns/{id}/recipients` | `{lead_ids}`; excludes suppressed |
| GET | `/outreach/campaigns/{id}/recipients` | |
| POST | `/outreach/campaigns/{id}/personalize` | 202 AI draft per recipient |
| POST | `/outreach/campaigns/{id}/request-approval` | status -> `pending_approval` |
| POST | `/outreach/campaigns/{id}/approve` | requires `launch_campaigns`; records approver |
| POST | `/outreach/campaigns/{id}/launch` | approved + kill switch on; creates messages, returns 202 |
| POST | `/outreach/campaigns/{id}/pause` | |
| POST | `/outreach/campaigns/{id}/resume` | |
| POST | `/outreach/campaigns/{id}/cancel` | |
| GET | `/outreach/campaigns/{id}/messages` | |
| GET | `/outreach/campaigns/{id}/preview` | audience count, suppression count, estimated usage |
| GET | `/outreach/messages/{id}` | |
| GET/POST | `/outreach/sending-accounts` | credentials encrypted |
| PATCH/DELETE | `/outreach/sending-accounts/{id}` | |
| POST | `/outreach/sending-accounts/{id}/test` | real bounded test; no campaign send |
| GET/POST | `/outreach/suppressions` | |
| DELETE | `/outreach/suppressions/{id}` | manual removal only |
| GET | `/outreach/delivery-events` | filter message/campaign/type |
| POST | `/outreach/webhooks/{provider}` | signed; no auth bearer |

Sending accounts never return `config` or secrets. Only `configured`, `provider`,
`from_email`, status, limits, and masked hints.

## Pipeline HQ

| Method | Path | Notes |
|---|---|---|
| GET/POST | `/pipeline/stages` | defaults seeded |
| PATCH | `/pipeline/stages/{id}` | rename/reorder; system stages limited |
| GET/POST | `/pipeline/conversations` | |
| GET | `/pipeline/conversations/{id}` | |
| GET | `/pipeline/conversations/{id}/messages` | |
| POST | `/pipeline/conversations/{id}/read` | clear unread |
| GET | `/pipeline/replies` | filter classification/lead |
| POST | `/pipeline/replies/ingest` | manual raw email ingestion |
| POST | `/pipeline/replies/{id}/classify` | rule + AI; returns classification |
| PATCH | `/pipeline/replies/{id}/classification` | manual override |
| POST | `/pipeline/inbound-email` | signed webhook |
| GET/POST | `/pipeline/opportunities` | |
| GET/PATCH | `/pipeline/opportunities/{id}` | |
| POST | `/pipeline/opportunities/{id}/stage` | `{stage_id,note?}` |
| GET/POST | `/pipeline/meetings` | |
| GET/PATCH | `/pipeline/meetings/{id}` | |
| GET | `/pipeline/meetings/{id}/ics` | `text/calendar` |
| GET/POST | `/pipeline/activities` | |
| GET/POST | `/pipeline/notes` | |
| GET | `/pipeline/summary` | counts by stage/status |

Reply categories: `not_interested`, `interested`, `meeting_request`,
`out_of_office`, `referral`, `unsubscribe`, `bounce`, `unclassified`.
`out_of_office`, `bounce`, `unsubscribe` never create opportunities.

## Analytics HQ

| Method | Path | Notes |
|---|---|---|
| GET | `/analytics/overview` | `from,to`; dashboard metrics |
| GET | `/analytics/prospecting` | discovered, verified, qualified, sources, freshness |
| GET | `/analytics/outreach` | sent, delivered, bounced, replies, positive replies |
| GET | `/analytics/pipeline` | conversations, opportunities, meetings, conversion |
| GET | `/analytics/funnel` | stage counts and conversion rates |
| GET | `/analytics/costs` | AI, data provider, campaign; cost per qualified lead/meeting |
| GET | `/analytics/ai` | tokens, requests, models, agents, latency, failures |
| GET | `/analytics/providers` | provider usage and reliability |
| POST | `/analytics/aggregate` | recompute daily rollups (admin/worker) |

All analytics are computed from persisted rows. Empty workspaces return zeros and
`insufficient_data` flags, never seeded demo numbers.

## AI and agents

| Method | Path | Notes |
|---|---|---|
| GET | `/ai/providers` | configured providers, models, capabilities, no secrets |
| GET | `/ai/executions` | filter status/model/agent |
| GET | `/ai/executions/{id}` | safe request metadata and usage |
| POST | `/ai/chat` | authenticated internal chat completion (non-streaming) |
| POST | `/ai/chat/stream` | SSE stream; usage recorded on completion |
| GET | `/agents` | registry definitions, tools, permissions |
| GET | `/agents/runs` | |
| POST | `/agents/runs` | `{agent_key,input}` -> 202; permission and quota checks |
| GET | `/agents/runs/{id}` | run + steps |
| POST | `/agents/runs/{id}/cancel` | queued/running |
| GET | `/agents/approvals` | pending approvals for workspace |
| POST | `/agents/approvals/{id}/approve` | executes the approved action if registered |
| POST | `/agents/approvals/{id}/reject` | |

Agent runs never accept account/workspace IDs from the body. Sensitive tool calls
return `approval_required` and create an approval; they do not execute.

## Tasks and integrations

| Method | Path | Notes |
|---|---|---|
| GET | `/tasks` | filter type/status |
| GET | `/tasks/{id}` | |
| POST | `/tasks/{id}/cancel` | best effort; sets cancel flag |
| GET | `/integrations/catalog` | supported providers and required config keys |
| GET/POST | `/integrations` | configs; secrets encrypted |
| PATCH/DELETE | `/integrations/{id}` | |
| POST | `/integrations/{id}/test` | real bounded connectivity test |

## Health

| Method | Path | Notes |
|---|---|---|
| GET | `/health/live` | process alive |
| GET | `/health/ready` | DB and Redis connectivity |
| GET | `/health` | alias of ready with version/environment |

Health responses expose no secrets and no internal stack traces.

## Filtering and sorting conventions

- Date filters: `from`, `to` ISO-8601 UTC, inclusive `from`, exclusive `to`.
- Text search: `q` (case-insensitive, workspace-scoped).
- Status filters accept comma-separated values.
- Sort: `sort=created_at` ascending, `sort=-created_at` descending. Allowed fields
  are per resource; unknown fields return `422`.
- Page size max 100.

## Contract change policy

Any endpoint, field, or enum change updates: the FastAPI schema, this document,
`packages/shared-contracts`, and the web API types. Breaking changes require a new
API version; V1 is additive-only after phase 3 freeze except for remediation.
