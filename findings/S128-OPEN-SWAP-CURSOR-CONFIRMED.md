# S128 — H-100 CONFIRMED: `getLastOpenedSwap` is a per-`(tenor,direction)` cursor over the open-swap linked list, and `getLastSwapId` is a different function

tick s101 · 2026-12-31T04:0x–04:2xZ (sandbox clock) · post-window **READ-ONLY** · pins
20,000,000 / 22,000,000 / 23,500,000 / 24,500,000 / 26,500,000 / head 26,747,758 · no transaction,
no fork, no gate call

raw (all under `findings/snapshots/s101-20261231T0403Z/`)
- `open-swap-cursor.txt` — §1 (A), §2 (B), §3 (D sweep), §4 (E witness)
- `tenor-crosscheck.txt` — §2 cell-by-cell bucket reconstruction
- `controls.txt` — §5 positive controls (weETH real zero, tenor ≥ 3 revert)
- `watch/` in `findings/snapshots/watch-s101-20261231T0402Z/`, `prereg-check.txt`, `freeze-check.txt`,
  `param-watch.txt`, `fee-update-watch.txt`, `fee-edge-threshold.txt`, `fee-edge-four-pool.txt`,
  `authority.txt` + `authority-diff-vs-s98.txt`, `second-clock.txt` — §6

harness new: `findings/harness/open-swap-cursor-probe.py`

## 0. Why this measurement existed

