# S120 — the rebase cadence is TIME-driven, so the armed falsifier's "due block" is a WINDOW (s93)

tick s93 · 2026-12-31T01:2xZ (sandbox clock) · post-window READ-ONLY · block pin 26,746,957–26,746,961
harness `findings/harness/steth-rebase-cadence.py` (new) · raw `findings/snapshots/s93-20261231T0123Z/cadence.txt`
plus the s93 per-tick alarm set `findings/snapshots/watch-s93-20261231T0121Z/`

## 0. Why this measurement existed

The armed falsifier (`steth-rebase-prereg.py`, M-420) is **block-gated**: the tripwire can only
return `CONFIRMED`/`FALSIFIED` once the next Lido `TokenRebased` lands. The brief carried
`due_block 26,750,233` as a **point** and derived `due ≈ 2026-12-31T12:26Z` from a single
measured interval (S117/M-417: "7,146 blocks / 86,400 s exactly"). A point estimate that has
never been tested for dispersion invites the wrong verdict later: a flat `idle` 200 blocks past
26,750,233 would look like "the rebase is late => unnamed fourth writer". So this tick measured
the **cadence distribution** instead of re-reading a bit-identical `idle` for a sixth time.

## 1. OBSERVED — 8 rebases, 7 intervals, `timeElapsed` is a constant 86,400 s

```
RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 \
  python3 findings/harness/steth-rebase-cadence.py 26690000 26746957
#  block        utc                 d_blocks  d_seconds  timeElapsed  rate_pre -> rate_post
  26693060     2026-12-23T12:21:59Z                             86400  1.252747758201196326 -> 1.252827183154527235
  26700204     2026-12-24T12:21:59Z      7144      86400        86400  1.252827183154527235 -> 1.252902932042297302
  26707345     2026-12-25T12:21:59Z      7141      86400        86400  1.252902932042297302 -> 1.252980466796681958
  26714493     2026-12-26T12:21:59Z      7148      86400        86400  1.252980466796681958 -> 1.253058427472452108
  26721639     2026-12-27T12:23:11Z      7146      86472        86400  1.253058427472452108 -> 1.253133244944648395
  26728789     2026-12-28T12:22:11Z      7150      86340        86400  1.253133244944648395 -> 1.253211727983050139
  26735941     2026-12-29T12:21:59Z      7152      86388        86400  1.253211727983050139 -> 1.253294732769912434
  26743087     2026-12-30T12:21:59Z      7146      86400        86400  1.253294732769912434 -> 1.253373985312944416
# intervals=7  d_blocks=[7141, 7144, 7146, 7148, 7150, 7152]  d_seconds=[86340, 86388, 86400, 86472]  timeElapsed_set=[86400]
# mean block time over span = 12.08947 s/block (50027 blocks / 604800 s)
CADENCE TIME_DRIVEN | intervals=7 timeElapsed_set=[86400] ... block_spread=11 wall_jitter=132s
        mean_block_time=12.08947 due_window_blocks=26750228..26750239
```

**M-424 (OBSERVED).** The oracle declares its own accounting period in the event: `timeElapsed`
is **86,400 in 8 of 8 events**, so the accrual window is fixed in *time*, and the block the report
lands on is only a consequence of block production. Blocks between reports span **7,141 … 7,152**
(spread **11**); wall-clock spacing spans **86,340 … 86,472 s** (jitter **132 s**); **6 of 8**
events land at exactly `12:21:59Z`. Mean block time over the same 50,027 blocks is
**12.08947 s/block** (604,800 s / 50,027). S117's "7,146 blocks / 86,400 s exactly" is the
**modal** interval (it recurs twice), not a constant.

**M-425 (OBSERVED).** Therefore the next rebase after `26,743,087` is due in the **window**
`26,743,087 + [7,141, 7,152] = [26,750,228, 26,750,239]`, i.e. wall clock
**2026-12-31T12:21:00Z … 2026-12-31T12:23:11Z**, mode `26,750,233` @ `12:21:59Z`. The brief's
point estimate is the mode; the honest statement is the window. Rule 103 below.

