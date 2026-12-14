# C — Contact and Decision-Maker Discovery Workflow

## Purpose
Identify people who may influence or make a purchase decision at target companies.

## Inputs
Selected companies or CSV; target roles/functions/seniority; optional preferred channels.

## Workflow
1. Derive target role criteria from ICP/user input.
2. Search permitted company pages, public professional sources and approved providers.
3. Match people to the correct company using evidence.
4. Collect relevant permitted business contact information.
5. Verify email addresses through an appropriate provider where available.
6. Record field-level source, timestamp and verification state.
7. Deduplicate and surface conflicts.
8. Rank role relevance separately from company fit.
9. Present contact records and gaps.

## Required fields
Name; current title; function; seniority; company association; profile/source URL; business email/phone if available; field-level verification state; confidence; source and retrieval date.

## Verification states
Verified; publicly listed/not independently verified; provider-supplied/unverified; inferred; unknown; conflicting; outdated. Syntax/domain matching alone does not verify an email.

## Privacy
Use permitted sources and provider terms. Collect only relevant business data. Respect deletion, objection/suppression and applicable laws. No bypassing platform controls.

## UX
Find people from a company record; filter by role/function/seniority; explain relevance; show verification state; CSV mapping preview; conflict review; never guess missing fields.

## Success
Users identify relevant decision-makers where evidence exists and can tell which details are reliable. Missing data is explicitly shown.

## Claude report
Sources/providers, role matching, verification states, company association evidence, import/deduplication, privacy controls, sample records and gaps.