S127 left exactly one open hypothesis (**H-100**: `getLastOpenedSwap` is a cursor over swaps *still
open*, not a lifetime counter) plus one named UNKNOWN (a `0` on USDT/weETH could be "no swaps" or "a
different `(tenor,direction)` key"). The ABI handed over the controls for free, so this tick closed both
without the 167-chunk `SwapOpened` log scan S127 had budgeted:

```
getLastOpenedSwap(uint8 tenor, uint256 direction) -> OpenSwapItem
    { swapId uint32, nextSwapId uint32, previousSwapId uint32, openSwapTimestamp uint32 }
getLastSwapId() -> uint256                        # a DIFFERENT function, the lifetime counter
getSwap(uint8 direction, uint256 swapId) -> Swap  # full record: id, buyer, openTimestamp, tenor,
                                                  # direction, idsIndex, collateral, notional, ..., state
```

Three falsifiers, all cheap:
1. if `getLastSwapId()` is monotone while `getLastOpenedSwap` is not, they are different quantities;
2. if the swap the cursor names is **not** the state-word-1 record at that pin, H-100 is FALSIFIED;
3. if the cursor of a bucket equals the highest-id state-1 swap **of that bucket**, H-100 is CONFIRMED —
   and every `0` is explained rather than assumed.

## 1. OBSERVED (M-453) — the lifetime counter is monotone, the cursor is not, and the bucket key space is exactly 6

```bash
RPC=https://eth.drpc.org python3 findings/harness/open-swap-cursor-probe.py
```

`getLastSwapId()` (lifetime) vs `getLastOpenedSwap(0,0)` (cursor), through the **proxies**:

| pin | stETH `0x08a8…` | weETH `0x77Fe…` | USDC `0xB3d1…` | USDT `0x364f…` |
|---|---|---|---|---|
| 20,000,000 | 76 / **72** | 0 / 0 | 1326 / **1325** | 405 / **0** |
| 22,000,000 | 131 / **130** | 0 / 0 | 1354 / **0** | 435 / **0** |
| 23,500,000 | 161 / **161** | 0 / 0 | 1371 / **1370** | 455 / **0** |
| 24,500,000 | 169 / **0** | 0 / 0 | 1378 / **0** | 463 / **0** |
| 26,500,000 | 172 / **0** | 0 / 0 | 1378 / **0** | 463 / **0** |
| head 26,747,758 | 172 / **0** | 0 / 0 | 1378 / **0** | 463 / **0** |

- OBSERVED: `getLastSwapId()` never decreases on any pool (stETH 76→131→161→169→172, USDC
  1326→1354→1371→1378→1378→1378, USDT 405→435→455→463→463→463) — it is the lifetime counter.
- OBSERVED: `getLastOpenedSwap` is non-monotone **on the same pool at the same pins** — that alone
  refutes the lifetime-counter reading (M-451 extended).
- OBSERVED: the full `(tenor, direction)` sweep at the era pins shows the value is **per bucket**:
  USDT reads `0` in `(0,0)` and `405/435/455` in `(0,1)` — i.e. **S127's named UNKNOWN is closed: the
  USDT `0` was a bucket fact, never "no swaps"**.
- OBSERVED: `tenor ∈ {0,1,2}` answer; `tenor ∈ {3,4,255}` **revert with empty returndata** on the same
  call at the same pin (`controls.txt`), so the key space is exactly 3 tenors × 2 directions = **6
  buckets, all six probed** — a `0` in the sweep is therefore "no open swap in that bucket", not an
  unprobed key.
- OBSERVED: weETH `getLastSwapId()` is **0 at every pin including head**, while the same proxy answers
  the whole family with well-formed zero returndata (32 / 384 / 128 bytes, `controls.txt`) — so this is a
  **real** "no swap was ever issued on the weETH pool", not a fallback artefact.

## 2. OBSERVED (M-454) — the cursor equals the highest-id OPEN swap **of its own bucket**: 18 cells, 0 contradictions

`getSwap(direction, id)` carries `tenor`, `direction` and `state` on the record itself, so every id near
the cursors was labelled at the same pin (`tenor-crosscheck.txt`) and each bucket cell reconstructed:

**USDC @ 20,000,000** (cursors `(0,0)=1325 (0,1)=1324 (1,0)=1319 (2,0)=1326 (2,1)=1321 (1,1)=0`)

| id | tenor | direction | state | bucket cell |
|---|---|---|---|---|
| 1319 | 1 | 0 | 1 | `(1,0)` = **1319** ✓ |
| 1320 | 0 | 1 | **0** | closed → not a cursor ✓ |
| 1321 | 2 | 1 | 1 | `(2,1)` = **1321** ✓ |
| 1322 | 0 | 1 | 1 | open, but 1324 is later in the same bucket → not the cursor ✓ |
| 1323 | 0 | 0 | 1 | open, but 1325 is later → not the cursor ✓ |
| 1324 | 0 | 1 | 1 | `(0,1)` = **1324** ✓ |
| 1325 | 0 | 0 | 1 | `(0,0)` = **1325** ✓ |
| 1326 | 2 | 0 | 1 | `(2,0)` = **1326** ✓ |

**stETH @ 20,000,000** (cursors `(0,0)=72 (0,1)=76 (1,0)=75`, rest 0): 72→(0,0) ✓, 73/74/76 tenor 0
dir 1 open with 76 the highest ⇒ `(0,1)=76` ✓, 75 tenor 1 dir 0 ⇒ `(1,0)=75` ✓, `(1,1)` and both `(2,*)`
have no open swap ⇒ 0 ✓.

**stETH @ 22,000,000** (cursors `(0,0)=130 (0,1)=131 (2,1)=127`): 127 tenor 2 dir 1 ⇒ `(2,1)=127` ✓,
128/129/131 tenor 0 dir 1 with 131 highest ⇒ `(0,1)=131` ✓, 130 tenor 0 dir 0 ⇒ `(0,0)=130` ✓.

**18 bucket cells explained, 0 contradictions.** A stale cursor (a cursor naming a closed swap) is the
one shape that would have falsified H-100, and it does not occur in any cell.

## 3. OBSERVED (M-455) — the decisive witness: the counter and the cursor disagree *by a closed swap*

USDC @ 23,500,000 (`open-swap-cursor.txt` §E):

```
lastSwapId = 1371   bucket cursors = { (0,0): 1370 }
  swap 1369: dir0=id1369 state=0  | dir1=id0
  swap 1370: dir0=id1370 state=1  | dir1=id0     <- the cursor
  swap 1371: dir0=id1371 state=0  | dir1=id0     <- the LAST ID EVER ISSUED, closed
```

- OBSERVED: the highest id ever issued (1371, buyer `0x4dfeb300…`, openTs 1758295199) is in state 0
  while the cursor names 1370 (buyer `0xfd9f45f1…`, openTs 1758203531, state 1). The two functions
  therefore measure different things, and the cursor is not "the last swap" in the issuance sense.
- OBSERVED: the same row replicated on stETH @ 23,500,000 (`161` open, `159`/`160` state 0) and on
  USDT @ 23,500,000 (`455` open in `(0,1)`, `453`/`454` state 0).
- OBSERVED: at 24,500,000 **no** bucket on USDC or USDT names any of the last three issued ids
  (1376/1377/1378 and 461/462/463 all state 0) while `getLastSwapId` is 1378 / 463 — a closed book with a
  live counter.
- OBSERVED (independent confirmation through the account path): `getSwapsPayFixed(0xfd9f45f1…, 0, 10)` at
  23,500,000 returns `totalCount = 1`, one row, `id=161 state=1` on stETH and `id=1370 state=1` on USDC —
  the same buyer holds exactly the one open swap the cursor names.

## 4. OBSERVED (M-456) — the ledger is a **per-bucket doubly linked list**, and its `previousSwapId` skips other buckets

`getLastOpenedSwap(0,0)` on USDC @ 20,000,000 returns `{swapId 1325, nextSwapId 0, previousSwapId 1323,
openSwapTimestamp 1715593547}`. Swap 1323 is tenor 0 / direction 0 (open, §2); swap 1324 is **higher** and
open but belongs to direction 1. So `previousSwapId` links to the previous open swap **in the same
bucket**, not the previous id — the structure is one doubly linked list per `(tenor, direction)`, with
`nextSwapId = 0` on the tail (the item `getLastOpenedSwap` returns). `openSwapTimestamp` on the node
equals the swap's own `openTimestamp` in every node cross-checked (1325: 1715593547 = 1715593547; stETH
161: 1758203555; USDC 1370: 1758203531).

