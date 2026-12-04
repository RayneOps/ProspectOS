# Database Design

Status: Phase 1 design; tables are implemented in phase 2 and verified in phase 4.

PostgreSQL 16. SQLAlchemy 2 declarative models. Alembic migrations are the only
way schema changes reach a database. All timestamps are `TIMESTAMPTZ` in UTC.
Primary keys are UUIDv4 (`uuid.uuid4`) unless a table is a pure join table.

## Conventions

- `id UUID PRIMARY KEY`
- `account_id UUID NOT NULL REFERENCES accounts(id) ON DELETE CASCADE`
- `workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE`
- `created_at`, `updated_at` (`TIMESTAMPTZ NOT NULL DEFAULT now()`)
- Soft deletion only where product semantics require it (`users.deleted_at`);
  otherwise hard delete with FK cascades and audit records.
- Money stored as `NUMERIC(14,4)` plus ISO currency; token costs as
  `NUMERIC(18,8)`.
- Provider payloads stored in `JSONB` with a `source_provider`, `source_ref`,
  `source_url`, and `data_freshness_at` where the row represents external data.
- Enums are PostgreSQL `VARCHAR` with application-level validation (SQLAlchemy
  `Enum(..., native_enum=False)`), so adding a value does not require a type
  migration but still validates at the ORM boundary.

## Ownership

Every customer-owned table carries `account_id` and `workspace_id`, both
indexed. Composite indexes lead with `workspace_id` for the common access path.
The database does not rely on row-level security; the service layer always
scopes queries. Phase 4 tests cross-workspace access rejection.

## Identity

### users
`id`, `email` (unique, lowercased), `password_hash` (Argon2id), `full_name`,
`is_active`, `email_verified_at`, `last_login_at`, `created_at`, `updated_at`,
`deleted_at`.
Indexes: unique `email`; `deleted_at`.

### accounts
`id`, `name`, `slug` (unique), `owner_user_id`, `status`, `plan`,
`created_at`, `updated_at`.
A personal account is created at registration. `owner_user_id` is the founding
user; membership roles carry day-to-day authority.

### workspaces
`id`, `account_id`, `name`, `slug`, `is_default`, `timezone`,
`created_at`, `updated_at`. Unique `(account_id, slug)`. One default workspace
per account for V1.

### roles
`id`, `account_id` (nullable for system roles), `key`, `name`, `description`,
`permissions` JSONB, `is_system`, `created_at`. Unique `(account_id, key)`.
System roles: `owner`, `admin`, `member`, `viewer`.

### memberships
`id`, `account_id`, `user_id`, `role_id`, `status` (`active`, `invited`,
`suspended`), `created_at`, `updated_at`. Unique `(account_id, user_id)`.
Indexes: `user_id`, `account_id`.

### sessions
`id`, `user_id`, `token_hash` (SHA-256, unique), `expires_at`, `revoked_at`,
`replaced_by_id`, `ip_address`, `user_agent`, `created_at`, `last_used_at`.
Refresh tokens are opaque and rotated. Access JWTs carry `sid`; revoking the
session invalidates refresh and future access-token checks for that session.

### password_reset_tokens
`id`, `user_id`, `token_hash`, `expires_at`, `used_at`, `created_at`.

### email_verification_tokens
`id`, `user_id`, `token_hash`, `expires_at`, `used_at`, `created_at`.

## Intelligence

### business_profiles
`id`, ownership, `company_name`, `website_url`, `description`, `industry`,
`products` JSONB, `services` JSONB, `target_markets` JSONB,
`value_proposition`, `differentiators` JSONB, `employee_range`, `country`,
`confidence`, `status` (`draft`, `extracted`, `confirmed`), `is_primary`,
`extracted_data` JSONB, `created_by_user_id`, timestamps.
Index: `(workspace_id, is_primary)`.

### research_runs
`id`, ownership, `research_type` (`website`, `market`, `competitor`,
`buying_signals`, `segmentation`), `status` (`queued`, `running`, `succeeded`,
`failed`, `cancelled`), `query`, `input` JSONB, `summary`, `error`,
`agent_run_id`, `background_task_id`, `started_at`, `completed_at`,
`created_by_user_id`, timestamps.
Index: `(workspace_id, research_type, created_at)`.

### research_sources
`id`, ownership, `research_run_id`, `url`, `title`, `publisher`,
`source_type`, `retrieved_at`, `content_hash`, `excerpt`, `confidence`,
`metadata` JSONB. Unique `(research_run_id, content_hash)`.

