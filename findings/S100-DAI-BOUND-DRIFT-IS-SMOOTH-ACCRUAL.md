# S100 — the DAI instant-withdraw bound drifts by smooth accrual (dated), and the falling NAV is exactly the management fee

Tick `s73`, 2026-12-30T00:4xZ (sandbox clock). Stage `post_window_readonly` (grant expired 2026-12-25T04:45Z).
Read-only: `eth_call` / `eth_blockNumber` only. **No transaction, no fork, no gate operation.**
Pins: 26,737,600 / 26,738,000 / 26,738,400 / 26,738,800 / 26,739,200 / 26,739,610 (head), RPC `https://eth.drpc.org`.
Harness: `findings/harness/bound-drift-dating.py` (new — vault-agnostic sample + block-crossing dating).
Raw: `findings/snapshots/s73-20261230T0042Z/dai-bound-sample.raw`.

Per-tick watch (one command, `env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s73`):

```
WATCH 0x1980399 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Coverage byte-identical to s65–s72 (stETH 1.035293x, weETH 1.000000x, USDC surplus 708.639481, USDT 898.585890).
`pycryptodome` installed first (eleventh tick in a row). Per-tick fee read: `getWithdrawFee()` =
**10,410,065,415,962,150** (unchanged since M-356), stETH `idle` = **2,251,443,348,425,784,830** (bit-identical),
`ceil(idle/(1−fee))` = 2,275,127,575,314,467,793 = M-361's value ⇒ fee did not move, no re-bisect needed.

## M-363 (OBSERVED) — the DAI bound is monotone and near-linear: +2,339,505.8 wei/block over 2,010 blocks

`bound-drift-dating.py sample DAI` measures the instant-withdraw bound (width-1 bisection of
`withdraw(amt,treasury,treasury)` from=treasury) at six pins. `idle` is **bit-identical at every pin**
(1,075,031,521,067,770,857,853), so the entire drift is market-side.

| pin | `maxWithdraw` | bound | Δbound | wei/block | bound/maxWithdraw |
|---|---|---|---|---|---|
| 26,737,600 | 6,214,607,988,601,691,449,844 | 2,634,863,864,092,645,476,517 | – | – | 0.423979094 |
| 26,738,000 | 6,214,598,362,460,213,784,906 | 2,634,863,864,093,588,867,839 | 943,391,322 | 2,358,478.3 | 0.423979751 |
| 26,738,400 | 6,214,588,830,924,549,168,272 | 2,634,863,864,094,522,923,478 | 934,055,639 | 2,335,139.1 | 0.423980401 |
| 26,738,800 | 6,214,579,299,388,884,551,638 | 2,634,863,864,095,456,915,388 | 933,991,910 | 2,334,979.8 | 0.423981051 |
| 26,739,200 | 6,214,569,791,504,673,197,079 | 2,634,863,864,096,388,526,233 | 931,610,845 | 2,329,027.1 | 0.423981700 |
| 26,739,610 | 6,214,559,999,803,022,697,609 | 2,634,863,864,097,347,883,173 | 959,356,940 | 2,339,895.0 | 0.423982368 |

- OBSERVED: total drift **+4,702,406,656 wei over 2,010 blocks = 2,339,505.8 wei/block**, every interval
  positive and within ±1 % of the mean ⇒ monotone, effectively constant rate. This is the opposite shape to
  the USDC pay/no-pay flip (M-362): a continuous slope, not a step.
- OBSERVED: `maxWithdraw` *falls* over the same window (−47,988,798,668,752,235 wei ⇒ −23,875,024,213,309.6
  wei/block) while the bound *rises*, so `bound/maxWithdraw` drifts up from 0.423979094 to 0.423982368
  (+3.274e−6). M-360's "ratio unchanged to 6 dp" holds over 72 blocks but not over 2,010.

## M-364 (OBSERVED) — the drift is dated by a block-crossing test, and it is NOT a discrete event

Fixed-threshold block bisection: pick `T = 2,634,863,864,095,000,000,000` (strictly inside the window), bisect
on **block number** in [26,737,600, 26,739,610] for the first block where `withdraw(T)` succeeds
(`bound-drift-dating.py cross DAI`). The constant-rate model (2,339,505.8 wei/block, from the two endpoint
bounds) predicts the crossing at **26,738,606.4**.

```
lo 26737600: pay=False   hi 26739610: pay=True
CROSSING: last block not-payable = 26738604; first payable = 26738605 (T=2634863864095000000000)
```

- OBSERVED: measured first-payable block **26,738,605** vs model **26,738,606.4** — agreement to **~1.4 blocks**
  over a 2,010-block window (the width-1 bisection quantises to one block; per-block rate jitter is ±1 %).
- INFERRED: the crossing lands where a linear-accrual model predicts, so the DAI bound grows by *smooth
  per-block accrual*, not by a one-block operator transaction. This closes the queued item (a): there is **no
  USDC-style flip to date** on the DAI vault; the drift is interest accruing inside the third-party market(s)
  behind the DAI fuses. Cause labelled INFERRED (a single vault read cannot name the market; the shape is the
  evidence).

## M-365 (OBSERVED, wei-exact) — the falling `maxWithdraw` is exactly the linear management fee; gross is bit-flat

At the two endpoint pins: `totalSupply` and `balanceOf(treasury)` are **bit-identical**
(580,714,290,357,012,329,398,735 and 560,869,389,138,576,387,368,862), so `maxWithdraw = bal·totalAssets/totalSupply`
is driven only by `totalAssets`.

| term | pin 26,737,600 | pin 26,739,610 | Δ over 2,010 blocks |
|---|---|---|---|
| `totalAssets()` (net) | 6,434,495,691,573,893,061,808 | 6,434,446,004,816,684,201,937 | **−49,686,757,208,859,871** |
| `getUnrealizedManagementFee()` | 1,029,096,246,892,620,614 | 1,078,783,004,101,480,485 | **+49,686,757,208,859,871** |
| gross (= net + fee) | 6,435,524,787,820,785,682,422 | 6,435,524,787,820,785,682,422 | **0** |

- OBSERVED: `maxWithdraw` reproduced from `bal·totalAssets/totalSupply` equals the measured value at **both**
  pins (6,214,607,988,601,691,449,844 and 6,214,559,999,803,022,697,609) — residual 0 — confirming the
  denominator is bit-stable and the decline is the numerator.
- OBSERVED: Δ(net `totalAssets`) = **−49,686,757,208,859,871** and Δ(`getUnrealizedManagementFee`) =
  **+49,686,757,208,859,871** — equal and opposite to the wei, so gross (net + fee) is **unchanged** over the
  window. The vault's falling NAV-per-share is **entirely the accruing management fee**, at ~2.472e13 wei/block;
  the underlying gross position is flat while its *distribution* between instant and non-instant legs shifts
  (instant liquidity rose 4.70e9 wei with gross flat ⇒ a non-instant market leg fell by the same amount).
- INFERRED: this is why the bound rises while `maxWithdraw` falls. It is not a loss and not an extractable
  discrepancy — net assets, gross assets and the fee reconcile to the wei. No payability change.

## Verdict

Unchanged: **NOT PAYABLE.** S28 verdict stands. The DAI leg's instant-liquidity drift is now fully
characterised — smooth accrual at ~2.34e6 wei/block (M-363), dated by a block-crossing test to the model's
predicted block ±1.4 (M-364), and the falling NAV is the linear management fee to the wei (M-365). No
USDC-style discrete flip exists on DAI. Every quantity is wei-exact; nothing here moves fair value on a
successful withdrawal (S28 §4, S25/M-081..M-086 unchanged).
