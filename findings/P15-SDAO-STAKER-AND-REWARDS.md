# P15 — StackingDAO: the staker wrapper and the PoX-5 reward splitter

## `stx-staker-stacking-dao-v2` (76 lines) — the contract that actually holds the staked STX
All four entry points (`stake-stx`, `stake-update-stx`, `unstake-stx`, `return-stx`) begin with
`(try! (contract-call? .dao check-is-protocol contract-caller))` — **not attacker-reachable**.
Flow checked for consistency: `stake-stx` calls `reserve.request-stx-for-staking(a, b)` (which *pushes* the STX
here and adds `a+b` to `stx-staking`), then `pox-5.stake(total)` with `total = a+b`, then records
`staked-amount = total`. `return-stx` zeroes `staked-amount`, then calls
`reserve.return-stx-from-staking-split(a, b)` — the reserve pulls the same `a+b` back and decrements
`stx-staking`. **The two ledgers move by the same amount in the same direction; no asymmetry.**

## `rewards-pox5-v1` (208 lines) — the sBTC reward splitter
`process-rewards` is callable by anyone, which is fine because *it only moves funds along fixed routes*:
```
release = get-ready-to-release()                       (streaming schedule, capped by release-end-block)
ststxbtc-share = release · ststxbtc-bps / 10000
ststx-share    = release · ststx-bps    / 10000
stbtc-share    = release - (ststxbtc + ststx)          remainder, not a bps product
rewards-v1 = ststxbtc-share · supply_v1 / total_supply
rewards-v2 = ststxbtc-share - rewards-v1               remainder of the split
```
| property | verdict |
|---|---|
| no dust lost in any split | **sound** — every division produces a remainder that is explicitly assigned (`stbtc-share`, `rewards-v2`) |
| recipient of each share | ststxbtc → `ststxbtc-tracking`(-v2) `add-rewards`; ststx → `stx-reward-recipient` (admin-set, falls back to `stbtc-reserve`); stbtc → `stbtc-reserve` |
| caller privilege | none needed for the distribution; only the **keeper** block (commission) checks `(some contract-caller) == keeper` |
| repeat calls | `last-release-block` advances to the effective end, so the same window cannot be released twice |
| admin-only surfaces | `set-keeper`, `set-split-bps`, `set-stx-reward-recipient` — centralisation, excluded by the programme |

**Attack surface assessment**: the only value-moving path a non-privileged user can trigger is
`process-rewards`, and it sends every unit to a predetermined destination computed from on-chain supply. There
is no branch where a caller-supplied recipient or amount enters the distribution.

## Ledger
StackingDAO surfaces read: reserve, ratio, swap, stSTXbtc core, stSTX core, staking ledger (both directions),
staker wrapper, reward splitter. Hypotheses closed: 15. Payable findings: 0. Info-level inconsistencies: 1
(the stSTX withdrawal fee is retained by the pool instead of reaching the treasury — P14).
Remaining unread: `ststxbtc-tracking-v2` / `-data-v2`, `native-pool-*`, `signer-*`, `rewards-stx-v2`,
`strategy-v6`, `dao`, token/NFT/trait contracts — all reward-accounting or gated plumbing.