### research_findings
`id`, ownership, `research_run_id`, `category`, `statement`, `evidence`,
`source_id`, `confidence`, `is_inference` (boolean, default true),
`metadata` JSONB, `created_at`.
`is_inference=false` requires a source; services enforce this. AI output is
always stored as inference unless it quotes a retrieved source.

### competitors
`id`, ownership, `name`, `website_url`, `description`, `positioning`,
`strengths` JSONB, `weaknesses` JSONB, `source_id`, `research_run_id`,
timestamps. Unique `(workspace_id, lower(website_url))` where URL is present.

### icp_definitions
`id`, ownership, `name`, `description`, `status` (`draft`, `active`,
`archived`), `current_version_number`, `created_by_user_id`, timestamps.
Index: `(workspace_id, status)`.

### icp_versions
`id`, ownership, `icp_id`, `version_number`, `content` JSONB (firmographics,
technographics, signals, pains, triggers, exclusions, decision roles),
`rationale`, `evidence_finding_ids` JSONB, `created_by_user_id`,
`created_at`. Unique `(icp_id, version_number)`. Versions are immutable; edits
create a new version and move `current_version_number`.

### market_segments
`id`, ownership, `icp_id` nullable, `name`, `description`, `criteria` JSONB,
`size_estimate`, `priority`, `status`, timestamps.

### buying_signals
`id`, ownership, `company_id` nullable, `signal_type`, `description`,
`source_id`, `strength` (0-100), `detected_at`, `metadata` JSONB, timestamps.
Index: `(workspace_id, detected_at)`.

## Prospecting

### companies
`id`, ownership, `name`, `domain_normalized`, `website_url`, `linkedin_url`,
`industry`, `employee_count`, `employee_range`, `revenue_range`, `country`,
`city`, `description`, `technologies` JSONB, `source_provider`, `source_ref`,
`source_url`, `data_freshness_at`, `raw_data` JSONB, timestamps.
Unique `(workspace_id, domain_normalized)` where not null. Index:
`(workspace_id, name)`.

### contacts
`id`, ownership, `company_id`, `first_name`, `last_name`, `full_name`, `title`,
`seniority`, `department`, `email`, `email_normalized`, `linkedin_url`, `phone`,
`country`, `source_provider`, `source_ref`, `source_url`, `data_freshness_at`,
`raw_data` JSONB, `status`, timestamps.
Unique `(workspace_id, email_normalized)` where not null; index
`(company_id)`, `(workspace_id, last_name)`.

### leads
`id`, ownership, `contact_id`, `company_id`, `icp_id`, `status`, `score`
(`NUMERIC(5,2)`), `score_breakdown` JSONB, `qualification_status`,
`qualification_reason`, `source_provider`, `source_ref`, `owner_user_id`,
`last_activity_at`, timestamps. Unique `(workspace_id, contact_id)`. Indexes:
`(workspace_id, status)`, `(workspace_id, score desc)`.

### lead_lists / lead_list_members
`lead_lists`: `id`, ownership, `name`, `description`, `created_by_user_id`,
timestamps. `lead_list_members`: `lead_list_id`, `lead_id`, `added_at`,
`added_by_user_id`, PK `(lead_list_id, lead_id)`. Both IDs must belong to the
same workspace; service enforces.

### enrichment_records
`id`, ownership, `company_id` nullable, `contact_id` nullable, `provider`,
`enrichment_type`, `status`, `data` JSONB, `error`, `cost_amount`, `currency`,
`created_at`. Exactly one of company/contact is set (CHECK constraint).

### verification_records
`id`, ownership, `contact_id`, `provider`, `status` (`valid`, `invalid`,
`risky`, `unknown`), `reason`, `details` JSONB, `verified_at`, `cost_amount`,
`created_at`.

### qualification_results
`id`, ownership, `lead_id`, `icp_id`, `score`, `verdict`, `criteria` JSONB,
`explanation`, `model`, `created_at`.

### lead_scores
`id`, ownership, `lead_id`, `score`, `components` JSONB, `rationale`,
`computed_at`. Latest score is denormalized to `leads.score` for filtering.

## Outreach

### email_templates
`id`, ownership, `name`, `subject`, `body_text`, `body_html`, `variables` JSONB,
`category`, `version`, `created_by_user_id`, timestamps.

