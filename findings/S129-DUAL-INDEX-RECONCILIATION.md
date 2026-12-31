# S129 — C-102 DUAL-INDEX DIVERGENCE: the bucket cursor list and the per-account index are one ledger, measured both ways (M-458..M-460)

tick s102 · 2026-12-31T04:2xZ (sandbox clock) · post-window **READ-ONLY** · pins
20,000,000 / 22,000,000 / 23,500,000 · head 26,747,870 · no transaction, no fork, no gate call

raw (all under `findings/snapshots/s102-20261231T0420Z/`)
- `dual-index.txt` — the whole run (phase A cells, phase B one-hop chain, phase C account
  cross-check, phase D positive control)
- `watch.txt`, `prereg-check.txt`, `freeze-check.txt`, `param-watch.txt`, `fee-update-watch.txt`,
  `fee-edge-threshold.txt`, `fee-edge-four-pool.txt`, `second-clock.txt` — §4

harness new: `findings/harness/dual-index-reconcile.py`

## 0. Why this measurement existed

S128 closed H-100 (the cursor is a per-`(tenor,direction)` cursor over the open-swap list) and left
three things unasserted: the cursor was tested as the **highest-id open swap of its bucket** in 18
cells, but the list's *links* were only observed on a single node, and the account path
(`getSwapsPayFixed` / `getSwapsReceiveFixed`) was used as a **control on one account**, never as a
second index over the same ledger.

The class named here is **C-102 (dual-index divergence)**: the same open-swap set is exposed through
two orthogonal indexes —

```
bucket index   getLastOpenedSwap(uint8 tenor, uint256 direction)
                 -> {swapId, nextSwapId, previousSwapId, openSwapTimestamp}   # per (tenor, direction)
account index  getSwapsPayFixed(address,uint256,uint256)                     # per (buyer, direction=0)
               getSwapsReceiveFixed(address,uint256,uint256)                 # per (buyer, direction=1)
                 -> (uint256 totalCount, Swap[] rows)
record         getSwap(uint8 direction, uint256 swapId) -> Swap{id,buyer,...,tenor,idsIndex,...,state}
```

If the two indexes ever disagree, the consequence is not cosmetic: `idsIndex` is the position a
closed swap is removed from (swap-and-pop), so a disagreement means a close path frees or overwrites
the wrong slot. Six invariants make the claim falsifiable, and one of them (6) is a **complete set
test** at each pin, not a spot check:

1. the cursor's record carries the same `(tenor, direction)` as the bucket key it sits in;
2. the cursor is the list **head** ⇒ `nextSwapId == 0`;
3. `accountRows[idsIndex].id == swapId`;
4. `rows[k].idsIndex == k` for every row of every fetched account array;
5. one hop down the bucket list: the node named by `previousSwapId` is an **open** swap of the
   **same bucket**, and lives at its own `idsIndex` in its owner's account array;
6. every open swap returned by any account index sits in a bucket whose cursor is non-zero.

## 1. OBSERVED (M-458) — 17 populated bucket cells, 7 list hops, 0 violations of 1–5

```bash
RPC=https://eth.drpc.org python3 findings/harness/dual-index-reconcile.py
```

Populated cells (cursor ≠ 0), by pin: 20.0M = 9 (stETH 3, USDC 5, USDT 1), 22.0M = 5, 23.5M = 3.
weETH = **0 at every pin**, consistent with `getLastSwapId() == 0` (S128: no weETH swap was ever
issued) — and the positive control separates that from a broken call.

| pin | pool (tenor,dir) | cursor | next | prev | record (tenor,dir) | idsIndex | state |
|---|---|---|---|---|---|---|---|
| 20.0M | stETH (0,0) | 72 | 0 | 0 | (0,0) | 0 | 1 |
| 20.0M | stETH (0,1) | 76 | 0 | 74 | (0,1) | 0 | 1 |
| 20.0M | stETH (1,0) | 75 | 0 | 71 | (1,0) | 1 | 1 |
| 20.0M | USDC (0,0) | 1325 | 0 | 1323 | (0) | 1 | 1 |
| 20.0M | USDC (0,1) | 1324 | 0 | 1322 | (0) | 1 | 1 |
| 20.0M | USDC (1,0) | 1319 | 0 | 0 | (1) | 0 | 1 |
| 20.0M | USDC (2,0) | 1326 | 0 | 0 | (2) | 2 | 1 |
| 20.0M | USDC (2,1) | 1321 | 0 | 0 | (2) | 0 | 1 |
| 20.0M | USDT (0,1) | 405 | 0 | 0 | (0) | 0 | 1 |
| 22.0M | stETH (0,0) | 130 | 0 | 0 | (0,0) | 0 | 1 |
| 22.0M | stETH (0,1) | 131 | 0 | 129 | (0,1) | 1 | 1 |
| 22.0M | stETH (2,1) | 127 | 0 | 0 | (2,1) | 0 | 1 |
| 22.0M | USDC (0,1) | 1354 | 0 | 1353 | (0) | 4 | 1 |
| 22.0M | USDT (0,1) | 435 | 0 | 434 | (0) | 4 | 1 |
| 23.5M | stETH (0,0) | 161 | 0 | 0 | (0,0) | 0 | 1 |
| 23.5M | USDC (0,0) | 1370 | 0 | 0 | (0) | 0 | 1 |
| 23.5M | USDT (0,1) | 455 | 0 | 0 | (0) | 0 | 1 |

