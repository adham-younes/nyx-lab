# S124 — which leg of the AM vault reprices at a Lido rebase: M-437b REVISED, and the AM leg is share-bound with a 0.30 %/yr fee drag

tick s97 · 2026-12-31T02:4xZ (sandbox clock) · post-window **READ-ONLY** · pins 26,741,004 /
26,743,086 / 26,743,087 / 26,747,353 · no transaction, no fork, no gate call

raw
- `findings/snapshots/s97-20261231T0242Z/am-rebase-legs.txt` (§1–§2, harness `am-rebase-legs.py`)
- `findings/snapshots/s97-20261231T0242Z/am-perblock-drift.txt` (§3)
- `findings/snapshots/s97-20261231T0242Z/am-drift-shape.txt` (§4)
- `findings/snapshots/s97-20261231T0242Z/am-net-drift-1000blk.txt` (§4)
- `findings/snapshots/s97-20261231T0242Z/am-mw-vs-convert.txt` (§1, three pins)
- `findings/snapshots/s97-20261231T0242Z/{watch,param,fee,fee-edge,per-lane}.txt` (§5)

harness new: `findings/harness/am-rebase-legs.py [event_block]`

## 0. Why this measurement existed

The armed falsifiers (S118/S123) are ~9.7 h from their window (due on chain
2026-12-31T12:21:47Z..12:23:11Z), so a 10th flat read would have produced nothing. S123/M-437b left
one statement as **INFERRED**: *"the Fusion PlasmaVault's bulk is not raw stETH, so a stETH rebase
does not reprice its totalAssets"*. Its only evidence was a step **ratio** (float +6.3231e-5 vs
`maxWithdraw` +6.98e-8). A ratio is not a decomposition, and the AM term is the only payable-class
term in scope, so this tick decomposed it.

## 1. OBSERVED (M-440) — the vault holds 0.1121 % raw stETH, 3 wei of wstETH, and `maxWithdraw == convertToAssets` at every pin tested

```bash
RPC=https://eth.drpc.org python3 findings/harness/am-rebase-legs.py 26743087
```

| quantity (block 26,743,086) | wei | note |
|---|---|---|
| `stETH.balanceOf(AM_VAULT)` | 2,251,443,348,425,784,830 | 2.2514 stETH |
| `wstETH.balanceOf(AM_VAULT)` | 3 | 3 wei — the wstETH leg is economically nil |
| `wstETH.stEthPerToken()` | 1,253,294,732,769,912,519 | steps at every rebase |
| `AM_VAULT.totalAssets()` | 2,006,989,455,770,443,510,659 | 2,006.99 stETH |
| `AM_VAULT.totalSupply()` | 181,798,330,841,053,547,714,453 | |
| treasury vault shares | 2,844,611,436,591,447,877,984 | 1.5647071254347732 % of supply |
| `AM_VAULT.maxWithdraw(TREASURY)` | 31,403,507,021,164,707,426 | |
| `AM_VAULT.convertToAssets(treasury shares)` | 31,403,507,021,164,707,426 | **identical** |

`maxWithdraw == convertToAssets` **exactly** (difference 0) at 26,741,004, 26,743,086 **and**
26,747,353 (`am-mw-vs-convert.txt`) ⇒ the in-scope AM term is **share-bound, not liquidity-capped**,
at every pin tested this tick. The raw stETH leg is **0.1121 %** of `totalAssets`; the bulk
(99.8879 %) sits in substrates that are not raw stETH.

## 2. OBSERVED (M-441) — the rebase is absorbed ONLY by the raw leg, and it passes through `totalAssets` into the AM term

Event (decoded independently of S123, same tx): `TokenRebased` at 26,743,087, tx `0x0ddc621a…d206ba`,
`report_ts=1798632011` = 2026-12-30T12:00:11Z, `timeElapsed=86400`,
`pre_shares=7674867282416807741621202`, `pre_pooled=9618870739761117775196510`,
`post_shares=7674121925939590714867782`, `post_pooled=9618544782092353935219237`.

```
rate_pre  = 1.253294732769912434
rate_post = 1.253373985312944416
rate delta (absolute) = 7.925254303198e-05
rel_step (relative)   = 6.323535953656e-05      <= what a raw stETH balance actually moves by
```

