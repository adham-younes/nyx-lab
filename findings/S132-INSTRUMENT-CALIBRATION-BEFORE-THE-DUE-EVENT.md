# S132 — The absence-detector is calibrated on both branches before the due event (M-467..M-469)

Tick **s105**, 2026-12-31T05:2xZ (sandbox clock). Stage `post_window_readonly`
(grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md` stands).
Read-only: `eth_call` / `eth_getLogs` / `eth_blockNumber` only. No fork, no tx, no gate.

## 0. Why this tick measured the instrument, not the target

Both armed falsifiers were run FIRST, as the brief requires (rule 107 — the falsifier is
called in wall clock), and both read **FLAT_CONSISTENT**. The wall clock at tick start was
**05:21:34Z**; the due window is **2026-12-31T12:21:47Z .. 12:23:11Z**. So flat is the
*correct* reading, not a null result: 2,081..2,130 blocks remained.

That leaves one live risk between now and the due tick: the verdict at 12:2xZ will be read
from a harness that has **never been shown to find a rebase it was not told about**, and
never shown to stay silent on a span where a balance step is a *flow*. An absence verdict
from an uncalibrated detector is not evidence. So this tick ran the detector on one span
that contains a known `TokenRebased` and one span that contains a known flow, and recorded
what each branch prints.

## 1. M-467 — OBSERVED: positive control, the locator finds the known rebase at 26,743,087

```
RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 \
  python3 -u findings/harness/steth-rebase-locate.py 26742500 26743700
```
raw: `findings/snapshots/s105-20261231T0522Z/locator-positive.txt` (rc=0)

```
[pin0] 26742500  rate=1253294732769912519  shares_vault=1796419700456140442  bal_vault=2251443348425784830  bal-shares*rate=1
[pin1] 26743700  rate=1253373985312944500  shares_vault=1796419700456140442  bal_vault=2251585719255398729  bal-shares*rate=1
--- TokenRebased census on stETH ---
events=1 in [26742500,26743700]
   block=26743087 ts_topic=1798632011 tx=0x0ddc621a0ce5e62db29dfa44f6ea7e5c317ecc59197b37204ecf8c56d1d206ba
   data_words=[86400, 7674867282416807741621202, 9618870739761117775196510, 7674121925939590714867782, 9618544782092353935219237, 53749699267417804012]
--- step table (OBSERVED) ---
 26742500->26743700: d_bal=142370829613899 d_shares=0 rebase_explains=142370829613898 residual=1
```

OBSERVED: the census returns **exactly one** event, at the block S117/M-416 dated
independently (26,743,087, tx `0x0ddc621a…1d206ba`), `timeElapsed` = 86,400, and the vault's
share count is **constant** across the span (d_shares = 0) while `d_bal` = **+142,370,829,613,899**
— the same wei figure M-416 recorded. `rebase_explains` reproduces it to **1 wei**.

**Calibration datum (new, and it matters at the due tick):** the confirmed branch prints
`residual = 1`, **not 0**. `bal = shares·rate // 1e18` at each pin, so a rate step on an
unchanged share count reproduces `d_bal` only up to the floor in the last digit. A 0-or-1 wei
residual on a rebase-explained step is therefore **CONFIRMED**; treating it as a broken model
would have thrown away a true positive at 12:2xZ.

## 2. M-468 — OBSERVED: negative control, a flow span stays silent and is labelled as a flow

```
RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 \
  python3 -u findings/harness/steth-rebase-locate.py 26744000 26745000
```
raw: `findings/snapshots/s105-20261231T0522Z/locator-negative.txt` (rc=0)

```
--- TokenRebased census on stETH ---
events=0 in [26744000,26745000]
--- step table (OBSERVED) ---
 26744000->26744300: d_bal=0 d_shares=0 rebase_explains=0 residual=0
 26744300->26744310: d_bal=44223585748351 d_shares=35283631435281 rebase_explains=0 residual=44223585748351
 26744310->26744470: d_bal=-25658987420756387 d_shares=-20471932337377984 rebase_explains=0 residual=-25658987420756387
 26744470->26745000: d_bal=0 d_shares=0 rebase_explains=0 residual=0
```

OBSERVED: this span contains the **26,744,468 outflow** (S118/M-422, the transient
pass-through redemption) and the **26,744,308 inflow**, and the detector reports
**events = 0** with both balance steps carrying a non-zero `d_shares` and `rebase_explains = 0`,
i.e. it names them as flow, not as rebase. Two properties are now measured rather than assumed:

- a rebase-free span with value movement does **not** produce a false `TokenRebased`;
- a share-moving step is **never** attributed to a rebase (`rebase_explains = 0` whenever
  `d_shares ≠ 0`), so a flow cannot masquerade as the event the falsifiers are waiting for.

## 3. M-469 — INFERRED: the due-tick verdict table is now sound in both directions

| reading at 12:2xZ | detector state | verdict the falsifiers may print |
|---|---|---|
| 0 events, `idle` bit-identical, `d_shares` 0 | calibrated silent (M-468) | `FLAT_CONSISTENT` — and after 12:23:11Z this becomes *evidence of absence*, because the detector is known to fire (M-467) |
| 1 event at ~26,750,2xx, `d_shares` 0, residual ≤ 1 wei | calibrated fire (M-467) | `CONFIRMED` if `Δidle == shares·Δrate` to ≤1 wei; `FALSIFIED` only if shares unchanged **and** `idle` bit-identical |
| 1 event with `d_shares ≠ 0` | flow-contaminated | `FLOW_OR_BROKEN` (rule 99) — never a pass |

INFERRED: with both branches exercised on real data this tick, a 12:2xZ absence read is a
measurement of the chain, not of the harness. HYPOTHESIS (unchanged from S117 §2, frozen in
`steth-rebase-prereg.json`, not re-recorded — rule 98): the ~26,750,2xx rebase raises `idle`
by `1,775,983,051,750,197,739 · Δrate` ≈ **+1.4024e14 wei** for a 2.0–3.5 %/yr step.

## 4. Alarm set, both falsifiers, second clock — all executed and green at s105

- **Falsifier 1** `steth-rebase-prereg.py check` — **FLAT_CONSISTENT** (18th flat read).
  check pin **26,748,143**: shares `1,775,983,051,750,197,739`, `idle` `2,225,970,955,420,390,693`,
  rate `1.253373985312944416`, fee `11,011,733,042,269,290` — all bit-identical to the frozen
  `pre_pin` 26,746,657 (hash `0x509921cb…`); identity residual 0; `X_obs` delta 0;
  **0 `TokenRebased`** in the window; due block 26,750,233, 2,090 blocks away. Prereg **not**
  re-recorded.
- **Falsifier 2** `freeze-margin-rebase-step.py check` — **FLAT_CONSISTENT** (18th flat read).
  check pin **26,748,144**: buckets bit-identical (`treasuryBucket` `711,770,259,375,914,196`,
  `buckets` `1,071,770,259,375,914,196`, `collatPF` 0, `collatRF` 0, `pubFee` `360,000,000,000,000,000`,
  `liqDeposits` 0), identity residual 0, 0 `TokenRebased`. Prereg **not** re-recorded.
- **Standing watch** at `0x19824f2`: `impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0
  pause_disagree=0 emerg_not_owner=0` — all six 0, all six sub-scripts rc=0, pause census
  rc=0 **first try** (76 rows / 76 AGREE / 24 paused / 52 not-paused), `WIRING GREEN`.
  Coverage 1.035286x (stETH) / 1.000000x (weETH) / 1.007650x (USDC) / 1.052683x (USDT);
  surplus **708.639481** USDC / **898.585890** USDT — byte-identical to s99..s104.
- **PARAM** `0x19824f2 | keys=75 drift=0 new=0`.
- **Fee** `11,011,733,042,269,290` (**17th** identical read) with `idle` bit-identical
  `2,225,970,955,420,390,693` ⇒ **no re-bisect**.
- **f\*** `929,154,941,704,276,248` wad (**92.915494 %**) vs live `1.101173 %` =
  **91.814321 pp below**; `bound < mw` at the live fee ⇒ liquidity binds, no alarm. The
  1e-6 pp move vs s104 is the `mw` term (idle unchanged).
- **Per-lane row** at 26,748,145 — modes identical to s99..s104: stETH liquidity-bound
  `X_obs 2,250,755,676,068,630,790` residual 0; USDC mw-payable `90,586,390,751`
  (idle `11,268,535,883` < mw); USDT mw-payable `17,203,968,517`; weETH `0/0/0`.
  (Per-lane lines quoted; the `# TABLE` row's USDC `X_obs` is not a measurement — rule 90.)
- **Second clock** MEASURED on completion (46 lines, rc=0): 30 events, `d_report_ts` `{86400}`,
  `12:00:11Z` on 30/30, latency band `[1296,1380]`, next oracle window
  **`[26,750,253, 26,750,261]`** inside the frozen `DUE_WINDOW [26,750,228, 26,750,277]`
  (overlap YES), 2,081..2,130 blocks from head 26,748,147, block time 12.0545 s/block.
- **Authority probe** not due (next s107, 3-tick cadence from s104); crawler not run.

## 5. Verdict

**NOT PAYABLE; S28 stands.** No new vulnerability is claimed by this tick: S132 measures the
detector, not the protocol, and it exists so that the 12:2xZ verdict is read from a calibrated
instrument. Nothing in the alarm set, the per-lane row or the second clock changed mode.

Raw: `findings/snapshots/s105-20261231T0522Z/` (param, fee, fstar, locator-positive,
locator-negative, clock, rc) + `findings/snapshots/watch-s105-20261231T0521Z/`.