- OBSERVED: `nextSwapId == 0` on **17/17** — S128's "the cursor is the head of its list" was one
  cell; it is now 17, and it holds at pins where a bucket holds 5 nodes.
- OBSERVED: the record's own `(tenor, direction)` equals the bucket key on **17/17** (the USDC/USDT
  layout carries no `direction` word, so only `tenor` is checked there — rule 123).
- OBSERVED: `accountRows[idsIndex].id == swapId` on **17/17**; `rows[k].idsIndex == k` on every row of
  every fetched array (9 distinct arrays) ⇒ the account array is position-consistent with `idsIndex`.
- OBSERVED (the 7 hops): every `previousSwapId` resolved to an **open (state 1) swap of the same
  bucket**, each present at its own `idsIndex` in its owner's array —

| pin | bucket | head → prev | prev buyer | prev idsIndex | prev account total |
|---|---|---|---|---|---|
| 20.0M | stETH (0,1) | 76 → 74 | 0xfd9f45f1… | 0 | 2 |
| 20.0M | stETH (1,0) | 75 → 71 | 0xfd9f45f1… | 1 | 2 |
| 20.0M | USDC (0,0) | 1325 → 1323 | 0xfd9f45f1… | 0 | 1 |
| 20.0M | USDC (0,1) | 1324 → 1322 | 0xfd9f45f1… | 0 | 1 |
| 22.0M | stETH (0,1) | 131 → 129 | 0x5150effc… | 0 | 1 |
| 22.0M | USDC (0,1) | 1354 → 1353 | 0x742b2785… | 3 | 5 |
| 22.0M | USDT (0,1) | 435 → 434 | 0x742b2785… | 4 | 5 |

- OBSERVED: the bucket list is **cross-account** (head 1325 belongs to `0x8f3c386d…`, its previous
  node 1323 to `0xfd9f45f1…`), while the account index is **cross-bucket** (the same buyer holds open
  swaps in `(0,0)`, `(1,0)`, `(2,0)`). The two indexes are orthogonal partitions of one set, which is
  why invariant 6 — not a cell-by-cell count — is the correct equality test.

## 2. OBSERVED (M-459) — the complete set test: 0 orphan buckets, and the account array is pruned on close

```bash
# same command, phase C output
```

- OBSERVED: for every distinct buyer at every pin, **every** row the account index returns has
  `state == 1` and its `(tenor, direction)` sits in a bucket whose cursor is non-zero — **0 orphans**
  (e.g. 20.0M USDC `0x8f3c386d…`: dir0 rows `[1319,1325,1326]` in buckets `(1,0)`,`(0,0)`,`(2,0)`;
  dir1 rows `[1321,1324]` in `(2,1)`,`(0,1)` — all five buckets populated at that pin).
- OBSERVED: the account array holds **only open swaps**, and it **shrinks when a swap closes**:
  buyer `0xfd9f45f1…` has `total=2` in direction 1 at 22.0M (ids 127, 131) and `total=0` at 23.5M,
  while no direction-1 bucket is populated at 23.5M. So `totalCount` is a live-set size, and the
  swap-and-pop that removes a closed swap leaves `idsIndex` positions contiguous (invariant 4 holds
  at every pin, including after that prune).
- OBSERVED (positive control): `getSwapsPayFixed(0x…DeaDBeef,0,5)` returns `total=0 rows=0` on all
  four pools ⇒ a `0` from this family is a real "no swaps", never an undecodable fallback
  (rule 102/121 control).
- OBSERVED (control, from the same run): the deepest bucket observed is USDC/USDT `(0,1)` at 22.0M
  with 5 open nodes for one buyer (`1350…1354`, idsIndex 0..4), head `1354`, head's prev `1353` —
  the chain is contiguous in id **and** in `idsIndex` at its top.