### campaigns
`id`, ownership, `name`, `goal`, `status`, `icp_id`, `lead_list_id`,
`sending_account_id`, `daily_limit`, `timezone`, `schedule` JSONB,
`approved_by_user_id`, `approved_at`, `started_at`, `completed_at`,
`created_by_user_id`, timestamps. Index `(workspace_id, status)`.

### campaign_steps
`id`, ownership, `campaign_id`, `step_number`, `channel` (`email`),
`template_id`, `delay_days`, `delay_hours`, `condition`, `is_follow_up`,
`subject_override`, `body_override`. Unique `(campaign_id, step_number)`.

### campaign_recipients
`id`, ownership, `campaign_id`, `lead_id`, `contact_id`, `status`, `current_step`,
`enrolled_at`, `next_send_at`, `last_sent_at`, `personalization` JSONB,
`exclusion_reason`. Unique `(campaign_id, lead_id)`. Index
`(campaign_id, status, next_send_at)`.

### sending_accounts
`id`, ownership, `provider` (`resend`, `smtp`), `name`, `from_name`,
`from_email`, `reply_to`, `config_encrypted` (Fernet), `status`, `daily_limit`,
`sent_today`, `last_used_at`, `last_checked_at`, `created_by_user_id`,
timestamps. Unique `(workspace_id, from_email)`. Credentials are never returned
by the API.

### outbound_messages
`id`, ownership, `campaign_id`, `campaign_recipient_id`, `lead_id`,
`contact_id`, `sending_account_id`, `step_id`, `provider_message_id`, `subject`,
`body_text`, `body_html`, `status`, `scheduled_at`, `sent_at`, `delivered_at`,
`error`, `idempotency_key` unique, `created_at`, `updated_at`.
Index `(status, scheduled_at)`.

### follow_up_schedules
`id`, ownership, `campaign_recipient_id`, `step_id`, `scheduled_at`, `status`,
`executed_at`, `created_at`. Unique `(campaign_recipient_id, step_id)`.

### delivery_events
`id`, ownership, `message_id`, `event_type` (`sent`, `delivered`, `bounced`,
`complained`, `opened`, `clicked`, `failed`), `provider_event_id` unique
nullable, `occurred_at`, `payload` JSONB, `created_at`.

### suppressions
`id`, `account_id`, `workspace_id`, `email_normalized`, `reason`
(`unsubscribe`, `bounce`, `complaint`, `manual`), `source`, `created_at`.
Unique `(account_id, email_normalized)`. Suppression is checked before every
send and when a campaign recipient is enrolled.

## Pipeline

### pipeline_stages
`id`, ownership, `key`, `name`, `position`, `is_won`, `is_lost`, `is_system`.
Unique `(workspace_id, key)`. Defaults seeded per workspace: `new`,
`contacted`, `replied`, `meeting`, `proposal`, `won`, `lost`.

### conversations
`id`, ownership, `lead_id`, `campaign_id`, `sending_account_id`, `subject`,
`status` (`open`, `waiting`, `closed`), `last_message_at`, `unread_count`,
timestamps. Unique `(workspace_id, lead_id, campaign_id)` where campaign not null.

### messages
`id`, ownership, `conversation_id`, `direction` (`inbound`, `outbound`),
`message_id_header`, `in_reply_to`, `from_email`, `to_email`, `subject`,
`body_text`, `body_html`, `sent_at`, `received_at`, `provider`, `raw` JSONB,
`created_at`. Unique `(account_id, message_id_header)` where not null.

### replies
`id`, ownership, `message_id`, `conversation_id`, `lead_id`, `classification`,
`confidence`, `sentiment`, `buying_intent`, `rationale`, `classified_by`
(`rule`, `ai`, `manual`), `model`, `created_at`.
Automated replies remain `out_of_office`, `bounce`, or `unsubscribe`; they never
create opportunities automatically.

### reply_classifications
`id`, ownership, `reply_id`, `classification`, `confidence`, `sentiment`,
`buying_intent`, `rationale`, `classified_by`, `model`, `created_at`. History of
reclassifications.

### opportunities
`id`, ownership, `lead_id`, `company_id`, `name`, `stage_id`, `value_amount`,
`currency`, `probability`, `status` (`open`, `won`, `lost`), `owner_user_id`,
`source_campaign_id`, `expected_close_date`, `closed_at`, timestamps.
Index `(workspace_id, status, stage_id)`.

### meetings
`id`, ownership, `lead_id`, `opportunity_id`, `title`, `description`, `status`,
`scheduled_start`, `scheduled_end`, `timezone`, `location`, `meeting_url`,
`attendees` JSONB, `calendar_provider`, `calendar_event_id`,
`created_by_user_id`, timestamps. Index `(workspace_id, scheduled_start)`.

