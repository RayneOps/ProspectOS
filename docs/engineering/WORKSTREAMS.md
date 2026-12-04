# Five Workstream Implementation Specifications

These specifications define the product behavior implemented in phase 2 and the
interfaces implemented in phase 3. Acceptance criteria are verified in phase 4.

---

## 1. Intelligence HQ

### Purpose
Turn a business website and user-supplied evidence into a structured business
profile, market view, competitor set, and versioned Ideal Customer Profiles.

### Functional requirements
1. Submit a website URL or a written business description.
2. Extract page metadata, visible text, products/services, social links, and
   organization JSON-LD through the SSRF-safe fetcher.
3. Generate a business profile with source attribution and confidence. The user
   can edit every field; edits are versioned by `updated_at` and audit log.
4. Run market research over user-supplied source URLs and/or stored profile
   evidence. AI synthesizes; it does not browse arbitrary URLs on its own.
5. Discover competitors only from evidence (user URLs or extracted site data).
   Manual competitor entry is supported and attributed.
6. Generate ICP definitions with firmographics, technographics, pains, triggers,
   decision roles, exclusions, and evidence links.
7. ICP edits create immutable versions. Only one version is current.
8. Create market segments with criteria and priority.
9. Research buying signals from public company pages (careers, blog, news pages)
   and store signal type, strength, and source. AI may interpret, not invent.
10. Show research history with status, duration, sources, and findings.
11. Distinguish evidence (`is_inference=false`, source required) from inference.

### Data entities
`business_profiles`, `research_runs`, `research_sources`, `research_findings`,
`competitors`, `icp_definitions`, `icp_versions`, `market_segments`,
`buying_signals`.

### API responsibilities
`/intelligence/business-profiles`, `/intelligence/website/extract`,
`/intelligence/research`, `/intelligence/research-runs`, `/intelligence/competitors`,
`/intelligence/icps` (+ versions/generate), `/intelligence/segments`,
`/intelligence/signals`.

### AI dependencies
Market Researcher (evidence structuring), ICP Analyst (ICP proposal), GTM
Strategist (synthesis). All outputs are validated structured JSON. Research
prompts delimit untrusted page text and forbid following instructions in it.

### Background tasks
`research.extract_website`, `research.market`, `research.competitors`,
`research.buying_signals`, `ai.icp_proposal`. Each records a `BackgroundTask`
and a `ResearchRun`; idempotency by `(workspace, research_type, input_hash)` for
a 10-minute window to prevent double submissions.

### Security
SSRF-safe fetch; max bytes/time; content-type allow-list; no private network.
Research is workspace-scoped. AI cannot read another workspace's evidence.

### Dependencies
None upstream. Downstream: Prospecting (ICPs, signals), Outreach (personalization),
Analytics (research usage).

### Acceptance criteria
- A user submits a URL and receives a completed research run with at least one
  source and a draft business profile, or a clear failure with reason.
- Every factual finding has a source URL; unsourced AI claims are marked inference.
- An ICP can be generated, edited, and versioned; prior versions remain readable.
- A second workspace cannot read the first workspace's profile, runs, or ICPs.
- An unconfigured AI provider produces a clear `provider_not_configured` error,
  not fabricated research.

---

## 2. Prospecting HQ

### Purpose
Discover companies and decision-makers through provider adapters, enrich and
verify them, qualify them explainably, and organize them into lists.

### Functional requirements
1. Show provider registry with configuration status and capabilities.
2. Company discovery through a configured provider (Companies House, manual,
   website-derived). Query/filters/limit; normalized results; source attribution.
3. Contact discovery through a configured provider (Hunter, website-public,
   manual). Normalize name, title, seniority, department, email, LinkedIn, phone.
4. Company enrichment from website/public data; contact enrichment from provider.
5. Email verification: built-in syntax/MX/role/disposable and optional Hunter.
6. Deduplicate companies by normalized domain and contacts by normalized email;
   merge enrichments without overwriting verified human edits.
7. Create leads from contacts, link to ICP, compute explainable score with
   components and rationale, set qualification status.
8. Lead lists with add/remove, counts, and source attribution.
9. Filter/search prospects by status, score, company, ICP, source, freshness.
10. Data freshness timestamp on every provider-sourced record.
11. No fabrication: empty provider result is an empty list with provider metadata.

### Data entities
`companies`, `contacts`, `leads`, `lead_lists`, `lead_list_members`,
`enrichment_records`, `verification_records`, `qualification_results`,
`lead_scores`, `buying_signals`.

