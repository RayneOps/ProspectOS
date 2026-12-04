# Integrations

Status: Phase 1 design and provider selection. Implementation status is tracked in
`PROJECT_STATUS.md`. An integration that has no credentials is reported as
**not configured**; it is never simulated.

## 1. AI provider — NVIDIA NIM (selected, initial)

- Base URL: `https://integrate.api.nvidia.com/v1` for chat, models, embeddings.
- Reranking: `https://ai.api.nvidia.com/v1/retrieval/<model_slug>/reranking`
  (catalog style) or a self-hosted NIM ranking endpoint, selected by
  `NVIDIA_RERANK_API_STYLE`.
- Auth: `Authorization: Bearer $NVIDIA_API_KEY`.
- Capabilities: chat, JSON object/schema where the model supports it, tool
  calling where the model supports it, streaming, embeddings, reranking.
- Configuration: `NVIDIA_API_KEY`, `NVIDIA_BASE_URL`, `NVIDIA_RERANK_BASE_URL`,
  `NVIDIA_CHAT_MODEL`, `NVIDIA_EMBEDDING_MODEL`, `NVIDIA_RERANK_MODEL`, task
  profiles. No model id is hardcoded in services or agents.
- Status endpoint: `GET /api/v1/ai/providers` reports `configured` based on the
  presence of a key and a non-secret connectivity state. It does not make a live
  call on every page load.

Verification policy: code-level and mocked verification in phase 4. Live
verification only if `NVIDIA_API_KEY` is supplied by the environment. If not,
the final report must say live NVIDIA calls were not verified.

## 2. Data providers

No vendor is contractually selected. The backend therefore defines provider
contracts and ships adapters that are genuinely functional without a vendor,
plus optional commercial adapters that activate only with credentials.

### Provider categories and contracts

| Category | Contract | Normalized output |
|---|---|---|
| Company discovery | `CompanyDiscoveryProvider.search(query, filters, limit)` | `NormalizedCompany` |
| Contact discovery | `ContactDiscoveryProvider.search(company, filters, limit)` | `NormalizedContact` |
| Company enrichment | `CompanyEnrichmentProvider.enrich(company)` | fields + sources |
| Contact enrichment | `ContactEnrichmentProvider.enrich(contact)` | fields + sources |
| Email verification | `EmailVerificationProvider.verify(email)` | status, reason, score, raw |
| Search | `SearchProvider.search(query, limit)` | title, url, snippet |
| Website extraction | `WebsiteExtractionProvider.extract(url)` | page metadata, text, links, contacts, JSON-LD |
| Buying signals | `BuyingSignalProvider.find(company)` | signal type, description, source, strength |

Every normalized record carries `source_provider`, `source_ref`, `source_url`,
and `retrieved_at` so source attribution and freshness survive normalization.

### Implemented without vendor credentials

| Provider key | Category | Behavior | Honest limitation |
|---|---|---|---|
| `manual` | companies/contacts | User-supplied companies, domains, contacts and CSV rows | Not discovery; data provenance is the user |
| `website_public` | website extraction, company enrichment, contact discovery, buying signals | Fetches the company's public site through the SSRF-safe fetcher; extracts title, description, products/services text, social links, public mailto/phone contacts, careers/blog signals | Only public pages; no paid database; emails may be generic |
| `builtin` | email verification | Syntax, domain MX lookup, role-account and disposable-domain risk | Does not prove mailbox existence; reports `unknown`/`risky` honestly |
| `companies_house` | company discovery/enrichment | UK Companies House Public Data API, requires `COMPANIES_HOUSE_API_KEY` | UK only; auth is HTTP Basic with the key as username |
| `hunter` | contact discovery/enrichment/verification | Hunter.io v2 Domain Search and Email Verifier, requires `HUNTER_API_KEY` | Paid credits; provider terms and data-processing obligations apply |

