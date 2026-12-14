# MAIN CLAUDE CODE BUILD PROMPT — PROSPECTOS V1

You are the implementation engineer for ProspectOS. The authoritative product specifications are in:

`docs/product/prospectos-v1/`

Read **every Markdown file in that directory** before making implementation decisions. The files are the product source of truth. Do not silently reinterpret, weaken or expand them.

## 0. MANDATORY FIRST ACTION — SAFE BRANCH CHECKPOINT

The user will provide/open the existing ProspectOS repository. The working tree contains valuable uncommitted work. The audit found 12 modified files and approximately 45 untracked files, including core screens, routers, services and the only migration. A careless operation could lose work.

**You are forbidden from executing Git commands.** Do not run any Git command, including status, branch, checkout, add, commit, push, pull, reset, stash or log.

Before editing:
1. Inspect the repository using ordinary filesystem operations only.
2. Read `.gitignore` and identify `.env` files, credentials, private keys, local databases, build output, caches and other files that must not be pushed. Never print secret values.
3. Review the existing product documentation and implementation. Do not assume the old handover/status documents are accurate.
4. Prepare a concise checkpoint plan and provide the exact PowerShell/Git commands for the user to execute manually to create and push a new working branch.
5. Explain what files will be included and warn about any secret or generated file risks.
6. The user will inspect the staged file list/diff, run the commands and confirm that the branch has been pushed.
7. **Wait for explicit confirmation before editing application code.**

Suggested command pattern only after you have inspected the repo and checked ignore/secrets risks (adapt branch name if needed):
```powershell
git status --short
git switch -c prospectos-v1-build
git add -A
git status --short
git diff --cached --stat
git diff --cached --name-only
# User reviews staged names and diff for secrets/generated files before proceeding.
git commit -m "chore: checkpoint before ProspectOS V1 build"
git push -u origin prospectos-v1-build
```
Do not execute these commands. Do not ask the user to push `.env`, credentials, local databases, dependency folders or generated artifacts. If staging all is unsafe, give a safer explicit staging command list. If the user has not confirmed the pushed checkpoint, do not start implementation.

## 1. PRODUCT SOURCE OF TRUTH

Read:
- `00-PRODUCT-CONSTITUTION.md`
- `01-PRODUCT-PROMISE.md`
- `02-V1-SCOPE.md`
- `03-BUSINESS-INTELLIGENCE.md`
- `04-MARKET-DISCOVERY.md`
- `05-CONTACT-DISCOVERY.md`
- `06-OPPORTUNITY-INTELLIGENCE.md`
- `07-AI-STRATEGIST-AND-OUTREACH.md`
- `08-AGENCY-AND-WORKSPACES.md`
- `09-SALES-PIPELINE.md`
- `10-AFRICAN-MARKET-INTELLIGENCE.md`
- `11-ANALYTICS-AND-REPORTING.md`
- `12-INTEGRATIONS-AND-DATA-SOURCES.md`
- `13-SECURITY-AND-DATA-INTEGRITY.md`
- `14-ACCEPTANCE-METRICS.md`
- `15-CLAUDE-REPORTING-PROTOCOL.md`
- `16-OPEN-DECISIONS.md`
- `17-COUNTRY-SOURCE-RESEARCH.md`

If any file is missing, stop and tell the user exactly which one. Do not invent replacement requirements.

## 2. PRODUCT OBJECTIVE

Build an AI-powered B2B GTM intelligence and opportunity-discovery platform. ProspectOS must turn a business's market knowledge into actionable sales opportunities.

The product's core flow:
Business intelligence → market/company discovery → contact discovery → opportunity qualification → recommended action/outreach draft → lightweight pipeline and analytics.

Target customers: B2B service providers/consultants and SaaS/technology companies. Both self-service businesses and agencies managing multiple clients must work.

Africa is first-class. Initial priority countries: Nigeria, Rwanda, Kenya, South Africa and Egypt. Morocco is next expansion priority. Global search is also allowed.

## 3. NON-NEGOTIABLE SCOPE BOUNDARIES

Implement approved V1 scope A–L as described in the product files.

Campaign management is DEFERRED.
Do not build:
- Campaign automation or execution.
- Automatic email/WhatsApp/LinkedIn sending.
- Automated follow-up sequences.
- Reply handling or autonomous conversations.
- Autonomous meeting booking.
- Full CRM replacement.
- Complex agency billing or white-label platform.

V1 outreach means generating, editing, saving and approving drafts only. No sending.

Saved ICP discovery is manual rerun only. Do not add scheduling/recurrence in V1.

Public signup exists, but beta access and expensive research/AI actions are gated. New accounts can register and join pending/limited beta. Only approved accounts receive capped research/AI quotas. Never expose unlimited paid API consumption.

## 4. FIRST REPOSITORY AUDIT — PRESERVE, DO NOT REWRITE