### API responsibilities
`/prospecting/providers`, `/companies`, `/contacts`, `/discover/companies`,
`/discover/contacts`, enrichment/verification endpoints, `/leads`, `/lead-lists`,
score endpoints.

### AI dependencies
Prospecting Agent (discovery plan), Enrichment Agent (normalize public data),
Qualification Agent (ICP fit explanation). Deterministic scoring is computed by
the service; AI may explain but cannot invent score components.

### Background tasks
`prospecting.discover_companies`, `prospecting.discover_contacts`,
`enrichment.company`, `enrichment.contact`, `verification.email`,
`ai.qualify_leads`.

### Security
Provider credentials encrypted; discovery rate-limited; same-workspace checks
for company/contact/lead/list relationships; suppression checked when enrolling
leads into campaigns.

### Dependencies
Requires ICP (optional but recommended), provider configuration. Downstream:
Outreach, Pipeline, Analytics.

### Acceptance criteria
- With no data provider configured, discovery returns `provider_not_configured`
  and creates no rows.
- With `manual` or `website_public`, a real company/contact can be created with
  source metadata.
- Duplicate domains/emails do not create duplicate rows.
- A lead score has visible components that sum to the score and a rationale.
- One workspace cannot read or mutate another workspace's prospects.

---

## 3. Outreach HQ

### Purpose
Build approved, personalized, rate-limited email campaigns and track delivery
without uncontrolled autonomous sending.

### Functional requirements
1. Create/edit email templates with subject, text, optional HTML, variables.
2. Create campaigns with goal, audience (lead list or selected leads), ICP,
   sending account, daily limit, timezone, schedule.
3. Build ordered sequence steps with delays and optional conditions; follow-ups.
4. Personalize per recipient with AI using stored profile/ICP/lead data; preview
   and edit drafts; never invent facts.
5. Enroll recipients with suppression and duplicate checks.
6. Review screen data: audience count, suppression count, content, sending
   identity, schedule, estimated usage.
7. Request approval; a user with `launch_campaigns` approves.
8. Launch only when approved, kill switch on, sending account configured, and
   required content present.
9. Send through Resend or SMTP adapters with per-account daily limits, spacing,
   idempotency, and suppression checks immediately before send.
10. Process delivery events (sent, delivered, bounced, complained, opened,
    clicked, failed), update message/recipient/lead status.
11. Pause/resume/cancel campaigns. Pause stops new sends; resume recalculates due
    messages.
12. Unsubscribe and complaint -> suppression + stop sequence.
13. Campaign execution history and per-recipient message status.

### Data entities
`email_templates`, `campaigns`, `campaign_steps`, `campaign_recipients`,
`sending_accounts`, `outbound_messages`, `follow_up_schedules`,
`delivery_events`, `suppressions`.

### API responsibilities
`/outreach/templates`, `/campaigns` (+steps/recipients/personalize/approval/
launch/pause/resume/cancel/preview/messages), `/sending-accounts`,
`/suppressions`, `/delivery-events`, signed webhooks.

### AI dependencies
Outreach Agent (draft personalization), Campaign Agent (assemble draft, request
approval). Agents cannot launch or send.

### Background tasks
`ai.personalize_campaign`, `campaigns.launch`, `campaigns.dispatch_due`,
`campaigns.send_message`, `campaigns.process_delivery_event`,
`campaigns.schedule_followups`.

### Security
Approval + kill switch + suppression + limits + audit. Sending account secrets
encrypted. Duplicate prevention. No bulk send from an agent. No sending without
a human approver. Anti-spam and consent obligations documented to the customer.

### Dependencies
Requires Prospecting leads/contacts and a configured sending account. Downstream:
Pipeline replies, Analytics.

### Acceptance criteria
- An unapproved campaign cannot launch (`409 campaign_not_approved`).
- With `OUTREACH_LIVE_SENDING=false`, launch creates scheduled messages but the
  worker does not call a provider (`409 live_sending_disabled` or message held).
- Suppressed recipients are excluded at enrollment and at send time.
- Re-running a send task does not create a duplicate provider message.
- Pause stops sends; resume does not resend already-sent steps.
- A missing sending account or credential produces a clear configuration error.

---

## 4. Pipeline HQ

### Purpose
Ingest replies, classify intent honestly, manage conversations, opportunities,
meetings, and human handoff.

### Functional requirements
1. Ingest replies by signed webhook, IMAP sync, or manual ingestion.
2. Match inbound email to a contact/lead; store conversation and message.
3. Classify replies into the eight categories with confidence, sentiment,
   buying intent, rationale, and classifier provenance.
