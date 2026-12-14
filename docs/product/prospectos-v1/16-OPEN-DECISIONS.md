# ProspectOS V1 — Decision Register

## Approved and locked
- Customers: B2B service providers/consultants and SaaS/technology companies.
- Geography: Africa from day one; global search also supported.
- Initial five countries: Nigeria, Rwanda, Kenya, South Africa, Egypt. Morocco is next expansion priority.
- Customer model: businesses prospecting for themselves and agencies/consultants managing clients.
- A–D and E–L approved as in `02-V1-SCOPE.md`, with campaign management deferred.
- Discovery: hybrid; on-demand plus saved ICP searches for manual reruns. No scheduling in V1.
- Africa intelligence is built into the product.
- Multi-provider data strategy.
- If information cannot be found/verified, state not found/unknown/cannot assess.
- Actionable opportunity definition in `01-PRODUCT-PROMISE.md`.
- Purchase likelihood categories and evidence boundaries in `06-OPPORTUNITY-INTELLIGENCE.md`.
- One system-defined qualification policy; no user-configurable threshold in V1.
- Public signup with controlled beta activation/waitlist and capped quotas; expensive research disabled until approval.
- Sleek, minimal-click UI; use existing brand tokens after repo review.
- Default recurring provider budget: $0/month; no card/paid activation without approval.
- NVIDIA direct for V1; no AI Gateway dependency.
- No automated sending/campaign execution.
- Claude cannot execute Git commands; user executes all Git commands.
- Build product workflows first; no large premature test suite, but targeted critical checks required.

## Account/workspace model
- Account is organisation boundary.
- Workspace is a business/client operating context.
- Four roles: Owner, Admin, Member, Viewer.
- Owner/Admin account-wide; Member/Viewer only explicitly assigned workspaces.
- Existing audit found all account members could see all workspaces due missing per-workspace membership. Fix this with explicit workspace membership.
- Reuse existing role/permission schema where possible; inspect exact seeded role names and map safely. Do not duplicate roles or make destructive migrations without approval.

## Retention defaults
See `13-SECURITY-AND-DATA-INTEGRITY.md`. These are product defaults pending qualified legal review, not a statement of statutory compliance.

## Provider shortlist
See `12-INTEGRATIONS-AND-DATA-SOURCES.md`. No paid provider/card activation without explicit approval.

## Still open only if implementation requires a choice
- Exact beta quota numbers after estimating per-task provider cost.
- Exact provider-specific commercial terms after review.
- Legal review and registration obligations for each market.
- Brand token details if current repo docs conflict.
- Any material architecture change not settled by existing implementation decisions.

## Decision update format
Question; options; recommendation/rationale; user decision; date; affected files/workflows. Update this register only after user approval.
