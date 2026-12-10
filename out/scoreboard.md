# Bellhaven scoreboard

Before = CRM snapshot pulled 2026-12-09T23:38:31-05:00. After = live CRM now (GET only).

## CRM vs website

| metric | before | after |
|---|---|---|
| Website locations | 35 | 35 |
| CRM accounts (all) | 124 | 124 |
| Accounts under Bellhaven | 36 | 36 |
|   ... Active | 33 | 33 |
|   ... Needs Review | 2 | 2 |
|   ... Inactive | 1 | 1 |
| Locations with exactly one live account under Bellhaven | 32 | 32 |
| Locations with no live account at the address | 1 | 1 |
| Locations whose only live account is under another parent or none | 2 | 2 |
| Locations with 2+ live accounts (unresolved duplicates) | 0 | 0 |
| Locations whose live account name differs from the website | 0 | 0 |
| Bellhaven accounts not on the site, still Active with no CHOW/duplicate link | 0 | 0 |
| Accounts with duplicate_of_account set | 7 | 7 |
| Accounts with chow_current_account set | 1 | 1 |
| Accounts with a status outside Active / Inactive / Needs Review | 0 | 0 |

## Accounting identity (every account and every location in exactly one bucket)

Before = saved CRM snapshot. After = projected on a fake CRM with every proposal applied (offline). Bucket = what the pipeline proposes for that record; the bucket does not change between before and after, only new accounts are added.

| CRM accounts | before | after |
|---|---|---|
| matched-clean | 32 | 32 |
| proposed fix | 2 | 2 |
| untouched | 90 | 90 |
| **Total** | 124 | 124 |

Check: buckets sum to CRM accounts (all): before 124 OK, after 124 OK.

| Website locations | count |
|---|---|
| matched-clean | 32 |
| proposed fix | 2 |
| create proposed | 1 |
| **Total** | 35 |

Check: buckets sum to website locations: 35 OK.

Website locations by the state of the CRM at their address (each location in exactly one):

| Website locations | before | after |
|---|---|---|
| exactly one live account under Bellhaven | 32 | 32 |
| only live account under another parent or none | 2 | 2 |
| 2+ live accounts (unresolved duplicates) | 0 | 0 |
| no live account at the address | 1 | 1 |
| **Total** | 35 | 35 |

Check: state buckets sum to website locations: before 35 OK, after 35 OK.
