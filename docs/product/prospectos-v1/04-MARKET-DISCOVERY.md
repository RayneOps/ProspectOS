# B — Market and Company Discovery Workflow

## Purpose
Discover real companies matching an approved ICP or user-defined market.

## Modes
- On-demand search.
- Saved search.
- Saved ICP search for manual reruns in V1. Scheduling is deferred.

## Inputs
ICP or natural-language query; country/region/city; industry; company characteristics; optional result count; exclusions.

## Workflow
1. Convert intent to structured criteria; show/edit criteria if ambiguous.
2. Query permitted search APIs, directories, registries and approved data providers.
3. Retrieve relevant pages through controlled fetch/extraction where permitted.
4. Normalise names, domains, locations and attributes.
5. Deduplicate across sources.
6. Save provider IDs/URLs, timestamps and extracted fields.
7. Assess whether result is a real company and matches query.
8. Present results with evidence, unknowns and filters.
9. Let user save, compare, exclude, export or research selected companies.
10. Rerun saved searches and identify new records without duplicates.

## Required company record
Canonical name; domain; description; country/location; industry; size/employee estimate if sourced; products/services; source records; verification status; confidence; first/last seen.

## Search vs scraping
Search API discovers candidate URLs/pages. Fetcher retrieves permitted pages. Extractor structures facts. Verification assesses provenance, conflicts, freshness and confidence. AI interprets evidence. These are separate capabilities.

## Source/access rules
Respect terms, robots/access restrictions, rate limits, privacy and applicable law. Do not bypass logins, paywalls, access controls or anti-bot protections.

## UX
One clear search entry point; useful filters; show parsed criteria when needed; progressive results; easy save-to-list; source/freshness labels; honest not-found/coverage states; easy reruns.

## Success
User describes a target market and receives a relevant, deduplicated list of real companies with traceable sources. Candidate results are not labelled verified without validation.

## Claude report
Providers queried; country coverage; candidate/result counts; duplicates; source completeness; blocked/failed sources; example records; latency/cost if known; gaps.
