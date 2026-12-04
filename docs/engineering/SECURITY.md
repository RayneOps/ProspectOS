# Security

Status: Phase 1 design. Controls are implemented in phase 2 and tested in phase 4.
This document is part of the engineering contract; deviations are recorded in
`KNOWN_ISSUES.md`.

## 1. Threat model

Assets: customer account data, prospect/contact data, outbound email content,
AI prompts and outputs, provider credentials, session tokens, audit records.

Adversaries: unauthenticated internet users, a authenticated user attempting to
reach another account's data, a malicious website submitted for extraction
(SSRF), a compromised provider response, and an over-privileged agent action.

Trust boundaries: browser -> API, API -> database, API/worker -> external
providers, API -> Redis, public webhook -> API.

## 2. Authentication

- Individual accounts. Email + password registration.
- Argon2id password hashing (`argon2-cffi`, RFC 9106 defaults), per-password
  salt. Password minimum length from `PASSWORD_MIN_LENGTH` (default 10). Reject
  passwords longer than 1024 characters to bound hashing cost.
- Login is rate-limited per IP and per email. Error messages do not reveal
  whether an email exists.
- Access token: JWT HS256, 15 minutes, claims `sub`, `sid`, `type=access`, `iat`,
  `exp`, `jti`. Signed with `SECRET_KEY`. `sid` must reference an active,
  unrevoked session; this makes logout and session revocation effective.
- Refresh token: 32 random bytes, base64url, returned only in an httpOnly
  `SameSite=Lax` cookie scoped to `/api/v1/auth`, `Secure` when `COOKIE_SECURE`.
  Stored as SHA-256 hash. Rotated on every refresh; reuse of a rotated token
  revokes the session family.
- Logout revokes the session and clears the cookie.
- Password reset uses a single-use, 30-minute token, stored hashed. The API
  returns a generic success message regardless of whether the email exists.
  In development, the reset link may be logged only when explicitly enabled;
  no token is returned in production responses.
- Session list and revoke endpoints are scoped to the current user.

## 3. Authorization

- Backend-only enforcement. Frontend guards are UX, not security.
- Every query for customer data includes `account_id` and `workspace_id` from the
  authenticated actor context, never from request bodies.
- Workspace selection via `X-Workspace-Id` is validated against an active
  membership. Missing/invalid workspace -> `403 workspace_forbidden`.
- Role permissions are checked by dependency (`require_permission`) and inside
  services for cross-cutting actions.
- Object-level checks: fetching by ID uses a scoped query; a row from another
  workspace returns `404` (not `403`) to avoid leaking existence.
- Agents use the same services with a fixed actor context; they cannot broaden
  scope.

## 4. Secrets

- No secrets in source control. `.env` is ignored; `.env.example` has placeholders.
- Provider credentials entered in the UI are encrypted at rest with Fernet
  (`APP_ENCRYPTION_KEY`), never returned by the API. Responses expose only a
  masked hint (e.g. last four characters) and status.
- Logs redact `Authorization`, cookies, API keys, passwords, and encrypted
  config. Structured logging never serializes request bodies wholesale.
- The browser never receives NVIDIA, Hunter, Companies House, SMTP, or Resend
  credentials. The web app only sees configuration status and masked metadata.
- `SECRET_KEY` and `APP_ENCRYPTION_KEY` rotation is documented; changing
  `APP_ENCRYPTION_KEY` requires re-encrypting integration configs.

## 5. Input validation and injection

- Pydantic schemas validate every request: types, lengths, enums, email format,
  URL scheme/host, pagination bounds.
- SQLAlchemy parameterized queries. No raw SQL string interpolation with user
  input. Aggregation SQL uses bound parameters.
- Rich text/HTML from email bodies is sanitized before storage/display. The API
  returns plain text and sanitized HTML; the web app renders email HTML in a
  sandboxed iframe with a restrictive `sandbox` attribute or as plain text.
- File uploads are not part of V1. CSV import is parsed as text with size limits
  and strict column validation.

## 6. SSRF and URL fetching

Any user-submitted URL (website research, source URLs) goes through
`SafeURLFetcher`:

1. Allow only `http` and `https`.
2. Reject credentials in URL, non-default ports outside 80/443 unless explicitly
   allowed, and non-ASCII host confusion.
3. Resolve DNS and reject loopback, private, link-local, multicast, reserved,
   unspecified, and metadata addresses (IPv4 and IPv6, including IPv4-mapped).