| quantity | step (wei) | relative |
|---|---|---|
| `stETH.balanceOf(AM_VAULT)` (raw leg) | **+142,370,829,613,899** | 6.323535953656e-05 |
| `wstETH.balanceOf(AM_VAULT)` | 0 | — (no transfer) |
| `wstETH.stEthPerToken()` | +79,252,543,031,981 | 6.323535953656e-05 |
| `AM_VAULT.totalAssets()` | **+140,078,513,329,099** | 6.979534094031e-08 |
| `AM_VAULT.totalSupply()` | 0 | — |
| treasury vault shares | 0 | — |
| `AM_VAULT.maxWithdraw(TREASURY)` | **+2,191,818,479,264** | 6.979534094032e-08 |
| `treasury stETH float` (control) | +1,620,723,925,764 | 6.323535953655e-05 |

Three exact relations, each checkable from the raw file:

1. **the raw leg rebases fully**: `142,370,829,613,899 = rel_step x 2,251,443,348,425,784,830`
   (the balance steps by exactly the protocol's relative rate — rule 110's identity applied to the
   vault's own balance, not to a proportion).
2. **`totalAssets` moves by the raw leg minus the per-block drag**: `140,078,513,329,099 =
   142,370,829,613,899 - 2,292,316,284,800`; the drag `2,292,316,284,800` is the per-block fee of §3
   to within **1,212,752,432 wei** (UNKNOWN residue, 6e-13 of `totalAssets`, immaterial).
3. **the AM term is `totalAssets` x the treasury's share**: `maxWithdraw` step
   `2,191,818,479,264` vs `floor(0.015647071254347732 x 140,078,513,329,099) = 2,191,818,479,263`,
   residual **1 wei** (floor), and `maxWithdraw` step == `convertToAssets` step exactly.

## 3. OBSERVED (M-442) — a constant per-block fee drag of 2,291,103,532,368 wei (= 0.30003 %/yr), not specific to the rebase

```bash
RPC=https://eth.drpc.org   # am-perblock-drift.txt
```

Seven consecutive **non-rebase** blocks 26,743,089..26,743,095: `totalAssets` falls
`-2,291,103,532,368, -2,291,103,532,368, -2,291,103,532,368, -2,291,103,532,368, -2,291,103,532,369,
-2,291,103,532,368, -2,291,103,532,368` and the treasury's `convertToAssets` falls by the same
amount; `totalSupply` and the treasury's share count are constant.

INFERRED (rate, not identity): `2,291,103,532,368 / 2,006,989,455,770,443,510,659 = 1.1415623e-09`
per block; at 12 s/block (2,628,000 blocks/yr) that is **0.3000258 %/yr** — a 30 bp management fee.
The vault exposes **no** fee getter (`managementFee()/performanceFee()/feeRecipient()` absent, S91), so
the *identity* of the drag stays INFERRED; the *magnitude and its constancy* are OBSERVED.

## 4. OBSERVED (M-443) — the AM leg's dominant writers are DISCRETE vault events, not the rebase (a rate over an interval that contains an event is not a rate)

A naive 1,000-block drift (26,743,088 → 26,744,088) gave `+1,243,735,392,767,226` wei/block, which
would be ~163 %/yr of yield — impossible. Sampling the shape (11 pins, `am-drift-shape.txt`) shows the
interval contains **one discrete event**, and the smooth part is negative:

- at 26,743,188: `totalAssets` `+1,245,812,421,295,237,607` and `totalSupply`
  `+1,503,814,199,106,323,620` in the same step (a deposit of ~1.5 vault shares);
- after it, `totalAssets` falls **-231,545,122,879,850 per 100 blocks** (= -2.3155e12/block) on five
  consecutive 100-block samples, and **-229,252,596,910,743 per 100 blocks** on three others — the
  same order as §3's fee, sampled at 100-block granularity.
- between 26,741,004 and 26,743,086 `totalAssets` falls `-648,292,421,744,960,279` (0.6483 stETH)
  with `totalSupply` **unchanged**, and the AM term falls with it
  (`31,413,650,898,881,404,471 → 31,403,507,021,164,707,426`, `-10,143,877,716,697,045`).

⇒ the AM term is not a smooth function of time: it is `totalAssets x share` and `totalAssets` moves by
(a) deposits/withdrawals, (b) a ~0.30 %/yr continuous fee, (c) discrete losses/payments out of the
vault. **The rebase is one of the smallest of these writers**, and it is a *positive* one.

UNKNOWN (recorded, not resolved): the event's own share invariant
`post_shares == pre_shares + sharesMintedAsFees` **fails** by `-799,106,176,484,444,557,432` shares.
The decode is nevertheless validated independently (rule 103): `rate_pre` computed from the treasury
float equals `rate_pre` from the log to 16 digits, `sharesOf_pre x post_pooled // post_shares ==
float_post` with residual **0 wei**, and `rate_post = 1.253373985312944416` is Lido's live share rate.
The extra share change is not needed by any arithmetic here and does not affect §2.

## 5. Alarm set — every term executed (rule 102), all green

```bash
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s97
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-threshold.py
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26747352
```

- `WATCH 0x19821dc | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0
  emerg_not_owner=0`, six sub-scripts `rc=0`, `pause rc=0` first try (24 paused / 52 not-paused of
  76), `WIRING GREEN`; coverage byte-identical to s65..s96 (stETH 1.035286x, weETH 1.000000x, USDC
  surplus 708.639481 / USDT 898.585890).
- `PARAM 0x19821da | keys=75 drift=0 new=0`.
- fee `11,011,733,042,269,290` (**9th** identical read), idle `2,225,970,955,420,390,693`
  bit-identical, bound `2,250,755,676,068,630,790` ⇒ no re-bisect.
- fee-edge `f* = 929,155,006,403,174,474` wad (**92.915501 %**) vs live `1.101173 %` = **91.814327 pp**
  below ⇒ alarm not tripped (the move vs s96 is the `mw` term only).
- per-lane at pin 26,747,352, **modes identical to s89..s96**: stETH liquidity-bound
  `X_obs = 2,250,755,676,068,630,790` residual **0**; USDC mw-payable `90,586,666,612`; USDT
  mw-payable `17,204,020,897`; weETH `0/0/0`. (Per-lane lines only — never the `# TABLE` row, S116 §4.)
- authority probe **not due until s98**; role 902 membership is UNKNOWN as of s97 (last read s95,
  unchanged from S112).

## 6. What this does to the only payable class — M-437b REVISED, conclusion unchanged

M-437b said "a stETH rebase does **not** reprice its totalAssets". **Revised:** it *does*, by exactly
the vault's raw stETH leg (0.1121 % of assets), minus the per-block fee:

    d(maxWithdraw)/rebase = rel x raw_leg x treasury_share = 2,191,818,479,264 wei  (measured)

so the AM leg of the freeze margin grows **2.19e12 wei/day** at a rebase — `1.4e-7` of the margin
(`3.037e19` wei) and 6.4e-2 of the fee drag it pays in the same 7,200 blocks. The **direction and the
conclusion of S123 stand**: the rebase cannot erode the margin, because the buckets (1.0718e18) do not
rebase while 99.89 % of the AM term does not either. Nothing here is a value discrepancy an attacker
can move: every writer identified in §4 is the third-party vault's own accounting, outside the 11
in-scope addresses, and every one of them moves the margin in the *safe* direction or is priced in.

**NOT PAYABLE; S28 stands.** The freeze class stays CLOSED (S32 + S113 + S123 + this).

## 7. METHOD (binding, extends the set to 113)

(**111**) **a rate computed over an interval that contains a discrete event is not a rate** — the
1,000-block drift implied 163 %/yr because it spanned a 1.5-share deposit; sample the shape (≥10 pins)
before dividing, and report the discrete step and the smooth part separately (extends 105).
(**112**) **an absolute rate delta is not a relative step** — the rebase's absolute rate change
(`7.925e-05`) and its relative step (`6.3235e-05`) differ by `rate_pre` (1.2533); dividing a wei step
by the wrong one inflates the implied exposure by exactly 1.2533x. This tick's first run did that and
printed `B_implied = 0.0347 stETH` for a leg of 2.2514 stETH; the corrected division reproduced the
leg. **Check a derived exposure against a directly readable balance before believing it.**
(**113**) **`maxWithdraw == convertToAssets` at one pin does not make an AM term share-bound** — test
≥3 pins (it held at 3 here), and remember that a share-bound term inherits *every* discrete event of
the third-party vault (deposits, losses, fee drag), so a rebase is neither the only nor the largest
writer of the AM leg.

## 8. Next (s98)

1. **The two armed falsifiers, called in wall clock (rule 107).** Window
   `2026-12-31T12:21:47Z..12:23:11Z`; before it, absence is `FLAT_CONSISTENT`, not "late":
   `RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check` and
   `RPC=https://eth.drpc.org python3 findings/harness/freeze-margin-rebase-step.py check`.
   Do not re-record either prereg (rule 98). If the wall window closes with no event, run
   `RPC=https://rpc.mevblocker.io CHUNK=9000 python3 findings/harness/steth-rebase-locate.py 26743087 <head>`
   **before** any "late" language.
2. **Authority probe (due s98)**: `RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py`
   — alarm if role 902 membership, the setter EOA, or the 9-of-28 gated map moves; crawler only on a change.
3. Optional, cheap, still unmeasured: the §3 fee drag on the other three AM vaults
   (`am-vault-fee-family.py` pins) — if the same 30 bp/block drag appears there, the "AM leg shrinks
   between rebases" statement generalises; if not, it is vault-specific.
