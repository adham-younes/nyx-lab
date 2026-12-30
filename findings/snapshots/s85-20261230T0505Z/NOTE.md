# s85 raw evidence

| file | command | result |
|---|---|---|
| `role-census-creation-v2.raw` | `python3 findings/harness/access-manager-role-census.py --deploy 23617599 --head 0x19808c0` | deployment config + hasRole cross-check; VERDICT 1 MISMATCH = the post-deployment role-1000 grant to the fee EOA (dated in `membership-dating.raw`), expected in creation-only mode |
| `membership-dating.raw` | `access-manager-role-census.py --date <role>:<acct> ...` / `--date-last 100:0xa21603c2…` | first-member blocks, granting tx, granter, and the ATOMIST renounce block |
| `role-census-creation-only.raw` | first run, before the multi-word `hasRole` parse fix | kept for the record: it shows the 2**256+d artifact of rule 79/82 |

The 313-chunk full-history log sweep was started twice and abandoned inside the tick (throughput fell
below 1 chunk / 3 s across mevblocker / tenderly / flashbots / drpc); no partial sweep output is kept, so
no truncated graph can be mistaken for a complete one (rule 84).