### activities
`id`, ownership, `lead_id` nullable, `opportunity_id` nullable, `contact_id`
nullable, `activity_type`, `subject`, `body`, `occurred_at`,
`actor_user_id`, `metadata` JSONB, `created_at`. Index
`(workspace_id, occurred_at desc)`.

### notes
`id`, ownership, `lead_id` nullable, `opportunity_id` nullable, `body`,
`created_by_user_id`, timestamps.

## Analytics and infrastructure

### usage_events
`id`, ownership, `event_type` (`ai_request`, `ai_tokens`, `data_provider`,
`email_sent`, `email_verification`), `provider`, `model`, `quantity`, `unit`,
`cost_amount`, `currency`, `metadata` JSONB, `agent_run_id`, `lead_id`,
`occurred_at`. Index `(workspace_id, occurred_at)` and
`(workspace_id, event_type, occurred_at)`.

### ai_executions
`id`, ownership, `provider`, `model`, `task_type`, `agent_run_id`, `status`,
`request_meta` JSONB (no secrets, prompt bodies only when explicitly enabled),
`response_summary`, `prompt_tokens`, `completion_tokens`, `total_tokens`,
`cost_amount`, `latency_ms`, `error`, timestamps.

### agent_runs
`id`, ownership, `agent_key`, `status`, `input` JSONB, `output` JSONB, `error`,
`model`, `started_at`, `completed_at`, `created_by_user_id`, `parent_run_id`,
`tokens_used`, `cost_amount`, `max_steps`, `steps_used`, `background_task_id`.
Index `(workspace_id, status, created_at)`.

### agent_steps
`id`, ownership, `agent_run_id`, `step_number`, `step_type` (`model_call`,
`tool_call`, `approval_request`), `tool_name`, `input` JSONB, `output` JSONB,
`status`, `error`, `duration_ms`, `created_at`.

### background_tasks
`id`, ownership, `task_type`, `queue`, `status`, `idempotency_key` unique,
`celery_task_id`, `payload` JSONB, `result` JSONB, `error`, `attempts`,
`max_attempts`, `progress`, `started_at`, `completed_at`, `created_at`,
`created_by_user_id`. Index `(workspace_id, status, created_at)`.

### approvals
`id`, ownership, `action_type`, `resource_type`, `resource_id`, `status`,
`payload` JSONB, `requested_by_agent_run_id`, `requested_by_user_id`,
`decided_by_user_id`, `decision_note`, `created_at`, `decided_at`.
Index `(workspace_id, status)`.

### audit_logs
`id`, ownership, `actor_user_id`, `action`, `resource_type`, `resource_id`,
`ip_address`, `user_agent`, `metadata` JSONB, `created_at`. Append-only.
Index `(workspace_id, created_at desc)`.

### integration_configs
`id`, ownership, `category`, `provider`, `name`, `config_encrypted`, `status`,
`last_checked_at`, `last_error`, `created_by_user_id`, timestamps. Unique
`(workspace_id, category, provider)`. Secrets are Fernet-encrypted and never
returned in plaintext.

### provider_usage_daily
`id`, ownership, `provider`, `usage_date`, `requests`, `units`, `cost_amount`,
`currency`, `metadata` JSONB. Unique `(workspace_id, provider, usage_date)`.

### workspace_settings
`id`, ownership, `key`, `value` JSONB, timestamps. Unique `(workspace_id, key)`.
Used for onboarding state and non-secret preferences.

### notifications
`id`, `user_id`, ownership, `notification_type`, `title`, `body`, `link`,
`read_at`, `created_at`. Index `(user_id, read_at, created_at desc)`.

## Referential and business invariants

1. A contact's company, a lead's contact/company, and all campaign/pipeline
   children must belong to the same workspace. Services check this; FKs alone
   cannot express it because they do not include `workspace_id`.
2. Suppressed emails cannot be enrolled in a campaign.
3. An approved campaign cannot be edited in a way that changes audience or
   message content without returning to `pending_approval`.
4. `outbound_messages.idempotency_key` is unique and derived from
   `campaign_recipient_id:step_id`.
5. ICP versions are immutable; `icp_definitions.current_version_number` points to
   the current version.
6. Research findings marked `is_inference=false` must reference a source.
7. Deleting a workspace cascades customer data. Account deletion is a controlled
   service operation, not an implicit cascade, because audit records must be
   retained according to policy.