**This does not weaken the falsifier.** The frozen verdict rule (M-420, rule 98) is: `FALSIFIED`
requires **a `TokenRebased` to exist in the window with `shares` unchanged and `idle`
bit-identical**; a flat `idle` with **zero** `TokenRebased` is `FLAT_CONSISTENT` by construction.
So a late report cannot be misfiled as a fourth writer — but a tick that *reports* "due block
passed, still flat" as if it were evidence would be wrong, and that is the error this tick
prevents. The prereg JSON was **not** re-recorded (rule 98 honoured).

## 2. OBSERVED — the log census is complete, proven by the rate chain

**M-426 (OBSERVED).** Across all 8 events the rate is **continuous**: each event's
`preTotalEther / preTotalShares` equals the previous event's `postTotalEther / postTotalShares`
to **≤ 1.6e-23 absolute** (≈123 wei of pooled ether on 7.7e24 shares — between-report
mint/burn rounding, not a gap). Two consequences:

1. **No rebase was missed** by the 57,000-block `eth_getLogs` census (a missed event would open
   a one-day rate hole; there is none). This is a completeness proof for the census, not an
   assumption.
2. The decode is **validated against values recorded independently and earlier**: the pairs
   `1.253211727983050139 → 1.253294732769912434` (26,735,941) and
   `1.253294732769912434 → 1.253373985312944416` (26,743,087) are exactly the numbers in
   S117/M-419 and S118/M-421. A decoder that had shifted one 32-byte word could not reproduce them.

Realised accrual over the span, post-to-post over exactly 7 days (604,800 s):
`1.252827183154527235 → 1.253373985312944416` = **+0.0436454577 % / 7 d = 2.275799 %/yr**
(exact integer ratio `1342029862929939204804453088008308179056454112 /
3074844286917707310469545801103829411888977274635`); the **last** interval alone is
**2.3081 %/yr**. Both are inside the band `[2.0 %, 3.5 %]` that M-421 pre-registered **before**
this data existed — an out-of-sample pass of the CONFIRMED branch over six further intervals,
which is the strongest form the armed falsifier can be supported in before its due window.

## 3. OBSERVED, out of scope, recorded so it is not re-derived — pre/post totals are not a reward

**M-427 (OBSERVED, out-of-scope metadata).** The `TokenRebased` payload is **not** "post = pre +
reward": on every one of the 7 intervals the post totals are **lower** in *both* legs
(e.g. 26,743,087: `shares −745,356,477,217,026,754,420`, `ether −325,957,668,763,839,977,273`)
while the **rate rises** (`1.253211727983050139 → 1.253373985312944416`). The mechanism that
removes share-ether net of the reward (Lido withdrawal-queue accounting inside the report) is
**UNKNOWN** to me and is **Lido-internal**: it is outside the 11 in-scope IPOR addresses and
cannot affect payability, so it is recorded and not chased. See rule 104 — my first attempt at
"fee as a share of reward" produced `−21.4 %`, which is the arithmetic of a wrong premise, and it
was caught only because the sign was absurd.

## 4. Per-tick alarm set at s93 — all executed terms 0

