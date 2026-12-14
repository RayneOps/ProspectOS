# African Initial Country Source Research — ProspectOS

**Research date:** 14 December 2026. This is an initial source map, not a legal opinion or a statement that the sources permit automated extraction.

| Country | Official/source candidate | What current public information indicates | ProspectOS decision |
|---|---|---|---|
| Nigeria | CAC Company Registration Portal: https://icrp.cac.gov.ng/ | Official portal lists Public Search. No public bulk API/commercial integration confirmed. | Primary beta market. Use search/provider discovery plus CAC verification where permitted; do not assume an API. |
| Rwanda | RDB/Office of Registrar General: https://urs.rdb.rw/; https://businessprocedures.rdb.rw/ | Official online business registration procedures and portal. Public bulk API not confirmed. | Include in initial beta; assess accessible public company information and permissions. |
| Kenya | BRS/eCitizen: https://brs.go.ke/; https://eprocedures.investkenya.go.ke/ | Official search/CR12 process exists; official search fees published (KES 650 for company search in current fee schedule). Not a free bulk API. | Include in initial beta; use as verification source, not assumed bulk provider. |
| South Africa | CIPC/BizPortal: https://www.cipc.co.za/; https://eservices.cipc.co.za/Search.aspx | CIPC says enterprise search moved to BizPortal and login is required. | Include in initial beta; no automated access until permission/API confirmed. |
| Egypt | ITDA Unified Commercial Registry: https://itda.gov.eg/en/registry-inquiry-en.html | Initial entity-name/status inquiry is described as free; detailed data report requires payment. | Include in initial beta; use free initial inquiry only where terms permit; do not automate paid reports. |
| Morocco | OMPIC DirectInfo: https://www.directinfo.ma/; https://www.ompic.ma/fr/services-rcc | Legal/financial company information through central commercial register; some information services are ordered/paid. | Next expansion priority. |

## Discovery providers
- Brave Search API: $5/1,000 Search requests; $5 monthly credits, but current activation requires a card. Not approved for activation yet.
- Hunter: Free plan states 50 credits/month, API access, 30 Discover AI searches/month, no card and no time limit. Useful limited contact/email pilot; not a full company discovery database.
- OpenCorporates: published API Essentials package £225/month for 500 calls/month; exclude from initial $0 budget.
- CSV and permitted public company websites: baseline fallback and user-supplied source.

## Important limitations
A registry is not necessarily an API. Publicly viewable data is not automatically licensed for bulk scraping or commercial reuse. Do not bypass login, payment, access controls or technical restrictions. Confirm terms, commercial rights, data protection implications and rate limits before integration.

## Primary sources
- CAC official portal: https://icrp.cac.gov.ng/
- CAC official site: https://www.cac.gov.ng/
- Rwanda Business Procedures / RDB: https://businessprocedures.rdb.rw/
- Kenya BRS fees: https://brs.go.ke/fee-schedule-companies-registry/
- Kenya eProcedures official search: https://eprocedures.investkenya.go.ke/
- CIPC eServices notice: https://eservices.cipc.co.za/Search.aspx
- Egypt ITDA inquiry: https://itda.gov.eg/en/registry-inquiry-en.html
- Morocco OMPIC DirectInfo: https://www.directinfo.ma/