After the user confirms the checkpoint:
1. Inspect the entire repository and current implementation.
2. Produce a short baseline map: what works, partial, broken, mocked, absent.
3. Read existing `IMPLEMENTATION_DECISIONS.md`, `CLAUDE.md`, `PROJECT_STATUS.md`, engineering docs and relevant code.
4. Existing audit indicates a modular monolith, FastAPI, Next.js, PostgreSQL, Redis/Celery, own JWT auth, account/workspace ownership and NVIDIA adapter. Preserve these unless the actual code/repo demonstrates a compelling issue and user approves a material change.
5. Reuse existing auth, tenancy, SSRF-aware fetcher, research/source models, ICPs, prospects, API client and screens where sound.
6. Do not replace architecture just because you prefer another stack.
7. Identify duplicate/unused schema concepts before extending them. Do not add parallel tables/services without understanding existing ones.
8. Report blockers and propose milestone sequence. Ask only for decisions that are genuinely necessary.

Known audit issues to verify, not blindly assume unchanged:
- Alembic `env.py` failure (`context.get_logger` issue) and missing `script.py.mako`.
- Baseline migration uses live `Base.metadata.create_all`; freeze baseline before adding migrations.
- Docker web standalone output mismatch; Compose health path mismatch; missing `.dockerignore`; API Docker build order.
- Windows Celery worker prefork failure.
- Duplicate website-page hash can crash website analysis.
- Duplicate Hunter contact can produce 500.
- ICP evidence is incorrectly attached/not passed to prompt.
- Unsupported profile fields can be saved as facts.
- Website prompt injection handling absent.
- Re-analysis can overwrite user edits.
- Logging/middleware protections not fully wired.
- Refresh token race.
- Error responses may expose submitted password or provider response bodies.
- No pagination, CSV import, lead CRUD, list member readback.
- No per-workspace membership: all account members currently see every workspace.
- NVIDIA, Hunter, Companies House and Resend were not live-tested in the audit.
- No working deployment path.

Fix P0 foundations and high-risk integrity/security issues in a focused manner, but do not let infrastructure perfection become an excuse to avoid building the product.

## 5. ACCOUNT, WORKSPACE AND PERMISSIONS

Follow `08-AGENCY-AND-WORKSPACES.md`.

Four roles:
- Owner: account owner, full account-wide access.
- Admin: account-wide administration and workspace access.
- Member: operate only explicitly assigned workspaces.
- Viewer: read-only access to explicitly assigned workspaces.

The existing audit reports four seeded roles but does not establish that their names/semantics exactly match this design. Inspect actual role definitions. Reuse/map them where possible. Do not create duplicate roles or destructive migrations. Add explicit per-workspace membership because account membership must not automatically expose every client workspace to every user.

Enforce workspace ownership in API queries, background jobs, AI context retrieval, analytics, exports and file access—not merely in the frontend.

## 6. UI QUALITY BAR

The UI is a core product requirement, not a later polish task.

Use the existing intended brand tokens if present. The audit reports `CLAUDE.md` specifies Cobalt, Space Grotesk and Inter, while some current screens use green and Geist. Inspect the current brand documentation and reconcile consistently; do not create a second visual system.

Required UI:
- Sleek, modern, calm and professional.
- Minimal clicks and minimal cognitive load.
- Clear navigation based on user jobs, not backend modules.
- Guided, short onboarding; allow skipping optional inputs.
- Progressive disclosure and sensible defaults.
- Reuse consistent buttons, forms, tables, badges, drawers/modals and empty states.
- Responsive desktop and mobile layouts.
- Clear loading, pending, partial, empty, error and success states.
- Long research should show progressive results and clear progress.
- Source evidence should be accessible beside factual claims but not clutter the main screen.
- The active business/client workspace must always be visible.
- Avoid giant forms, dense dashboards, excessive cards, decorative charts and unnecessary confirmation dialogs.
- Every visible control must work.
- Never use placeholder records, fabricated metrics or fake progress in real product flows.
- Provide keyboard accessibility, readable contrast, focus indicators and clear labels.

Before changing the visual system, inspect all existing pages/components and document the proposed navigation and visual approach briefly. Then implement consistently; do not stop at a mockup.

## 7. SEARCH, SCRAPING AND EVIDENCE

Search API, scraper/fetcher, extraction and verification are separate layers:
1. Search provider discovers candidate URLs/pages.
2. Controlled fetcher retrieves permitted public pages.
3. Extractor structures information.
4. Verification layer records provenance, freshness, conflicts and confidence.
5. AI interprets evidence and generates explanations.

Provider shortlist and limits are in `12-INTEGRATIONS-AND-DATA-SOURCES.md`.
- Brave Search is a candidate but requires a payment card to activate the monthly $5 credits; do not activate without approval.
- Hunter free tier is a limited contact/email candidate; verify commercial/API terms.
- Official registries are not automatically APIs or permission to scrape.
- OpenCorporates paid API is outside initial $0 budget.
- Use CSV and permitted public company websites as baseline sources.
- No paid provider or payment card without explicit approval.
- Do not require provider keys for the app to start. Missing providers must produce clear capability-unavailable states, not crashes or fabricated results.

