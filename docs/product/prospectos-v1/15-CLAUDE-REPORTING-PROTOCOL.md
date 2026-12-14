# Claude Code — Working and Reporting Protocol

## Before coding
1. Read every relevant file in `docs/product/prospectos-v1/`.
2. Inspect repository structure, existing implementation, docs, configuration and deployment.
3. Review the existing audit and identify implemented/partial/broken/mock/absent capabilities.
4. Identify secrets and user data; never print secret values.
5. Report the baseline and propose a checkpoint branch command set for the user.
6. Do not edit application code until the user confirms the checkpoint is safely pushed.

## Absolute Git restriction
**Do not execute any Git command.** Do not run git status, branch, checkout, add, commit, push, pull, reset, stash or any Git operation. The user handles Git. Provide exact commands and explain them; wait for confirmation. Do not claim a branch/commit exists.

## Checkpoint safety
Before suggesting `git add -A`, inspect `.gitignore`, environment files, likely secret/config files and large generated artifacts using ordinary filesystem inspection. Do not print secrets. Tell the user to inspect staged file names and diff before committing. If secrets are tracked or found, stop and explain the safe remediation; do not stage/push them.

## Implementation behaviour
- Work in small coherent milestones and report after each.
- Follow approved scope, UX and evidence rules.
- Reuse useful code; do not rewrite blindly.
- Ask before scope, tenancy/security, architecture/database, paid services/material cost, removal of existing functionality, irreversible data changes or weakening evidence requirements.
- No campaign management or automated outreach sending in V1.
- No fake data in production paths.
- Keep secrets out of code/output/logs.
- Prioritise working workflows; avoid large premature test suites. Still perform focused checks for migrations, security, tenancy, evidence integrity and critical failures.
- Do not claim provider is live without a real successful provider interaction.
- Manual reruns only; no scheduled ICP discovery in V1.
- Public signup with controlled beta activation and capped quotas.

## Required report after every milestone
1. Milestone/workflow.
2. Status: Complete / Partial / Blocked / Not implemented / Not demonstrated.
3. What user can now do.
4. Existing code reused.
5. Files created/modified.
6. Providers: candidate/researched/approved/configured/mock-tested/live-tested/production-enabled.
7. Demonstration steps and sample output.
8. Source traceability and verification behaviour.
9. UI friction/accessibility/responsiveness observations.
10. Build/type checks and focused checks actually run, with results.
11. Known limitations/failure paths.
12. Acceptance criteria: Pass/Fail/Not demonstrated with reasons.
13. Security/privacy/tenant implications.
14. User decisions/credentials needed.
15. Recommended next milestone.
16. Git commands user may run, if checkpoint is appropriate. Do not execute them.

## Status definitions
Complete = implemented and demonstrated against acceptance conditions.
Partial = some behaviour works; remainder listed.
Blocked = missing decision/credential/dependency/defect.
Not implemented = not built.
Not demonstrated = code may exist but working behaviour has not been proven.

## Final rule
Code presence is not working capability. A successful build is not product acceptance. Report honestly and concisely with evidence.