Companies House endpoint verified:
`GET https://api.company-information.service.gov.uk/search/companies?q=...`
(API key auth). Hunter endpoints verified:
`GET https://api.hunter.io/v2/domain-search?domain=...&api_key=...` and
`GET https://api.hunter.io/v2/email-verifier?email=...&api_key=...`.

### Researched but not integrated

| Provider type | Examples | Decision |
|---|---|---|
| B2B contact databases | Apollo, ZoomInfo, Cognism, Lusha | Commercial contracts and data-processing terms required; adapter interface ready |
| Enrichment | Clearbit (legacy), People Data Labs | Evaluate when a customer contract exists |
| Search APIs | Brave Search, Bing, SerpAPI, Tavily | A search provider is required for open-web market research; not approved/configured in V1 |
| Email verification | ZeroBounce, NeverBounce, MillionVerifier | Built-in + Hunter available; dedicated verifier adapter can be added |
| Web scraping | Firecrawl, Browserless | SSRF-safe native extraction is sufficient for public static pages; JS-heavy sites may need an approved provider |

Unconfigured providers appear in `GET /api/v1/prospecting/providers` with
`configured=false` and a reason. Discovery requests against them return
`409 provider_not_configured`. They never return fabricated prospects.

## 3. Email sending

### Resend (adapter)
- Endpoint: `POST https://api.resend.com/emails`.
- Auth: Bearer API key, stored encrypted in a sending account or integration
  config.
- Fields: `from`, `to`, `subject`, `html`, `text`, `reply_to`, optional headers.
- Delivery events arrive by webhook, verified with a shared secret.

### SMTP (adapter)
- Standard `smtplib` with STARTTLS or implicit TLS.
- Config: host, port, username, password, use_tls, use_ssl. Encrypted at rest.
- Suitable for customer-owned mailboxes; deliverability is the customer's
  responsibility.

### Inbound replies
- Webhook `POST /api/v1/pipeline/inbound-email` with
  `X-ProspectOS-Webhook-Secret` (constant-time comparison), for providers that
  can forward inbound mail.
- IMAP polling adapter for configured sending accounts: fetches unseen messages,
  parses MIME, matches the sender to a contact, creates conversation/message/reply.
- Manual reply ingestion endpoint for testing and for channels not yet wired.

### Not implemented
- Google Workspace / Microsoft 365 OAuth sending and calendar. The adapter
  interface and UI configuration surface are planned; OAuth app registration is
  a deployment task. Do not claim these are connected.

## 4. Calendar

- V1 stores meetings, attendees, times and timezone, and generates a downloadable
  ICS file (`GET /api/v1/pipeline/meetings/{id}/ics`). This is real and requires
  no external account.
- `CalendarProvider` interface exists for future Google/Microsoft adapters.
- Creating a calendar event externally is **not** implemented and is reported as
  not configured.

## 5. Webhooks

| Endpoint | Secret | Purpose |
|---|---|---|
| `POST /api/v1/outreach/webhooks/{provider}` | `OUTREACH_WEBHOOK_SECRET` | delivery/bounce/complaint events |
| `POST /api/v1/pipeline/inbound-email` | `INBOUND_EMAIL_WEBHOOK_SECRET` | inbound replies |

Both enforce body size limits, constant-time secret comparison, idempotency, and
audit logging. They do not trust provider-supplied account IDs; the workspace is
resolved from a configured sending account or an explicit provider mapping.

## 6. Credential storage and status

- UI-entered provider credentials are encrypted with Fernet and stored in
  `integration_configs.config_encrypted` or
  `sending_accounts.config_encrypted`.
- API responses return `configured`, `status`, `last_checked_at`, and masked
  metadata only.
- Environment-level credentials (NVIDIA, Hunter, Companies House) are read by the
  backend only. The frontend displays whether they are present, never their value.
- A `test connection` action exists for sending accounts and integration configs.
  It performs a real, bounded call (or a real SMTP connect) and records the
  result. It does not claim success when the provider rejects the credential.
