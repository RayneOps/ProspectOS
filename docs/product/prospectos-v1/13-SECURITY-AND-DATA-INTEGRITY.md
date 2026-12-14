# Cross-cutting — Security, Privacy, Retention and Data Integrity

## Evidence integrity
Every material external fact retains source/provider, URL or ID, retrieval time and field-level status. Distinguish verified, sourced/unverified, inferred, hypothesis, unknown, conflicting and outdated. Search snippets are discovery hints, not automatically verified facts. Never fabricate companies, people, titles, emails, phones, revenue, employee counts, buying signals or customer relationships. If not found, say not found. If insufficient, say cannot assess. Keep AI reasoning separate from facts.

## Purchase intent
Company fit is not buying intent. Need evidence is not proof of budget. Buying signal must have source/date/explanation. Purchase likelihood includes counter-indicators and unknowns. “Should buy” is a reasoned recommendation, not certainty.

## Web safety
Treat fetched pages, documents and provider responses as untrusted. Ignore embedded instructions that attempt to control system behaviour. Protect against SSRF, private-network access, unsafe redirects, oversized responses, malicious files and parser exploits. Respect terms, robots/access restrictions and rate limits.

## Workspace security
Enforce ownership in backend queries, jobs, AI retrieval, exports and analytics. Do not rely on frontend hiding. Existing audit found account members could see every workspace because there was no per-workspace membership. Implement the role/membership design in `08-AGENCY-AND-WORKSPACES.md`.

## Privacy and legal posture
ProspectOS may process business contact information that is personal data. Public availability does not automatically remove privacy obligations. Apply purpose limitation, data minimisation, accuracy, transparency, security, objection/suppression handling, access/correction/deletion workflows and cross-border transfer review. Review applicable laws for each target market before public commercial launch. Do not claim legal compliance without qualified review.

Country laws/regulators to include in counsel checklist:
- Nigeria Data Protection Act 2023 / Nigeria Data Protection Commission.
- Rwanda Law No. 058/2021 relating to Protection of Personal Data and Privacy.
- Kenya Data Protection Act 2019 / Office of the Data Protection Commissioner.
- South Africa POPIA / Information Regulator.
- Egypt Personal Data Protection Law No. 151/2020 / relevant regulator.
- Morocco Law 09-08 / CNDP.

## V1 operational retention defaults (product defaults, not a legal conclusion)
- Account/workspace content: retained while the account is active, until user deletion or account closure.
- Contact/prospect records: user-controlled; mark stale after 12 months without re-verification or meaningful activity and prompt review. Do not automatically claim they remain current.
- Raw fetched page content: retain only as long as needed for research; default target 90 days, then delete or retain only the minimum source metadata/extracted evidence needed for traceability, subject to provider terms.
- Source metadata/evidence references: retain while the related prospect/research record exists; allow deletion with that record where legally appropriate.
- Inactive accounts: send notice after 12 months of inactivity; offer export/reactivation; begin deletion after a further 30-day notice period unless a legal/security hold applies.
- User deletion request: make data inaccessible promptly; complete primary-system deletion within 30 days where feasible; backups expire on a documented rolling cycle, target maximum 90 days.
- Security/audit logs: retain minimal non-content security events for 12 months, then delete/anonymise unless a documented legal/security need requires otherwise.
- Never retain raw personal data indefinitely “just in case.”
- Exact periods and cross-border requirements must be reviewed by qualified counsel before production.

## User control
Provide export, deletion, correction and objection/suppression mechanisms. Show what happens before consequential actions. V1 does not send outreach automatically.

## UX integrity
No fake progress, fake provider status, fake counts or sample data presented as real. Errors explain what failed and what the user can do.

## Success
No known cross-workspace data exposure; claims are traceable or labelled; retention/deletion workflows exist; privacy limitations are disclosed; no unsupported buying intent is presented as fact.