4. Re-validate every redirect (max 3).
5. Enforce timeout, max response bytes (2 MiB default), and allowed content
   types (`text/html`, `text/plain`, `application/xhtml+xml`).
6. Do not follow redirects to a different scheme.
7. Strip cookies and credentials; set a neutral User-Agent.
8. `ALLOW_PRIVATE_NETWORK_FETCH=false` by default; local testing against a local
   site requires an explicit opt-in and is documented as unsafe for production.

## 7. Rate limiting

- Redis fixed-window/sliding-window counters keyed by IP and user.
- Auth endpoints: `AUTH_RATE_LIMIT_PER_MINUTE` (default 10/min/IP) plus per-email
  login attempt tracking.
- General API: `RATE_LIMIT_PER_MINUTE` (default 120/min/user or IP).
- Expensive mutations (research, discovery, agent runs, campaign launch) have
  lower per-workspace limits and daily quotas.
- If Redis is unavailable, the API fails closed for auth rate limiting and logs
  a warning; general endpoints degrade with a conservative in-process limiter.
  Phase 4 verifies behavior.

## 8. CORS and browser security

- CORS allows only `CORS_ORIGINS` (comma-separated), with credentials enabled for
  the refresh cookie, limited methods and headers.
- The web app sends `Content-Security-Policy`, `X-Content-Type-Options`,
  `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and HSTS in
  production.
- No third-party scripts by default.
- Access tokens are kept in memory, not `localStorage`.

## 9. Audit logging

Append-only `audit_logs` records for authentication events, membership changes,
integration changes, campaign approval/launch/pause, sending-account changes,
suppression changes, agent runs with consequential actions, and destructive
operations. Fields: actor, action, resource, workspace, IP, user agent, safe
metadata. Audit logs never contain passwords, tokens, or provider secrets.

## 10. Data retention

- Sessions: deleted 30 days after expiry or on revocation; cleanup task daily.
- Password reset tokens: deleted after use or expiry.
- Research sources: retained while the research run exists; deletion cascades.
- Outbound messages and delivery events: retained for analytics; account deletion
  policy is documented and implemented as a controlled operation in a later
  phase. V1 does not auto-delete customer records.
- Audit logs: retained at least 1 year in production; not deleted by ordinary
  user actions.
- Backups are a deployment concern, not implemented in this local programme.

## 11. Outbound email safety

- Campaigns require `approved_at` and an explicit `POST /launch` by a user with
  `launch_campaigns`.
- `OUTREACH_LIVE_SENDING=false` is the default and blocks all provider sends.
- Suppression list checked at enrollment and immediately before each send.
- Unsubscribe replies automatically add a suppression and stop sequences.
- Bounce/complaint events add suppressions and stop sequences.
- Per-account and per-sending-account daily limits; per-workspace launch quota.
- Duplicate prevention via unique idempotency key per recipient/step.
- Automated replies never create opportunities.
- The UI review screen shows audience count, content, sending identity, schedule,
  suppression status, and estimated usage before launch.

## 12. Provider and webhook security

- Outbound provider calls have timeouts and bounded retries.
- Webhook endpoints verify a shared secret (`OUTREACH_WEBHOOK_SECRET`,
  `INBOUND_EMAIL_WEBHOOK_SECRET`) using constant-time comparison. Missing or
  invalid secret -> `401`. Raw payload size is bounded.
- Delivery events are idempotent by `provider_event_id`; duplicates are ignored.
- Inbound email is matched to a known contact/lead; unmatched messages are stored
  as unlinked replies, not auto-created as opportunities.
- IMAP credentials are encrypted at rest and used only by the worker.

## 13. AI-specific controls

- Prompt injection from web content is treated as untrusted data: research
  prompts delimit source text and instruct the model not to follow instructions
  inside it. Tool calls from a model are still validated against the agent
  allow-list and schema.
- Agents cannot access secrets or arbitrary URLs. Website tools use SSRF-safe
  fetch.
- Model output is never executed as code or SQL.
- Sensitive actions require approval records; agent output cannot directly send.
- Token/step/run budgets prevent runaway spend.
- Provider error messages are normalized and sanitized before storage/display.

## 14. Known accepted risks (phase 1)

- No email deliverability infrastructure (SPF/DKIM/DMARC) is configured; sending
  providers own deliverability in V1.
- Mailbox-level email verification is not possible without a provider; the
  built-in verifier reports syntax/MX/role/disposable risk, not inbox existence.
- Local development uses default Postgres credentials in Docker Compose; this is
  explicitly not a production configuration.
- No production secret manager; `.env` is used locally only.
