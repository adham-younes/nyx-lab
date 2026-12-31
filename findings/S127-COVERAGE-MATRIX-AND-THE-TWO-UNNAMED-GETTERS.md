# S127 — the ABI surface is named exhaustively (339 functions, 2 never written about, both views), and the two unnamed legacy getters turn out to read a live, NON-MONOTONIC swap ledger

tick s100 · 2026-12-31T03:4xZ (sandbox clock) · post-window **READ-ONLY** · pins 26,747,652 /
26,747,654 / 26,747,656 + archive 20,000,000 / 22,000,000 / 23,500,000 / 24,500,000 / 25,500,000 /
26,500,000 / 16,750,000 · no transaction, no fork, no gate call

raw
- `findings/snapshots/s100-20261231T0341Z/coverage-matrix.txt` (§1)
- `findings/snapshots/s100-20261231T0341Z/ledger-head.txt`, `ledger-era-sweep.txt` (§2)
- `findings/snapshots/s100-20261231T0341Z/notional-crosscheck.txt` (§3)
- `findings/snapshots/s100-20261231T0341Z/{watch,param,fee,fee-edge,prereg-check,freeze-check,second-clock}.txt` (§4)
- three `*-SUPERSEDED-impl-target.txt` files are the §3 defect kept on purpose (rule 69/120)

harness new: `findings/harness/coverage-matrix.py`, `findings/harness/legacy-swap-ledger-probe.py`

## 0. Why this measurement existed

The engagement has no open hypothesis in the freeze / rebase / AM-fee families (S126), so this tick
took the only remaining productive option: prove that the *function-level* surface is exhausted, or
find the part of it that no finding has ever named. The question is falsifiable and cheap: the ABI is
the reachable entry-point set (S106/M-383 measured that the deployed dispatch table equals the verified
ABI on 12/12), so an ABI function whose name appears nowhere in the written record is a surface that
has never even been discussed — and that is where a new class would have to live.

## 1. OBSERVED (M-450) — 339 ABI functions across the 12 in-scope contracts; 8 never named, 2 distinct, both `view`

```bash
python3 findings/harness/coverage-matrix.py
# corpus: findings/*.md + findings/**/*.md + findings/harness/*.py + state/engage/*.md
#         284 files, 2,698,165 bytes | ABI source: Sourcify v2 (cached under the snapshot dir)
```

| | count |
|---|---|
| ABI functions over the 12 in-scope contracts | **339** |
| `view` / `pure` | 162 |
| state-changing | 177 |
| never named anywhere in the corpus | **8** rows = **2 distinct** signatures |
| never-named **state-changing** functions | **0** |

The two distinct never-named functions are the same two on all four AmmStorage implementations
(`0x91c3…6ab1` USDC, `0x6228…3f2e` USDT, `0x4f4f…ef8c` weETH, `0x9525…a281` stETH):

| selector | signature | mutability |
|---|---|---|
| `0x66a40a53` | `getLastOpenedSwap(uint8,uint256)` | view |
| `0x282ecbf0` | `getSwapsPayFixed(address,uint256,uint256)` | view |

**INFERRED (and labelled as such deliberately):** this is a *mention* census, not a proof of analysis —
a hit means the name occurs somewhere, not that the behaviour was measured. Its only strong output is
the negative side, and that side is clean: **no state-changing entry point is unnamed**, so the next
class cannot be found by "we never looked at that function"; it can only come from a property that
spans functions.

## 2. OBSERVED (M-451) — the two unnamed getters are live, validating, and read a NON-MONOTONIC ledger

```bash
RPC=https://eth.drpc.org python3 findings/harness/legacy-swap-ledger-probe.py head
RPC=https://eth.drpc.org python3 findings/harness/legacy-swap-ledger-probe.py <pin>
```

`getLastOpenedSwap(0,0)` read **through the proxy** (see §3 for why this qualifier matters):

| pin | stETH `0x08a8…97c6` | USDC `0xB3d1…4bA5` | USDT `0x364f…B1CE` | weETH `0x77Fe…e3B5` |
|---|---|---|---|---|
| 20,000,000 | **72** | **1,325** | 0 | 0 |
| 22,000,000 | **130** | **0** | 0 | 0 |
| 23,500,000 | **161** | **1,370** | 0 | 0 |
| 24,500,000 | 0 | 0 | 0 | 0 |
| 25,500,000 | 0 | 0 | 0 | 0 |
| 26,500,000 | 0 | 0 | 0 | 0 |
| head 26,747,654 | 0 | 0 | 0 | 0 |

