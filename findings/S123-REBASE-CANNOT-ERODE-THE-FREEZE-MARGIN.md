# S123 — a Lido rebase cannot erode the freeze margin: exact back-test on 26,743,087 + a frozen prediction for 2026-12-31T12:00:11Z

tick s96 · 2026-12-31T02:2xZ (sandbox clock) · post-window **READ-ONLY** · pins 26,747,256 /
26,747,262 / 26,743,086 / 26,743,087 · no transaction, no fork, no gate call

raw
- `findings/snapshots/s96-20261231T0222Z/prereg-check.txt` (armed S118 falsifier)
- `findings/snapshots/s96-20261231T0222Z/freeze-rebase-backtest.txt` (NEW measurement, §1)
- `findings/snapshots/s96-20261231T0222Z/freeze-rebase-prereg-record.txt` (NEW prereg, §3)
- `findings/snapshots/s96-20261231T0222Z/oracle-clock.txt` (second clock)
- `findings/snapshots/s96-20261231T0222Z/watch.txt` (standing watch)

harness new: `findings/harness/freeze-margin-rebase-step.py` (`backtest` / `record` / `check`)
prereg new: `findings/harness/freeze-margin-rebase-prereg.json` — a **different** prediction from
`steth-rebase-prereg.json`, which was not touched (rule 98)

## 0. Why this measurement existed

The only payable class this engagement ever had in scope is the `getLiquidityPoolBalance()` freeze
(S5/S32/S113): `float + maxWithdraw < collatPF + collatRF + pubFee + treasury + liqDeposits`.
S113 proved the margin is not eroding **between** rebases, and S32/S113 refuted reachability.
What no tick had measured is the margin's behaviour **at** a rebase, and the two legs are not
obviously of the same kind: `float` is a raw stETH balance (rebases daily) while the five buckets
are stored wad integers (cannot rebase). If the buckets had rebased with the balance the margin
would move by the daily accrual (2.3 %/yr) in the direction that matters; if they did not, the
margin can only improve. That is a falsifiable, exact-integer question, and the last
`TokenRebased` (26,743,087, report 2026-12-30T12:00:11Z) is a free out-of-sample event to test it on.

## 1. OBSERVED (M-437) — the rebase step is EXACT: `float` rebases, the five buckets do not, and `LP` steps by exactly `float_step + mw_step`

```bash
RPC=https://eth.drpc.org python3 findings/harness/freeze-margin-rebase-step.py backtest 26743087
```

Event: `TokenRebased` at block **26,743,087**, tx `0x0ddc621a…d206ba`, `report_ts=1798632011`
(`2026-12-30T12:00:11Z`), `timeElapsed=86400`, `pre_shares=7674867282416807741621202`,
`pre_pooled=9618870739761117775196510`, `post_shares=7674121925939590714867782`,
`post_pooled=9618544782092353935219237`, `sharesMintedAsFees=53749699267417804012`.

| term | block 26,743,086 | block 26,743,087 | step |
|---|---|---|---|
| `float` = stETH.balanceOf(treasury) | `25,630,026,264,454,309` | `25,631,646,988,380,073` | `+1,620,723,925,764` |
| `sharesOf(treasury)` | `20,450,118,870,131,425` | `20,450,118,870,131,425` | **0** (share count is rebase-invariant) |
| `AM.maxWithdraw(treasury)` | `31,403,507,021,164,707,426` | `31,403,509,212,983,186,690` | `+2,191,818,479,264` |
| buckets (`collatPF/collatRF/pubFee/treasury/liq`) | `0/0/360000000000000000/711770259375914196/0` | **identical** | **0** |
| `getLiquidityPoolBalance()` | `30,357,366,788,053,247,539` | `30,357,370,600,595,652,567` | `+3,812,542,405,028` |
| identity residual (`float+mw−buckets−LP`) | `0` | `0` | — |

Four predictions, all four hold:

1. **Exact rebasing-balance model.** `sharesOf(treasury)_pre × post_pooled // post_shares`
   = `25,631,646,988,380,073` = the observed `float` at 26,743,087, **residual 0 wei**. The
   treasury's stETH balance is a pure rebasing balance and its step is computable to the wei.
2. **Buckets are not rebased.** All five subtracted terms are **bit-identical** across the event.
3. **LP identity.** `lp_step (+3,812,542,405,028) == float_step + mw_step − buckets_step`
   `(+1,620,723,925,764 + 2,191,818,479,264 − 0)`, **difference 0 wei**.
4. **Direction.** `LP_post > LP_pre` ⇒ the margin **grew** at the rebase.

Margin as a share of `float + maxWithdraw`: **96.589883 % before, 96.589883 % after** (6 dp) —
and exactly `1 − buckets/(float+mw)`, so the freezable share improved by the dilution of the
fixed buckets: `3.410122 % → 3.410118 %` of the LHS. **A rebase can only widen this margin.**

## 2. OBSERVED (M-437b) — the two ADDED legs do NOT co-rebase, and that is a property worth recording

`float` steps by `1,620,723,925,764 / 25,631,646,988,380,073 = 0.0063231 %` — the Lido daily
accrual (×365 = 2.308 %/yr, the same rate M-421/M-426 measured from the log census).
`maxWithdraw` steps by `2,191,818,479,264 / 31,403,507,021,164,707,426 = 6.98 × 10⁻⁸ = 0.0000070 %`
— **three orders of magnitude smaller**, i.e. **not** the rebase rate.

