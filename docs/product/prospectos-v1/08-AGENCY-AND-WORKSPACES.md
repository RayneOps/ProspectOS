# H — Business, Agency and Client Workspaces

## Purpose
Support businesses prospecting for themselves and agencies/consultants managing multiple clients.

## Data model concept
- Account: organisation boundary; an individual business or agency.
- Workspace: one operating context. An agency account can contain multiple client workspaces.
- Workspace membership: explicit assignment of a user to a workspace with a role.
- A business account normally starts with one workspace.
- Agency account creates separate client workspaces.

## Roles for V1
Use four simple roles, mapping existing roles/permissions where possible:
1. **Owner** — account owner; full control, account ownership transfer and account deletion. Access to all account workspaces.
2. **Admin** — manage account members/invitations, workspace settings and integrations; access all workspaces in the account.
3. **Member** — operate only workspaces to which they are explicitly assigned: manage business profile/knowledge, ICPs, research, prospects, qualification, drafts and pipeline. Cannot manage account membership or security settings.
4. **Viewer** — read-only access to assigned workspace records and reports; cannot create/edit/delete, invite, change settings or export sensitive contact lists.

Workspace creator/Owner/Admin may assign Member or Viewer to individual client workspaces. A client-side reviewer can be a Viewer; approval rights are not a separate role in V1. If draft approval is required, grant a Member role. Do not create a fifth role without approval.

## Critical existing-system constraint
Audit found account members currently see every workspace because there is no per-workspace membership. Implement explicit workspace membership for Member/Viewer. Owner/Admin have account-wide administrative access. External client users must be assigned only to their client workspace. Enforce in backend, jobs, AI retrieval and exports.

## Workflow
Create account/workspace → create client workspace (agency) → invite team/client users → assign workspace and role → conduct client-specific research → request client review/approval → report per client.

## V1 capabilities
Separate client data; invitations; four roles; client-specific settings/records; approval requests; activity history; client reports.

## Exclusions
White-label, complex org hierarchy, agency billing, complex resource allocation.

## UX
Clear workspace/client switcher; active client always visible; prevent accidental wrong-client operations; short onboarding; simple member management.

## Success
Agency manages at least two clients with separate profiles, ICPs, prospects and reports. Client users cannot access another client's data. Account Owner/Admin access is explicit and visible.

## Claude report
Demonstrate business and agency flows, two-client isolation, role matrix, invitations, background-job ownership and report/export boundaries. Report any untested security boundary.