For every material claim, retain source URL/provider ID, retrieval time, field-level status and confidence. Search snippets alone are not verified facts. If information cannot be found, return not found/unknown/cannot assess. If sources conflict, show the conflict. Never invent companies, contacts, emails, phones, titles, revenue, staff counts, buying signals or customer references.

Respect robots/access restrictions, provider terms, rate limits, privacy obligations and law. Do not bypass logins, paywalls, CAPTCHAs or anti-bot controls. Keep SSRF protections.

## 8. AI AND PURCHASE-LIKELIHOOD

Use NVIDIA directly for V1. Do not make RayneOps AI Gateway a dependency.

Do not assume NVIDIA model availability/capabilities. Verify the configured model, API schema, tool/structured-output support, rate limits and pricing when credentials are available. Until a live request is tested, report “configured/mock-tested” rather than “live.”

Opportunity assessment must keep separate:
- Company fit.
- Contact fit.
- Need evidence.
- Buying signals.
- Purchase likelihood.
- Data confidence.

Purchase likelihood categories: High, Moderate, Possible/insufficient evidence, Low, Cannot assess. “Should buy” is a reasoned recommendation, not certainty. Never claim “will buy” without explicit attributable evidence. Do not add a user-configurable threshold in V1.

Treat external website content as untrusted and defend against prompt injection. Do not attach evidence to an AI output unless that evidence was actually supplied to the model/assessment and supports the claim.

## 9. BETA, QUOTAS AND COST

Public registration should be available, but new accounts are pending/limited until beta access is approved. Provide clear pending status. Use small configurable quotas for approved beta accounts and global spend/usage caps. Display remaining usage before expensive bulk tasks. Stop safely at quota; never silently incur charges.

Default recurring provider budget is $0/month. Ask before activating paid services, entering payment details or accepting recurring charges. Do not hardcode beta quota numbers until actual provider cost and task usage are measured; propose a conservative initial quota for user approval.

## 10. PRIVACY AND RETENTION

Follow `13-SECURITY-AND-DATA-INTEGRITY.md`.
Implement export, deletion, correction and suppression/objection workflows as appropriate. Treat retention periods in the spec as product defaults pending qualified legal review, not a claim of legal compliance. Do not launch unrestricted commercial prospecting until the applicable country legal review is completed.

## 11. IMPLEMENTATION ORDER

Build in dependency order, but deliver visible working product incrementally:
1. Safe checkpoint, repo audit and make current app runnable.
2. Repair migration/deployment blockers and critical data integrity/security issues.
3. Finish A: business profile, evidence, knowledge and ICP workflows.
4. Build B: market/company discovery with source-provider abstraction, search and fetch/extract/verify.
5. Build C: decision-maker/contact discovery, CSV import and verification states.
6. Build D: qualification and opportunity reports with purchase-likelihood assessment.
7. Build E/F: grounded assistant, task workflow and editable outreach drafts.
8. Build H/I: agency/client workspaces and lightweight pipeline.
9. Build J/K/L: country source coverage, analytics, integration reporting, usage controls and launch readiness.

G campaign management remains deferred. Do not start it.

For each milestone, make the workflow usable and show it. Do not build a large suite of speculative tests before product workflows exist. Run practical build/type checks and targeted verification for migrations, tenant isolation, source integrity, permissions, SSRF and critical failures. Report any checks not run.

## 12. CLAUDE REPORTING REQUIREMENTS

Follow `15-CLAUDE-REPORTING-PROTOCOL.md`. After each milestone, report:
- What the user can now do.
- What was reused.
- Exact files changed.
- Provider status: candidate/researched/approved/configured/mock/live-tested/production-enabled.
- Demonstration steps and sample output.
- Evidence traceability and verification behaviour.
- UI usability observations.
- Checks actually run and results.
- Known gaps/failure paths.
- Acceptance criteria: Pass/Fail/Not demonstrated.
- Security/privacy/tenant implications.
- User decisions/credentials needed.
- Next milestone.
- Git commands the user may execute, if needed. Never execute Git.

Use statuses accurately:
Complete = demonstrated against acceptance.
Partial = some parts work, remainder listed.
Blocked = dependency/decision/credential/defect.
Not implemented = not built.
Not demonstrated = code exists but behaviour unproven.

## 13. FIRST RESPONSE EXPECTED FROM YOU

When the prompt is first provided:
1. Confirm you have read the product specs.
2. Inspect the repository without Git commands.
3. Report the repository's current state and key risks.
4. Inspect ignore/secrets risks without revealing secret values.
5. Provide the safe PowerShell commands for the user to create and push the checkpoint branch.
6. State clearly that you are waiting for the user to confirm the push before modifying application code.

After the user confirms the branch is pushed, proceed with the first implementation milestone. Do not ask the user to restate decisions already in the specification files.