**Verdict on H-100: CONFIRMED**, with the falsifier it was designed against (a cursor naming a closed
swap) explicitly absent in 18/18 reconstructed cells and 12/12 pool-pin witness rows.

## 5. OBSERVED (M-457, method) — the trap this tick walked into: two deployed `getSwap` layouts

The first pass decoded `getSwap` with the stETH ABI (`AmmTypesBaseV1.Swap`, **12** words, carries
`direction`) and reported USDC/USDT as `undecodable` — which reads like UNMEASURED but is actually a
decoder bug: the USDC/USDT build returns `AmmTypes.Swap`, **11** words, **no `direction` field**
(352 bytes of returndata, not 384). Keying the decoder off the returndata length fixed it and the same
calls returned real records. Rule 54's family again ("same name, different layouts"), now on returndata
*shape* rather than on argument encoding.

Also deliberately NOT asserted: the **ordinal** of `IporTypes.SwapState`. The ABI carries the enum name
and not its values, and the data show only two values (0 and 1) across every read; the finding rests on
the *correlation* ("state 1 exactly where a bucket cursor names it"), never on "1 = OPEN". A closed swap
keeps its buyer/notional/`openTimestamp` and reads state 0, so the ordinal mapping is recorded as
**UNKNOWN** and is not needed for the conclusion.

## 6. Alarm set, s101 (all green; every sub-script rc=0, rule 102 satisfied)

```
WATCH 0x198236a | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025631646988380073 AM=31.420285589078674312 LP=30.374146976691140196 coverage=1.035286x
weETH supply=0.438684912160995870 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x
USDC  surplus=708.639481 coverage=1.007650x | USDT surplus=898.585890 coverage=1.052682x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
PARAM 0x1982373 | keys=75 drift=0 new=0
fee 11,011,733,042,269,290 (13th identical read) | f* = 929,154,973,002,383,021 (92.915497 %, 91.814324 pp below)
per-lane 26,747,762: stETH liquidity-bound X_obs 2,250,755,676,068,630,790 residual 0 |
  USDC mw-payable 90,586,523,509 | USDT 17,203,993,725 | weETH 0/0/0
prereg  FLAT_CONSISTENT - no rebase in (26,746,657, 26,747,761]; due block 26,750,233 (14th flat read)
freeze  FLAT_CONSISTENT - no rebase in (26,747,262, 26,747,762]; buckets bit-identical, identity residual 0
authority probe (due s101) BYTE-IDENTICAL to s98 except the header block number (26747762 vs 26747460)
second clock: 30 events, d_report_ts [86400], 12:00:11Z on 30/30, latency band [1296, 1380],
  oracle window [26,750,253, 26,750,261] inside frozen DUE_WINDOW, 2,463..2,512 blocks from head 26,747,765
```

The rebase event is due **2026-12-31T12:21:47Z..12:23:11Z** (wall clock); at this tick's 04:2xZ it is
~8 h away, so `FLAT_CONSISTENT` is the correct reading, never "late" (rule 108).

## 7. Consequence for the engagement

**No payability change.** Both functions are `view`; the swap surface has been closed to third parties
since the ~23.88M upgrade (S8, S47, S80), and nothing measured here moves value. What changed is that
the last open hypothesis and the last named UNKNOWN of the function-level surface are now both closed,
so **the function-level surface has zero open questions** — and the only remaining class of new finding
is a property that spans functions (structure S106, economics S108..S110, governance S112).

One bug class was implicitly refuted on the way: a close path that fails to unlink its node would leave a
cursor naming a state-0 swap. That shape does not appear in 18/18 cells. **S28 stands; NOT PAYABLE.**
