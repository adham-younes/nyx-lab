# S66 — Rebase vs flow: closing the stETH METHOD HAZARD, and the archive-log unblock

Tick 2026-12-28T00:20Z–00:50Z · stage `post_window_readonly` · head **26,725,225** (`0x197cb69`)
Read-only throughout: `eth_call`, `eth_getLogs`, `eth_blockNumber`. **No fork, no transaction, no gate
operation.** Grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z (renewal operator-held:
`findings/RENEWAL-REQUEST.md`).

Unit of work: **s40_rebase_vs_flow** — procedure rank (a), *a falsifiable measurement that closes an open
HYPOTHESIS*. The only open hypothesis in the ledger was S65/M-206's METHOD HAZARD: *the +1.530e-6 stETH
treasury float step between pins 26,719,752 and 26,725,120 is a rebase, not user flow* — flagged as
undecidable because a `Transfer` census needed deep logs (M-204b: "deep log history → NOTHING").
Both halves of that sentence turned out to be wrong: the census is reachable (§3) and the state is
reachable (§2), so the hypothesis is now **decided by measurement, not by argument**.

Harness: `findings/harness/rebase-vs-flow.py` (new). Raw:
`findings/snapshots/rebase-20261228T0025Z/{rebase-vs-flow.txt,archive-log-capability.txt}`.

```bash
RPC=https://gateway.tenderly.co/public/mainnet \
  python3 findings/harness/rebase-vs-flow.py 26719752 26725120
```

---

## 1. M-207 OBSERVED — the stETH float step is a REBASE. Hypothesis CLOSED.

stETH is a rebasing token: `balanceOf(a) = floor(sharesOf(a) × totalPooledEther / totalShares)`. So the
question "rebase or flow?" reduces to two checkable facts: **are the shares constant**, and **does the
balance equal `floor(shares × rate)`** at each pin.

| pin | block | totalShares | rate = pooled/shares | sharesOf(AmmTreasuryEth) | balanceOf(AmmTreasuryEth) |
|---|---|---|---|---|---|
| pin0 (S64) | 26,719,752 | 7,672,364,278,542,901,979,472,439 | 1.253058427472452203 | **20,450,118,870,131,425** | 25,625,193,793,031,604 |
| pin1 (S65) | 26,725,120 | 7,673,027,552,204,135,915,917,487 | 1.253133244944648497 | **20,450,118,870,131,425** | 25,626,723,819,231,581 |
| head | 26,725,225 | 7,673,027,717,737,656,274,962,738 | 1.253133244944648497 | **20,450,118,870,131,425** | 25,626,723,819,231,581 |

- **OBSERVED — shares are byte-identical at all three pins:** `20,450,118,870,131,425`. No stETH moved in or
  out of the in-scope treasury across the window; a transfer would have had to change this number.
- **OBSERVED — the balance model reproduces exactly at both pins:**
  `floor(20,450,118,870,131,425 × 1.253058427472452203) = 25,625,193,793,031,604` = measured pin0 balance (exact);
  `floor(20,450,118,870,131,425 × 1.253133244944648497) = 25,626,723,819,231,581` = measured pin1 balance (exact).
- **OBSERVED — the step is fully explained by the rate:**
  Δbalance = `+1,530,026,199,977` wei; `shares × Δrate` = `1,530,026,199,976.965` wei;
  residual = `0.035` wei = the floor. Rate drift `+7.4817472196294e-5` absolute = **+0.0059707888 %**
  over 5,368 blocks (~17.9 h) — one Lido daily rebase (≈2.2 %/yr ÷ 365 = 0.0060 %/day). Lido-wide
  `totalShares` grew by 663,273.66 shares in the same window, which is other holders' deposits/withdrawals
  and does not touch this treasury's share count.
- **OBSERVED — zero treasury transfers in the span:** `eth_getLogs` on stETH, `Transfer`
  (`0xddf252ad…23b3ef`), `[26,719,752, 26,725,120]`, 1,500-block batches, treasury as `from` → **0 logs**
  (4 batches, 0 failures); treasury as `to` → **0 logs** (4 batches, 0 failures).
- **OBSERVED — positive control on the same span and endpoint:** the identical 4 batches with the party
  filter removed return **1,556 stETH `Transfer` logs, 0 failures** (first-batch sample: `d2e34663…→0451c13c`,
  `0451c13c…→ba7e37a2`, `0x0…→aa3348d1`). The sensor works; the zero is a real zero, not a dead endpoint.