INFERRED (mechanism, not proven this tick): the Fusion PlasmaVault does not hold raw stETH for the
bulk of its assets — S92 already recorded an AM-side `stETH → wstETH` leg — so a stETH rebase does
not reprice its `totalAssets`; what moved `maxWithdraw` by 2.19e12 wei is the vault's own
management-fee/yield drift (S15/M-028 measured that drift as time-dependent).
Consequence for the freeze class: the margin's improvement at a rebase comes from the **fixed
buckets being diluted**, not from the AM leg. That is the benign direction, and it is now measured
rather than assumed.

## 3. NEW (M-438) — a second, independent prereg is frozen against the 2026-12-31T12:00:11Z event

```bash
RPC=https://eth.drpc.org python3 findings/harness/freeze-margin-rebase-step.py record
#   frozen -> findings/harness/freeze-margin-rebase-prereg.json
#   PRE block 26747262  pre_block_hash 0x2dfbe28a1f4a0a9ff51ee680a726286ba29359ede90538a040e9ddf86d1b75f1
#   float 25631646988380073  float_shares 20450118870131425  mw 31420303343759233782
#   am_shares 2844611436591447877984  lp 30374164731371699659  supply 26099860015917816652
#   rate 1163767342539272796  buckets 1071770259375914196  identity_residual 0
```

Frozen rule and its falsifiers (in the JSON):

- **(a) BUCKET_STEP** — any of the five buckets differs at the first post-rebase pin ⇒ the
  "buckets do not rebase" claim of §1 is refuted (it would let a rebase move the margin by the
  daily accrual).
- **(b) FLOAT_MISMATCH** — `balanceOf(treasury) != sharesOf_pre × post_pooled // post_shares` ⇒
  the exact rebasing-balance model fails.
- **(c) MARGIN_FELL** — `LP_post <= LP_pre` ⇒ a rebase can erode the margin after all.
- **(d) MW_STEP_OUT_OF_BAND** — the `maxWithdraw` step is negative or exceeds ±1 % of `mw`.

Check command (same event window as the S118 falsifier, **12:21:47Z .. 12:23:11Z on 2026-12-31**):

```bash
RPC=https://eth.drpc.org python3 findings/harness/freeze-margin-rebase-step.py check
```

## 4. OBSERVED — the tripwire and both clocks are unchanged (rule 102: every term executed)

```bash
RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check
RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 python3 findings/harness/lido-oracle-clock.py
```

- **M-439.** The armed S118 falsifier returned **FLAT_CONSISTENT** at check pin **26,747,256**:
  shares `1,775,983,051,750,197,739`, `idle` `2,225,970,955,420,390,693`, rate
  `1.253373985312944416`, fee `11,011,733,042,269,290` all **bit-identical** to frozen `pre_pin`
  26,746,657; identity residual **0**; model delta **0**; **zero** `TokenRebased`. The prereg JSON
  was **not** re-recorded (rule 98). 2,972..3,021 blocks to the due window.
- The second clock is **unchanged**: 30 events / 29 intervals, `d_report_ts` set = `[86400]`,
  `timeElapsed` set = `[86400]`, report time-of-day `12:00:11Z` on **30/30**, latency band
  `[1296, 1380]` s, last event 26,743,087 at latency 1,308 s, **next report 1798718411 =
  2026-12-31T12:00:11Z**, next on-chain window **2026-12-31T12:21:47Z .. 12:23:11Z**, oracle block
  window `[26,750,253, 26,750,261]` **inside** the frozen `[26,750,228, 26,750,277]` ⇒ OVERLAP.
- **Standing watch** (`env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s96`):
  `WATCH 0x198218c | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0
  emerg_not_owner=0`, all six sub-scripts `rc=0` (`pause rc=0` on the **first** try, 24 paused /
  52 not-paused of 76, 0 DISAGREE), `WIRING GREEN`, coverage byte-identical to s65..s95
  (stETH 1.035286x, weETH 1.000000x, USDC surplus 708.639481, USDT 898.585890).
- Corroborating observation: `float` is **identical** (`25,631,646,988,380,073`) at 26,743,087
  (post-rebase) and at 26,747,262 — 4,175 blocks — which is what the model requires when no rebase
  and no treasury transfer occurs in the span.

## 5. What this does and does not change

- **Does**: closes the last *dynamic* question on the freeze class — "can the daily rebase walk the
  margin down?" **No**, measured to the wei at a real event, and now frozen as a prediction for the
  next one. The margin is monotone-improving in the rebase direction.
- **Does not**: touch reachability. The freeze still needs the five subtracted buckets to grow by
  ~3.41 % of the LHS, and every writer of those buckets is a swap/transfer path proven
  `onlyRouter` + pause-gated with an empty swap book (S32, S113, M-009, M-022, M-099). The class
  stays **CLOSED** and the margin is **not** re-measured at head (S113's instruction: not before
  ~50k blocks).
- **NOT PAYABLE. S28 stands.**

## 6. Method (binding, extends the set to 110)

- **(109) A term denominated in a rebasing token must be tested AT a rebase event, not between
  rebases** — between events a rebasing balance and a constant are indistinguishable; the only
  cheap out-of-sample event is the last `TokenRebased`, and it is free (two `eth_call` pins).
- **(110) Prove a rebasing balance with the share identity, not with a proportion** —
  `sharesOf × post_pooled // post_shares` reproduced the post-rebase balance to **0 wei**, while a
  proportional `float × (1 + rate)` estimate would have been "close enough" and would not have
  distinguished a rebasing balance from a coincidentally-moved one. (Same family as rule 97.)