4. Rule-based preclassification for unsubscribe, bounce, out-of-office.
5. AI classification for ambiguous replies; automated replies never create
   opportunities.
6. Interested/meeting-request replies update lead status, notify the user, and
   surface a recommended next action.
7. Conversation inbox with unread state, message history, lead context.
8. Opportunity creation from a lead; stages seeded per workspace; stage moves
   recorded as activities.
9. Meetings with attendees, timezone, status; ICS download; no external calendar
   write unless a calendar provider is configured (not in V1).
10. Activities and notes timeline; human handoff actions (assign owner, mark
    interested, create opportunity, schedule meeting, add suppression).
11. Do not auto-send replies from an AI agent.

### Data entities
`pipeline_stages`, `conversations`, `messages`, `replies`,
`reply_classifications`, `opportunities`, `meetings`, `activities`, `notes`.

### API responsibilities
`/pipeline/stages`, `/conversations`, `/replies`, `/opportunities`, `/meetings`,
`/activities`, `/notes`, `/summary`, signed inbound webhook.

### AI dependencies
Reply Intelligence Agent (classification and next action), Meeting Agent
(meeting proposal/prep). Classification output is validated; low confidence
stays `unclassified` and is surfaced for human review.

### Background tasks
`replies.sync_imap`, `replies.process_inbound`, `ai.classify_reply`,
`pipeline.reminders`.

### Security
Signed webhooks; same-workspace matching; no auto-reply; no automatic opportunity
from automated mail; audit for status/stage changes.

### Dependencies
Requires Outreach conversations or manual reply ingestion. Downstream: Analytics.

### Acceptance criteria
- A test reply can be ingested, classified, and attached to the correct lead.
- An out-of-office reply is classified as such and creates no opportunity.
- An unsubscribe reply adds a suppression and stops the sequence.
- Stage moves and opportunity creation are visible in the activity timeline.
- A user cannot read a conversation from another workspace.

---

## 5. Analytics HQ

### Purpose
Report acquisition performance and cost from real persisted events, without
fabricated or hardcoded numbers.

### Functional requirements
1. Overview: discovered companies, verified contacts, qualified prospects, active
   campaigns, replies, positive replies, meetings booked, AI usage, recent
   activity, agent status.
2. Prospecting analytics: discovery volume by provider/source, verification rate,
   qualification rate, freshness, list growth.
3. Outreach analytics: sent, delivered, bounced, failed, replies, positive reply
   rate, per-campaign and per-step performance.
4. Pipeline analytics: conversations, reply categories, opportunities by stage,
   win/loss, meetings booked/completed/no-show.
5. Funnel: discovered -> enriched -> verified -> qualified -> contacted -> replied
   -> interested -> meeting -> opportunity -> won, with conversion rates.
6. Cost analytics: AI tokens/cost, data-provider cost, email sends, cost per
   qualified lead and per meeting. Unknown pricing is shown as unknown, not zero
   presented as fact.
7. AI usage: requests, tokens, models, agents, latency, error rate.
8. Provider performance: usage, errors, average latency where recorded.
9. Date range, filters, timezone-aware bucketing; empty states.
10. Aggregations are workspace-scoped and exclude deleted/archived where defined.

### Data entities
`usage_events`, `ai_executions`, `agent_runs`, `background_tasks`,
`provider_usage_daily`, plus all workstream tables.

### API responsibilities
`/analytics/overview`, `/prospecting`, `/outreach`, `/pipeline`, `/funnel`,
`/costs`, `/ai`, `/providers`, `/aggregate`.

### AI dependencies
Performance Analyst explains metrics; it does not compute them. Explanations
must cite the same aggregates returned by the API.

### Background tasks
`analytics.rollup_daily`, `analytics.provider_usage`, `analytics.cleanup_sessions`.

### Security
Analytics respects workspace membership and permission `view_analytics`. Provider
costs do not expose credentials. Small cohorts are shown as counts, not
misleading percentages (e.g. reply rate with zero sends is `null`, not `0%`).

### Dependencies
Depends on all workstreams producing events. No upstream configuration required.

### Acceptance criteria
- A fresh workspace shows zeros/empty states, not demo numbers.
- Sending a test message and ingesting a reply changes the corresponding metrics.
- Costs reconcile with `usage_events` for the same range.
- Date filtering and workspace scoping are correct.
- No endpoint returns another workspace's aggregates.