- OBSERVED: at head all four `(swapType, direction)` combinations `(0,0) (0,1) (1,0) (1,1)` return a
  well-formed **128-byte, all-zero** struct on all four storages — the getter exists and answers; it is
  not a fallback artefact.
- OBSERVED: the value is **not monotonic** — USDC reads 1,325 at 20.0M, **0** at 22.0M, then **1,370** at
  23.5M. A "last ever opened id" counter cannot fall to 0 and rise again, so **HYPOTHESIS H-100**: the
  getter returns the id of the last swap **still open** (0 when the pool has none open), i.e. it is a
  ledger *cursor*, not a lifetime counter. The 0-at-head row then agrees with S47 ("no swap is open at
  head", `resid` = 0) and with the standing watch's `soap_nonzero=0`.
- OBSERVED (negative control that the getter validates input, not silently zeroes): calling
  `getSwapsPayFixed(<treasury>, lastId-2, lastId)` on the same pin **reverts `IPOR_010`** — the treasury
  is not a swap opener, so the getter rejects the account instead of returning an empty array.
- OBSERVED (new era datapoint, no value claim): in the AmmStorage era the last open stETH swap id rose
  72 → 130 → 161 over 20.0M → 22.0M → 23.5M and is 0 at every pin from 24.5M onward; USDC rose to
  1,370 by 23.5M and is 0 thereafter; USDT and weETH read 0 at every AmmStorage-era pin probed. The
  swap surface therefore went **quiet between 23.5M and 24.5M**, which is the same window as the
  implementation upgrade S80 dated at 23.88M — INFERRED, consistent with S8 ("swap opening is closed to
  every third party: pause + off-chain signer") and with S47.
- UNKNOWN, and named as such: the four-combination sweep was run at head only; the era table is the
  `(0,0)` cell. A USDT/weETH 0 could be "no swaps" or "a different type/direction key". Not resolved.
- **No payability implication:** both functions are `view`. Nothing here can move value; S28 stands.

## 3. OBSERVED (M-452, method) — three ways this tick's probe could have produced a fake measurement, all three caught

1. **An implementation address is not the contract.** The first pass called the *implementations*
   (`0x9525…`, `0x4f4f…`, `0x91c3…`, `0x6228…`). Every read returned a well-formed 128-byte zero struct —
   because an impl answers from its own empty storage. It looked exactly like a clean measurement. The
   corrected harness targets the **proxies** (`0x08a8…`, `0x77Fe…`, `0xB3d1…`, `0x364f…`) and the same
   call returns 72/130/161/1,325/1,370 at the era pins. Raw kept as `*-SUPERSEDED-impl-target.txt`.
2. **A pre-deployment pin returns `0x`, not zeros.** At 16,750,000 all four read `0x` — the AmmStorage
   build did not exist yet (the proxies were the Milton/MiltonStorage pair, S47). `0x` is an era fact,
   never "zero".
3. **A selector absent from the current build is a control, not a result.** `getTotalOutstandingNotional()`
   (`0x5842f994`, the S47 numerator probe) **reverts on all four AmmStorage-era proxies at every pin
   including head** (`notional-crosscheck.txt`) — it belongs to the legacy `MiltonStorage` build. So the
   cheap cross-check "notional vs last-opened-id" is not available on this era and is recorded as
   NOT PERFORMABLE rather than as a zero.

## 4. Alarm set, s100 (all green, rule 102 satisfied — every sub-script rc=0)

```
WATCH 0x19822ff | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025631646988380073 AM=31.420289462827160014 LP=30.374150850439625888 coverage=1.035286x
weETH supply=0.438684912160995870 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x
USDC  surplus=708.639481 coverage=1.007650x | USDT surplus=898.585890 coverage=1.052682x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
PARAM 0x19822ff | keys=75 drift=0 new=0
fee 11,011,733,042,269,290  (12th identical read) | idle 2,225,970,955,420,390,693 | bound 2,250,755,676,068,630,790
f* = 929,154,982,383,722,300 wad = 92.915498 %  -> live fee 1.101173 % is 91.814325 pp BELOW (no alarm)
steth-rebase-prereg check     : FLAT_CONSISTENT (13th flat read; 0 TokenRebased in (26,746,657, 26,747,647]; due block 26,750,233)
freeze-margin-rebase-step check: FLAT_CONSISTENT (buckets bit-identical, identity residual 0)
```

`f*` moved in the 6th decimal vs s99 (92.915499 % → 92.915498 %) with `idle`/`mw` unchanged in their
leading digits: that is the idle/mw drift band, **not** an alarm (the alarm condition is live fee ≥ `f*`,
currently 91.8 pp away). The rebase event is still due in wall clock at 2026-12-31T12:21:47Z..12:23:11Z;
absence before that is FLAT_CONSISTENT (rule 108).

**Second clock — MEASURED on retry (corrects an earlier draft of this file).** The first `lido-oracle-clock.py` run was launched in the same batch and was still running after ~35 min (it was killed, not read), so the draft recorded it as UNMEASURED; a bounded retry (`timeout 300`, raw `second-clock-retry.txt`) returned the full table in ~1 min:

```
# events=30 intervals=29
d_report_ts set      = [86400]  -> EXACT 86400
report time-of-day   = ['12:00:11Z']   (30/30)
block latency band   = [1296, 1380] s
NEXT report_ts       = 1798718411 (2026-12-31T12:00:11Z)
NEXT block window    = 2026-12-31T12:21:47Z .. 2026-12-31T12:23:11Z
NEXT block (oracle)  = [26750253, 26750261]  vs frozen DUE_WINDOW [26750228, 26750277]
OVERLAP with frozen window: YES | blocks to window = 2566..2615 from head 26747662
```

Identical to the s99 read on every field ⇒ the second clock is unchanged, the two armed falsifiers and the oracle window still agree, and nothing about the event's timing has moved. The method note stands: a hung run is not a measurement (rule 102), and the retry had to be bounded to be readable.

---

## METHOD (binding, extends the set to 122)

- (**120**) **A function-level coverage claim needs both sides: the complete entry-point set and a
  complete corpus.** The negative is only as good as the ABI source (S106/M-383 already proved ABI ==
  dispatch) and the corpus glob (recorded with its file count and byte count). A mention census can
  over-claim (a name in a table is not an analysis) but cannot under-claim: a name that appears nowhere
  is certainly unreviewed (§1).
- (**121**) **Never call an implementation to read state.** An impl answers from its own storage, and a
  getter will happily return a well-formed zero struct, which is indistinguishable from a real zero
  (§3.1). The proxy is the contract; the impl is the code. This is the second instance of the same
  family as rule 78 (a blank line is not a zero).
- (**122**) **A monotonic name is not a monotonic quantity.** `getLastOpenedSwap` is not monotonic across
  pins (1,325 → 0 → 1,370), which refutes the "lifetime counter" reading without any source read — the
  cheapest way to test a getter's semantics is a second pin, not a docstring (§2).

## Verdict

**NOT PAYABLE.** The function-level surface is named exhaustively (no unnamed state-changing entry point),
the only two unnamed functions are `view`s that read a swap ledger with no open swaps at head, and the
alarm set is green. No new class is named by this measurement — it removes the possibility that a class
was hiding in an unreviewed function. **S28 stands; freeze class CLOSED (S32+S113+S123+S124+S126).**

### Next (s101)
1. **The two armed falsifiers in wall clock** — event due on chain 2026-12-31T12:21:47Z..12:23:11Z;
   do not re-record either prereg (rule 98); if the wall window closes with no event, run
   `RPC=https://rpc.mevblocker.io CHUNK=9000 python3 findings/harness/steth-rebase-locate.py 26743087 <head>`
   **before** any "late" language.
2. Second clock: DONE at s100 on retry (unchanged); re-read at s101 as usual.
3. Authority probe due **s101** (3-tick cadence).
4. H-100 falsifier, only if a cheap opener is available: recover an opener from a `SwapOpened` log in
   22.0M..23.5M (`LOG_RPC=mevblocker`, 9,000-block chunks — ~170 chunks, i.e. its own tick) and read
   `getSwapsPayFixed(opener, 161, 161)` at 23.5M and 24.5M. If the struct still resolves at 24.5M while
   `getLastOpenedSwap` reads 0, H-100 is CONFIRMED and the getter is a cursor, not a counter.