## 3. Verdict on C-102

**DUAL_INDEX_CONSISTENT** — 0 violations over 17 populated bucket cells, 7 chain hops, 9 account
arrays, 11 failure categories (`bucket_key`, `head_next`, `acct_position`, `acct_rowpos`,
`acct_total`, `state_split`, `prev_decode`, `prev_bucket`, `prev_state`, `prev_acct`,
`orphan_bucket`). This is the negative that S128 could not state: a **stale cursor** (a close path
that fails to unlink, leaving a closed swap in the bucket list or a dangling `idsIndex`) is absent at
every era pin tested, in both directions of the correspondence.

- INFERRED (not asserted): the `SwapState` ordinal is still only observed as `0`/`1`; this run sees
  `state == 1` on every open row and every hop target, and `state == 0` nowhere (the account arrays
  never contain a closed swap). The finding does not depend on the ordinal: it depends on the
  correlation between "appears in the open set of one index" and "appears in the open set of the
  other".
- NOT PAYABLE: both indexes are views. The swap surface has been closed to third parties since
  ~23.88M (S8/S47/S128) and **all six buckets read 0 at head on all four pools** (S128), so there is
  no open position for any close-path defect to act on. No new value claim.
- The class is now **CLOSED**; do not re-measure it (this file is the closure).

## 4. Alarm set + armed falsifiers + second clock (all executed, all green — rule 102)

| term | command | s102 reading |
|---|---|---|
| standing watch | `env -u RPC bash findings/harness/standing-watch.sh s102` | `WATCH 0x19823cf` all six **0** (impl_drift, wiring_drift, soap_nonzero, dRate_bad, pause_disagree, emerg_not_owner); `WIRING GREEN`; stETH 1.035286x, weETH 1.000000x, USDC surplus 708.639481, USDT 898.585890 (byte-identical to s101) |
| param watch | `param-watch.py` | `PARAM 0x19823d0 keys=75 drift=0 new=0` |
| fee watch | `fee-update-watch.py` | `11,011,733,042,269,290` — **14th identical read** |
| fee edge | `fee-edge-threshold.py` | `f* = 929,154,965,481,135,081` (92.915497 %) vs live 1.101173 % ⇒ **91.814323 pp below** |
| per-lane | `fee-edge-four-pool.py 26747854` | stETH liquidity-bound `X_obs = 2,250,755,676,068,630,790` residual **0** (next fails `BALANCE_EXCEEDED`); USDC mw-payable `90,586,492,130`; USDT mw-payable `17,203,987,767`; weETH 0/0/0 — modes identical to s99..s101 |
| falsifier 1 | `steth-rebase-prereg.py check` | **FLAT_CONSISTENT** (15th flat read): shares `1,775,983,051,750,197,739`, idle `2,225,970,955,420,390,693`, rate `1.253373985312944416`, fee identical to the frozen pre_pin 26,746,657; identity residual 0; `TokenRebased` in (26,746,657, 26,747,855] = **0**; prereg **not** re-recorded (rule 98) |
| falsifier 2 | `freeze-margin-rebase-step.py check` | **FLAT_CONSISTENT**: buckets bit-identical `1,071,770,259,375,914,196`, identity residual 0, no rebase in (26,747,262, 26,747,856] |
| second clock | `lido-oracle-clock.py` (`timeout 420`) | 30 events / 29 intervals, `d_report_ts` = **{86400}**, `report_ts` 12:00:11Z on 30/30, latency band [1296, 1380], oracle window **[26,750,253, 26,750,261]** inside the frozen DUE_WINDOW [26,750,228, 26,750,277], **2,371..2,420 blocks** from head 26,747,857 |

The event is still ahead of the clock: head 26,747,870 @ 2026-12-31T04:2xZ, window opens
2026-12-31T12:21:47Z. Absence before that moment is `FLAT_CONSISTENT`, never "late" (rule 108).

## 5. Method notes

- The bucket list cannot be walked with the available getters: `getSwap` returns `idsIndex` but not
  `nextSwapId`/`previousSwapId`, and `getLastOpenedSwap` always answers for the head. So the list is
  observable **one hop** per cell, and the complete-set half of the claim must come from the
  *account* index (invariant 6). Recorded so a later tick does not attempt a pointer walk.
- `total` in the account-index return is the full count while `rows` is truncated by the requested
  `count`; reading `rows` without `total` would have produced a fake "missing position" failure
  (the first pass printed `total=3 rows=2` for USDC@20M `(1,0)` because it asked for `idsIndex+2`).