**INFERRED (M-207):** the `+1.530e-6` stETH float step recorded in S65 is a rebase. It is **not** user flow,
and it is **not** evidence of an LP deposit/redeem. Consequence: the "zero user flow to the wei" readings of
S61/S62/S64 that span a rebase remain valid for *protocol* flow — the step they contain is accounted for
outside the protocol. No value moved; nothing becomes a finding.

**Standing correction to the method:** stETH balance deltas are only meaningful when divided by the rate
change; the harness now does this automatically and prints the residual, so future ticks cannot silently
read a rebase as a flow.

## 2. M-208 OBSERVED — archive state AND deep log history are available again (supersedes M-204b)

M-204b (2026-12-28T00:40Z) recorded "deep log history → NOTHING" across 7 endpoints and archive `eth_call` →
403. Re-measured this tick, one endpoint was missed:

| capability | endpoint | result |
|---|---|---|
| `eth_call` at **26,719,752** (5,4xx blocks back) | `https://gateway.tenderly.co/public/mainnet` | **200**, correct `getTotalShares()` |
| `eth_call` at the same block | `ethereum-rpc.publicnode.com` | 403 (archive-gated, as M-204b said) |
| `eth_getLogs` at **block 20,000,000** (2023) | Tenderly public gateway | **200**, 492 `Transfer` logs |
| `eth_getLogs` range limit | Tenderly public gateway | **1,500 blocks/call** without an access key; larger ranges rejected with `-32602` and the allowed range in `data` |
| burst of 40 light calls | Tenderly public gateway | 40/40 OK in 1.7 s (≈23 calls/s) |
| sustained 1,500-block `eth_getLogs` | Tenderly public gateway | intermittent **HTTP 429** (8 of 21 batches in the throughput run) ⇒ retry + backoff required |
| `eth_getLogs` | merkle.io 429 · ankr "must authenticate" · 1rpc/drpc/publicnode/blastapi/flashbots/llamarpc/blockpi/blockrazor/mewapi 403 · blxrbdn "historical state not available" · gateway.fm 402 | as M-204b |

**INFERRED (M-208):** M-204b is **narrowed, not deleted** — the *default* public endpoints are still
log-blind, but `gateway.tenderly.co/public/mainnet` serves both archive state and deep logs in 1,500-block
batches. Therefore **M-008 flow attribution, the S44 25-token resid lattice, and the S59 stETH
open↔close per-tx pairing are no longer infrastructure-blocked.** The only remaining constraint is rate
(backoff + checkpointing).

## 3. M-209 OBSERVED — sizing of the full-life census that M-204 could not complete

- **OBSERVED:** a 12-address `eth_getLogs` census (address array = all 12 in-scope contracts) over
  `[26,705,120, 26,735,120]` returned **0 logs** in 13 successful batches (the 0 is expected: the protocol
  has been idle for many ticks — every standing-watch delta has been zero), with 8/21 batches failing
  (429s plus "block range extends beyond current head" for the projection past head).
- **INFERRED (projection, not a measurement):** full life `[15,340,000, 26,725,225]` = **7,591 batches**;
  at the measured 11–17 effective calls/s that is **7.5–11.5 min** nominal, budget **20–30 min** with
  backoff. So the S59 census can be re-run **with `topics[1..]` and `data` persisted** — the exact defect
  M-204 identified — inside one tick.

## 4. Scope verdict

No new vulnerability, no change to S28. **M-207 closes a method hazard, not a bug** — and closing it
*strengthens* the negative results: it removes the one ambiguity that could have hidden a real flow inside
a rebase. S28 VERDICT UNCHANGED: no payable candidate.

## 5. Next (s41)

Highest-value queued item, now unblocked: **full-life event census with full topics**, replacing the
topic0-only S59 artifact —

```bash
python3 findings/harness/scope-census-full.py 15340000 26725225 findings/snapshots/census-full-<ts>.jsonl
```

Requirements for that harness: 1,500-block batches, retry/backoff on 429, checkpoint file so a tick can
resume, persist `topics[0..3]` **and** `data` **and** `removed`, and keep the positive control (a known
non-empty window) in the run so a silent-empty result cannot be mistaken for "no activity". First question
it must answer: S59's 1,853 `Approval` records — who approved whom, and is any of it still live (M-204).