| term | value | note |
|---|---|---|
| `WATCH 0x198204d` | `impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0` | pause sub-script **rc=0**: 76 rows, **24 paused / 52 not-paused**, same partition as S23/s91/s92 (rule 102 satisfied — the term was *executed*) |
| WIRING | GREEN — every pointer matches the S2/S20 baseline | |
| supply / coverage | stETH supply `26.099860015917816652` float `0.025631646988380073` coverage `1.035286x`; weETH supply `0.438684912160995870` float `0.486320372188819783` coverage `1.000000x`; USDC surplus `708.639481`; USDT `898.585890` | all SAME as s92 |
| `PARAM 0x198204e` | `keys=75 drift=0 new=0` | |
| fee | `11,011,733,042,269,290` — **6th identical read**; `idle` bit-identical `2,225,970,955,420,390,693`; bound `2,250,755,676,068,630,790` | no re-bisect |
| fee-edge | `f* = 929,155,038,752,579,273` wad (**92.915504 %**) vs live `1.101173 %` = **91.814331 pp** below | the 6.47e9-wei move in `f*` vs s92 is the **`mw`** term (`31,420,314,391,116,026,341` at the s93 pin), not fee/idle — both of which are bit-identical |
| per-lane @26,746,956 (rule 90) | stETH liquidity-bound `X_obs 2,250,755,676,068,630,790` residual **0**; USDC **mw-payable** `X_obs = mw = 90,586,804,542` (idle 11,268,535,883); USDT **mw-payable** `17,204,047,086` (idle 11,111,648,450); weETH `0/0/0` | **modes identical to s89..s92** ⇒ rule 94: no alarm |
| armed falsifier | `steth-rebase-prereg.py check` → **FLAT_CONSISTENT** at pin **26,746,954**; shares / idle / rate / fee bit-identical to `pre_pin` 26,746,657; `TokenRebased` in window **0** | 3,279 blocks to the mode due block; tripwire working, not a result |
| authority probe | **not due** (s92 = unchanged: role 902 admin 100 / guardian 2 / delays 0, sole immediate member = setter EOA `0x6d3be3f8..e6e6`, 9 of 28 gated) | crawler only on a membership change |

**NOT PAYABLE. S28 stands.** A rebase raises `idle`, the ceiling and every claim pro-rata; the
cadence is Lido's, not IPOR's, and the falsifier it gates is a *model* check on the vault's
balance identity, not an extraction path.

## 5. Method rules added (binding, set now 104)

**(103) A block-gated test on a time-driven event has a due WINDOW, not a due block.** Measure the
interval distribution (blocks *and* wall clock) before writing a point estimate into a brief;
otherwise "late" and "falsified" are confusable. Here: `timeElapsed ≡ 86,400 s`, block spread 11,
wall jitter 132 s, window `[26,750,228, 26,750,239]`. Corollary: the point estimate in a brief is
the **mode**, and must be labelled as such.

**(104) Validate a log decode against an independently recorded value pair, never against your own
derived arithmetic.** Two rate pairs decoded here reproduce S117/M-419 and S118/M-421 exactly, so
the word offsets are proven; the *derived* quantity "fee share of reward" came out `−21.4 %` on the
same correctly-decoded data — a wrong premise, not a wrong decode. A decoder is proven by
reproducing an external number; a derived quantity is proven by its own external check, and an
absurd sign is a stop signal, not a rounding note.

## 6. Next (s94)

(a) `steth-rebase-prereg.py check` — one command; **expect FLAT until the window
`[26,750,228, 26,750,239]` opens at ≈`2026-12-31T12:21Z`**. Do not re-record the prereg (rule 98);
a flat read inside the window with zero `TokenRebased` is `FLAT_CONSISTENT`, and only a
`TokenRebased` with `shares` unchanged + `idle` bit-identical is `FALSIFIED` (that is the fourth
writer). After the window closes with no event, run
`RPC=https://rpc.mevblocker.io CHUNK=9000 python3 findings/harness/steth-rebase-locate.py 26743087 <head>`
before any "late" language.
(b) per-tick watch + param + fee (re-bisect only on a fee move) + fee-edge + per-lane row at
`blockNumber−1`, rule 102 applied to every rc=1 sub-script.
(c) authority probe next due s95; crawler only on a membership change; weETH bucket-word watch
(LOW) only if a tick is otherwise idle.
(d) any NEW class must be NAMED first — structure proven complete (S106), economics reproduced
(S108..S110), governance graph closed (S112); freeze class stays CLOSED (S32 + S113).
