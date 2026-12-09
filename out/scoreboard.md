# Bellhaven scoreboard

Before = CRM snapshot pulled 2026-12-09T00:10:41-05:00. After = projected: all 28 open proposals approved.

## CRM vs website

| metric | before | after |
|---|---|---|
| Website locations | 35 | 35 |
| CRM accounts (all) | 121 | 127 |
| Accounts under Bellhaven | 29 | 39 |
|   ... Active | 29 | 36 |
|   ... Needs Review | 0 | 2 |
|   ... Inactive | 0 | 1 |
| Locations with exactly one live account under Bellhaven | 21 | 35 |
| Locations with no live account at the address | 4 | 0 |
| Locations whose only live account is under another parent or none | 5 | 0 |
| Locations with 2+ live accounts (unresolved duplicates) | 5 | 0 |
| Locations whose live account name differs from the website | 8 | 0 |
| Bellhaven accounts not on the site, still Active with no CHOW/duplicate link | 3 | 0 |
| Accounts with duplicate_of_account set | 0 | 7 |
| Accounts with chow_current_account set | 0 | 3 |
| Accounts with a status outside Active / Inactive / Needs Review | 0 | 0 |

## Accounting identity (every account and every location in exactly one bucket)

Before = saved CRM snapshot. After = projected on a fake CRM with every proposal applied (offline). Bucket = what the pipeline proposes for that record; the bucket does not change between before and after, only new accounts are added.

| CRM accounts | before | after |
|---|---|---|
| matched-clean | 17 | 17 |
| proposed fix | 13 | 13 |
| duplicate | 5 | 5 |
| not_on_site | 3 | 3 |
| held (needs_review) | 3 | 3 |
| created (projected) | 0 | 6 |
| untouched | 80 | 80 |
| **Total** | 121 | 127 |

Check: buckets sum to CRM accounts (all): before 121 OK, after 127 OK.

| Website locations | count |
|---|---|
| matched-clean | 13 |
| proposed fix | 13 |
| create proposed | 4 |
| duplicate to resolve | 4 |
| held (needs_review) | 1 |
| **Total** | 35 |

Check: buckets sum to website locations: 35 OK.

Website locations by the state of the CRM at their address (each location in exactly one):

| Website locations | before | after |
|---|---|---|
| exactly one live account under Bellhaven | 21 | 35 |
| only live account under another parent or none | 5 | 0 |
| 2+ live accounts (unresolved duplicates) | 5 | 0 |
| no live account at the address | 4 | 0 |
| **Total** | 35 | 35 |

Check: state buckets sum to website locations: before 35 OK, after 35 OK.
