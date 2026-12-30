# S108 — tick s81: standing watch green, and the half-up fee bound reproduces wei-exactly at a new pin

Read-only tick. No transaction, no fork, no gate op. Stage `post_window_readonly`
(grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; renewal is operator-held — see
`findings/RENEWAL-REQUEST.md` / `docs/RENEWAL.md`).

RPC `https://eth.drpc.org`. Sandbox rebuilt this tick: `python3 -m pip install pycryptodome`
(harnesses are pure `urllib`; no `cast`/`forge` needed). Head `0x19806b7` = block **26,740,407**.

---

## 1. Standing watch — OBSERVED

```
WATCH 0x19806b7 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 float=0.025630026264454309 AM=31.413672486933528931 LP=30.367532289682620734 coverage=1.035293x rate=1.163513224636531788
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90582.260901 LP=92623.829514 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17203.343437 LP=17055.980497 surplus=898.585890 coverage=1.052685x
```

All six alarm terms zero. Coverage byte-identical to s65–s80 (USDC surplus 708.639481 /
USDT 898.585890 to the wei; stETH 1.035293x; weETH 1.000000x); the only movement is the
derived USDT coverage ratio 1.052684 → 1.052685 (rate drift, not a state change).

Command: `bash findings/harness/standing-watch.sh s81`
Raw: `findings/snapshots/watch-s81-20261230T0322Z/`

## 2. Per-tick fee read — OBSERVED

```
   pin                fee         fee%                     idle              maxWithdraw                    bound
26739817  10410065415962150     1.041007      2251443348425784830     31413693716380136372      2275127575314467793
26739885  10831954427582520     1.083195      2251443348425784830     31413691242002068951      2276097937558129049
26739935  10831954427582520     1.083195      2251443348425784830     31413689448974483863      2276097937558129049
26740406  10831954427582520     1.083195      2251443348425784830     31413672451072977229      2276097937558129049
```

Fee `getWithdrawFee()` = 10,831,954,427,582,520 (1.083195 %), plateau since the s76 step at
26,739,885. Idle bit-identical `2,251,443,348,425,784,830`; bound `2,276,097,937,558,129,049`
unchanged ⇒ **no re-bisect** (re-bisect only on a fee move). maxWithdraw falls monotonically
(31.4136912 → 31.4136724) as expected from the accrual; bound unaffected because it tracks idle+floor.

Command: `RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py`

## 3. M-389 reproduced wei-exactly at a NEW pin — OBSERVED (falsifiable confirmation)

The newest surface (S107 / M-387..M-390, the fee-bucket claim path) was re-measured at
block **26,740,408** — 72 blocks / ~4 ticks after s80's pin 26,740,336. Reproduced:

| path | s80 max wad (pin 26740336) | s81 max wad (pin 26740408) | +1 wad |
|---|---|---|---|
| USDC toTreasury | 323,624,163,499,999,999,999 | **323,624,163,499,999,999,999** | IPOR_326 |
| USDC toCharlie  | 380,000,000,499,999,999,999 | **380,000,000,499,999,999,999** | IPOR_322 |
| USDT toTreasury | 435,560,885,499,999,999,999 | **435,560,885,499,999,999,999** | IPOR_326 |
| USDT toCharlie  | 460,000,000,499,999,999,999 | **460,000,000,499,999,999,999** | IPOR_322 |
| stETH (cash, Lido) | balance+1 = 25,630,026,264,454,310 | **25,630,026,264,454,310** | BALANCE_EXCEEDED |
| weETH (book 0) | IPOR_006 / IPOR_326 / IPOR_322 | **unchanged** | — |

Every boundary is `unit*1e12 + 5e11 - 1` with `unit = floor(bucket/1e12)`, i.e.
`IporMath.division` rounding **HALF-UP** — a property of the deployed bytecode, confirmed at a
new block, not an artefact of one pin. INFERRED: this is reproducible from clean state on any
RPC (read-only `eth_call` from the role holder, EOA control in the same run).

### Harness correctness fix (this tick)
`findings/harness/fee-bucket-claim.py` previously predicted the BOOK bound as the **raw** book
in wad (`min(book, cash)`), which is *above* the real boundary for 6-decimal assets. On USDT
`toTreasury` (book 435,560,885.665680743737 > half-up cap 435,560,885.499999999999) this made
all three probes (book-1/book/book+1) revert `IPOR_326`, i.e. the harness could not name the
bound. Fixed to compute the exact WAD-INPUT boundary:

```python
half = q // 2
book_wad     = (book // q) * q + half - 1 if q > 1 else book
cash_wad_max = cash_units * q + half - 1 if q > 1 else cash_units
pred_wad     = min(book_wad, cash_wad_max)
```

After the fix every probe lands `[bound-1=OK, bound=OK, bound+1=REVERT(<book code>)]`, so the
harness now *reproduces* M-389 rather than merely restating it. Before/after raws kept:
`fee-bucket-claim-v1-naive-book.raw` vs `fee-bucket-claim.raw`.

Command: `RPC=https://eth.drpc.org python3 findings/harness/fee-bucket-claim.py 26740408`
Raw: `findings/snapshots/s81-20261230T032xZ/fee-bucket-claim.raw`

## 4. Method rule (extends the set)

**74.** A one-sided limit that passes through a unit conversion must be expressed in the
*input* space: for a half-up `x→round(x/q)`, the largest input satisfying `limit L` is
`L*q + q/2 - 1`, never `L`. Predicting `min(book, cash)` on the raw amounts under-states the
bound for 6-dp assets and silently makes the boundary probe fail to name the bound (corrected
here; same family as rule 71 “booked ≠ claimable” and rule 54 “same name, different layouts”).

## 5. Verdict

No payability change. S107/M-387..M-390 stand and are now reproduced at a fresh pin. The charge
remains role-gated (one manager `0xb7be8279…3459` on all four assets; EOA → IPOR_404/IPOR_406)
and revenue-liveness-limited (stETH CASH-bound at float+1 wei; USDT aggregate cash cover 0.839x).
**S28 verdict unchanged: NOT PAYABLE.** The remaining risk is a *change* (fee step, param setter,
upgrade), which the standing watch + fee read cover each tick.

## Snapshot index (this tick)
- `findings/snapshots/watch-s81-20261230T0322Z/` — impl/wiring/pause/soap4/emergency + SUMMARY
- `findings/snapshots/s81-20261230T032xZ/fee-bucket-claim.raw` — corrected run @ 26740408
- `findings/snapshots/s81-20261230T032xZ/fee-bucket-claim-v1-naive-book.raw` — pre-fix run (same pin)
