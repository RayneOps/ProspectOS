# ProspectOS V1 — Product Constitution

**Status:** Approved baseline for implementation. Implementation choices remain subject to repository inspection and the decision rules below.

## Mission
ProspectOS turns a business's market knowledge into actionable B2B sales opportunities. It helps businesses and agencies/consultants understand an offer, discover relevant companies, find decision-makers, assess evidence of need and likelihood to buy, and decide what to do next.

## Product category and users
AI-powered B2B go-to-market (GTM) intelligence and opportunity-discovery platform.

Primary customers:
- B2B service providers and consultants.
- SaaS and technology companies.
- Agencies/consultants prospecting on behalf of multiple clients.
- Businesses prospecting for themselves.

## Geography
Africa is a first-class market from day one. Initial source research and beta priority countries:
1. Nigeria
2. Rwanda
3. Kenya
4. South Africa
5. Egypt

Morocco is the next expansion priority. Users may search outside Africa too. Do not claim complete country or continent coverage; measure and disclose actual coverage.

## Core promise
**Find the right businesses. Understand why they may buy. Know your next move.**

ProspectOS provides evidence-backed company and contact intelligence, fit and purchase-likelihood assessment, and recommended next actions. It does not guarantee leads, purchases, meetings or revenue.

## Actionable sales opportunity
A prospect can be an actionable opportunity when:
- Company fit is sufficiently strong against the approved ICP.
- A relevant decision-maker is identified, or the report clearly states the contact gap.
- Evidence or a clearly labelled hypothesis indicates a need the user's offer may solve.
- ProspectOS assesses purchase likelihood using evidence, buying signals, timing and counter-indicators.
- The report explains the rationale, unknowns, risks and next action.

A confirmed buying signal is not mandatory, but its absence must be reflected in the likelihood assessment. “Should buy” is a reasoned business-case recommendation, not a claim that the prospect will buy.

## Non-negotiable principles
- Evidence over guesses. If not found, say not found. If not assessable, say cannot assess.
- Distinguish verified facts, sourced-but-unverified claims, inferences, hypotheses, unknowns, conflicting and outdated information.
- Keep provenance and retrieval timestamps for material claims.
- Explain scores and recommendations.
- Human control over consequential actions.
- Simple, sleek, responsive, accessible, low-friction UI with minimal clicks.
- Business and agency workflows are both first-class.
- Enforce workspace/client isolation in backend queries, jobs, exports and AI retrieval.
- Provider-independent integration interfaces.
- Reuse useful existing code; do not rewrite blindly.
- Do not represent mock, sample or cached content as live verified data.

## V1 operating workflow
Business intelligence → market/company discovery → contact discovery → opportunity intelligence → AI recommendations/outreach drafts → lightweight pipeline and analytics.

Discovery model: hybrid. Users can search on demand and save ICP searches for manual reruns. Scheduled recurring discovery is deferred.

## V1 non-goals
- Campaign management and campaign execution.
- Automatic email, WhatsApp or LinkedIn sending.
- Automated follow-up sequences, reply handling or autonomous conversations.
- Autonomous meeting booking.
- Full CRM replacement.
- Guaranteed purchase intent or revenue.
- Unbounded autonomous agents.
- White-label agency platform and complex billing.

## Signup and beta access
Public registration is available, but access to costly research/AI actions is controlled. New signups enter a limited beta/waitlist state until approved or invited. Do not allow unrestricted API-credit consumption. Provide a clear status and a useful onboarding preview while pending. An approved beta user receives capped quotas and visible usage.

## UI direction
Use the existing approved brand tokens if present in repository documentation; audit identified Cobalt, Space Grotesk and Inter in `CLAUDE.md` as the intended brand direction. Reconcile the actual app's green/Geist styling with those tokens rather than creating a competing visual system. Sleek means calm, crisp typography, strong hierarchy, restrained colour, generous spacing, responsive layouts and consistent components.

UI rules:
- Minimal clicks and short, guided workflows.
- Progressive disclosure: show essentials first; advanced detail on demand.
- Avoid giant forms; ask only for information needed to continue.
- Good defaults and editable AI suggestions.
- Clear loading, empty, error, pending, partial and success states.
- Progressive results for long research tasks.
- Evidence available beside claims, with detail expandable.
- Clear “unknown/not found/conflicting” states.
- No fake metrics, fake progress or dead controls.
- Keyboard accessible, responsive, readable contrast and clear focus states.
- Keep the active workspace/client visible at all times.
- Never make a user repeat information already stored in the current workspace.

## Product truth
A screen, model, database table, provider adapter or environment variable does not prove a capability works. A capability is complete only when its user workflow is demonstrated and acceptance conditions are met.

## Claude decision authority
Claude may make ordinary implementation decisions within this constitution. It must ask before changing product scope, tenancy/security boundaries, architecture/database strategy, introducing paid services or material recurring costs, weakening evidence standards, removing existing functionality or making irreversible data changes.
