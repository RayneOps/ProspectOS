# L — Integrations and Data Sources

**Research date:** 14 December 2026. Provider terms/pricing can change; recheck before activation.

## Recommended provider strategy
Start with no recurring spend. Use free/manual sources and small capped quotas. Do not activate a paid provider or add a payment card without user approval. Keep providers replaceable behind interfaces.

## Shortlist

### 1. Brave Search API — preferred web discovery candidate, NOT activated
Official pricing: https://api-dashboard.search.brave.com/documentation/pricing
- Search: $5 per 1,000 requests.
- Includes $5 monthly credit (approximately 1,000 Search requests).
- Current documentation says a card is required to activate the plan, even when using only free credits.
- No standalone no-card free plan.
- Recommendation: design the adapter/interface, but do not require Brave credentials for local development or activate until the user explicitly approves payment-card use. A $0 spend cap is not a no-card plan.

### 2. Hunter — preferred limited contact/email provider for pilot evaluation
Free plan information: https://help.hunter.io/en/articles/11060999-what-s-included-in-hunter-s-free-plan
API details: https://help.hunter.io/en/articles/1970956-hunter-api
- Free plan currently states 50 credits/month, no card required, no time limit.
- API access; 30 AI Discover searches/month across app/API/MCP/Agent.
- Discover search is free; email finding and verification consume credits according to endpoint.
- Recommendation: optional, tightly capped contact/email enrichment pilot. Do not rely on Hunter as the only contact source or claim African coverage before measuring it. Verify commercial/API terms and privacy terms before production use.

### 3. Official registries — verification/source candidates, not assumed APIs
- Nigeria CAC: official portal advertises Public Search; API/commercial bulk access not confirmed.
- Rwanda RDB/Registrar General: online business registration portal; public bulk API not confirmed.
- Kenya BRS: official search is fee-based (published official search fees); not free bulk access.
- South Africa CIPC: search moved to BizPortal and login is required.
- Egypt ITDA: initial commercial-entity name/status inquiry described as free; detailed report is paid.
- Morocco OMPIC DirectInfo: legal/financial company information platform; paid/ordered reports may apply.
Use portals manually or via formally authorised interfaces until access and terms are verified. Do not scrape behind logins or automate paid flows.

### 4. OpenCorporates — NOT recommended for initial beta budget
Current published API Essentials package: £225/month for up to 500 API calls/month; higher tiers cost more. https://www.opencorporates.com/pricing/
Recommendation: exclude from V1 dependency due cost unless a later grant/paid pilot funds it.

### 5. User-provided CSV and public company websites — baseline
Use user-imported company/contact lists and permitted public company websites as early sources. Clearly label user-provided data and preserve import provenance. Website fetcher must respect access restrictions and security protections.

## Provider status vocabulary
Candidate → researched → approved → configured → mock-tested → live-tested → production-enabled. Never report a provider as integrated merely because code or an environment variable exists.

## Architecture requirements
- Provider-independent interfaces.
- Timeouts, retries, rate limits and quota checks.
- Track provider, request time, source IDs/URLs and usage.
- Cache only where permitted and useful.
- Distinguish provider-supplied, public, inferred and verified fields.
- Do not silently replace one provider's unverified data with another's verified data.
- Hide provider response bodies/secrets from end users.
- Record errors and usage without logging personal data unnecessarily.
- Ask before introducing paid services or material recurring costs.

## NVIDIA
Use NVIDIA directly for V1 AI, subject to current model/API capability, cost, access and terms verification. Do not make RayneOps AI Gateway a V1 dependency. Existing audit says NVIDIA integration was only stub-tested, not live-tested.

## Budget policy
- Default approved recurring provider spend: **$0/month**.
- No payment card or paid plan activation without explicit user approval.
- Use per-account/workspace quotas and global caps.
- Show usage before a user starts expensive bulk work.
- Stop safely at quota; do not silently incur charges.
- Free credits are shared/capped; do not assume they scale to public self-serve.

## Claude report
For every provider: purpose; source URL; terms reviewed; country coverage; price/free allowance; card requirement; configured status; live call tested yes/no; example response; error/rate handling; quota; known limits. Distinguish candidate/researched/configured/mock/live.
