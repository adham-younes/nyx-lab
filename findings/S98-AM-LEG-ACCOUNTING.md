# S98 — IPOR's own accounting of the AM leg, and the redeem ceiling it implies

Tick `s71`, 2026-12-30T00:0xZ (sandbox clock). Stage `post_window_readonly` (grant expired 2026-12-25T04:45Z).
Read-only: `eth_call` / `eth_getBlockByNumber` only. **No transaction, no fork, no gate operation.**
Pin: **block 26,739,438** (`0x19802ee`), RPC `https://eth.drpc.org`.
Harness: `findings/harness/am-leg-accounting.py`, `findings/harness/withdraw-fee-and-wall-history.py`.
Raw: `findings/snapshots/s71-20261230T0002Z/{am-leg-accounting.raw,fee-wall-history.raw,treasury-impl-sourcify.json,src/AmmTreasuryBaseV2.sol}`.

Per-tick watch (one command, `env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s71`):

```
WATCH 0x19802da | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Coverage byte-identical to s65–s70 (stETH 1.035293x, weETH 1.000000x, USDC surplus 708.639481, USDT 898.585890).

## M-355 (OBSERVED) — the exchange rate is IPOR's AM accounting, reproduced to the wei on all five pools

`AmmLib.getAccruedBalance` values the AM position at `IERC4626(am).maxWithdraw(ammTreasury)` (not
`convertToAssets`), and `AmmLib.getExchangeRate` returns `division((accruedLiquidityPool − soap)·1e18, ipTokenSupply)`
with `division = (x + y/2)/y` (S96/M-346). Recomputed from raw components at one pin and compared with the deployed
lens `router.getIpTokenExchangeRate(asset)`:

| pool | accrued LP balance (wad) | ipToken supply | rate recomputed | rate lens | delta |
|---|---|---|---|---|---|
| USDC | 92,623,267,269,726,717,683,080 | 70,196.480103912275467038 | 1319485921980930284 | 1319485921980930284 | **0** |
| USDT | 17,056,044,329,555,879,086,551 | 12,839.637170776289259984 | 1328389899395004810 | 1328389899395004810 | **0** |
| DAI | 7,828,062,675,294,214,766,776 | 5,755.286950307719232436 | 1360151586338483082 | 1360151586338483082 | **0** |
| stETH | 30,367,567,217,859,978,259 | 26.099860015917816652 | 1163514562888052533 | 1163514562888052533 | **0** |

- OBSERVED: `getSoapIndicators()` SOAP amounts are **0** on all four storages at this pin (only the two timestamps are
  non-zero), so `soap` contributes nothing to any rate quoted here.
- OBSERVED: `maxWithdraw(treasury) == convertToAssets(balanceOf(treasury))` — gap **0 wei** — on USDC, USDT, DAI and
  stETH. That is S24/**M-074** re-derived **34,372 blocks later**, on four pools instead of three, and it is the same
  statement as S97/M-354 read from the pool side instead of the vault side.
- INFERRED: the ipToken price IPOR quotes *is* `maxWithdraw`-valued NAV; there is no second, hidden valuation path.

## M-355b (OBSERVED + source) — `AmmTreasuryBaseV2.getLiquidityPoolBalance()` decomposition, residual 0 at three pins

The BaseV1 pools do not go through `AmmLib.getAccruedBalance`; they read `IAmmTreasuryBaseV2.getLiquidityPoolBalance()`.
The treasury implementation was resolved (`EIP-1967` slot → `0x30ae182cc30d312dd4f2824c635b8dc5f805153c`) and its source
pulled from Sourcify (`match`, matchId **55976093**, 37 sources). The deployed function is:

```solidity
return (convertToWad(asset.balanceOf(address(this))) + convertToWad(IERC4626(am).maxWithdraw(address(this)))
        - balance.totalCollateralPayFixed - balance.totalCollateralReceiveFixed
        - balance.iporPublicationFee - balance.treasury - balance.totalLiquidationDepositBalance).toUint256();
```

Measured at pins 26,733,967 / 26,736,000 / 26,739,438, residual **0** every time:

| pin | getLiquidityPoolBalance | float | maxWithdraw | cpf | crf | pubFee | treasury | liqDeposit |
|---|---|---|---|---|---|---|---|---|
| 26,739,438 | 30,367,567,217,859,978,259 | 25,630,026,264,454,309 | 31,413,707,450,971,438,146 | 0 | 0 | 360,000,000,000,000,000 | 711,770,259,375,914,196 | 0 |

- OBSERVED: the LP balance is `float + AM − (0.36 stETH publication fee + 0.71177 stETH DAO treasury bucket)`, i.e. the
  pool's own asset leg is `31.4137 − 1.0718 = 30.3676 stETH`, and **all** of the DAO's 1.0718 stETH is *inside* the AM
  vault and the float, not parked somewhere else.
- METHOD NOTE (my own instrument, caught before publishing): the legacy storage returns a **4-word**
  `AmmTypes.AmmBalancesMemory (cpf, crf, liquidityPool, vault)` while the BaseV1 storage returns a **5-word**
  `AmmTypesBaseV1.Balance (cpf, crf, iporPublicationFee, treasury, totalLiquidationDepositBalance)`. My first pass
  labelled words 2–3 of the BaseV1 struct as `liquidityPool`/`vault`; the arithmetic still closed, which is exactly how a
  wrong label survives. Decode by build, not by struct name.

## M-356 (OBSERVED) — the stETH exit wall's fee is an operator-set parameter, and it MOVED twice in ~18 h

S94/M-339 proved the wall is the withdraw fee: `bound = ceil(idle·1e18/(1e18 − fee))`. This tick the fee is **not** the
s67 value:

| block | `getWithdrawFee()` | % | setter tx |
|---|---|---|---|
| ≤ 26,737,208 | 10,922,260,129,361,450 | 1.092226012936145 % | — (the value S94/M-339 pinned) |
| 26,737,209 (ts 1798562243) | 10,622,476,769,222,220 | 1.062247676922222 % | `0xeff9137a…19c4206`, from `0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6`, selector `0xdaf635de` = `updateWithdrawFee(uint256)`, arg = the new fee |
| 26,738,994 (ts 1798583843) | 10,410,065,415,962,150 | 1.041006541596215 % | `0xadcf6009…c652297`, same sender, same selector, arg = the new fee |

- OBSERVED: both change blocks contain exactly one transaction to `WithdrawManager 0xad88f84c…`, its calldata is
  `0xdaf635de` followed by the new fee, and the new value is readable in the next block. The value is piecewise constant
  between the two blocks (sampled every 200 blocks) — not a per-block decay.
- OBSERVED: the S94/M-339 identity survives the parameter change **wei-exactly at the new fee**:
  `ceil(idle/(1−fee)) = 2,275,127,575,314,467,793` = the measured width-1 bound (`withdraw(bound)` OK,
  `withdraw(bound+1)` REVERT), with `idle = 2,251,443,348,425,784,830` and `fee = 10,410,065,415,962,150` → residual **0**.
- INFERRED: the exit wall is being **lowered on purpose by the vault's operator** (`0x6d3be3f8…`), not by IPOR. Every
  "ceiling = x % of supply" figure in S89–S97 is therefore a snapshot of a number a third party is actively editing.
  The wall still exists (`bound/maxWithdraw = 0.072425`), it is just moving.

## M-357 (OBSERVED) — the USDC vault's instant liquidity is time-varying, not a parameter (M-343 is a snapshot)

`withdraw(maxWithdraw(treasury))` from the treasury, at sampled pins in the same 5,471-block window:

| block | maxWithdraw | idle | withdraw(maxWithdraw) |
|---|---|---|---|
| 26,733,767 (the s68/M-343 pin) | 90,576,711,768 | 11,267,220,682 | **REVERT** `ERC20: transfer amount exceeds balance` |
| 26,733,800 | 90,576,700,391 | 11,267,220,682 | **REVERT** |
| 26,733,900 | 90,577,723,179 | 11,267,390,085 | **OK** |
| 26,733,967 … 26,738,100 | ≈90,576,6xx,xxx | 11,267,390,085 | **OK** |
| 26,738,700 / 26,739,300 | ≈90,580,5xx,xxx | 11,267,334,902 | **REVERT** |
| 26,739,438 | 90,581,698,657 | 11,267,850,294 | **OK** |

- OBSERVED (reproduction of M-343 at its own pin): `withdraw(11,267,228,930)` OK and `withdraw(11,267,228,931)` REVERT at
  26,733,767 — M-343's bound is exact **there**. At 26,733,900 the same vault pays the whole 90,577.72 NAV.
- OBSERVED: the flip is not driven by idle (a +169,403 wei idle move unlocked ~79,310 USDC of market liquidity), so the
  binding term is the third-party market liquidity the fuses pull from, and it oscillates within ~5,000 blocks.
- INFERRED: "USDC instant-withdraw bound = idle + 8,248 wei" (S95/M-343) is a **snapshot of market liquidity**, not a
  vault property; quoting it as the USDC exit wall today would be wrong by a factor of ~8.

## M-358 (OBSERVED) — the DAI vault's instant-withdraw bound, measured for the first time

S95/M-343 left the DAI vault bound `UNMEASURED`. Width-1 bisection (73 steps, `steps > log2(hi−lo)`), pin 26,739,438:

| vault | maxWithdraw(treasury) | idle | measured bound | first reverting | bound/maxWithdraw |
|---|---|---|---|---|---|
| DAI `0x20e934c7…` | 6,214,564,115,155,890,298,835 | 1,075,031,521,067,770,857,853 | **2,634,863,864,096,944,682,594** | …595 | **0.423982** |

## M-359 (OBSERVED) — the redeem ceiling of each in-scope pool at this pin

`_redeem` rebalances before paying: `R(op) = vault − (float + vault − op)·(1 − ratio)`, and the treasury forwards
`withdrawFromAssetManagementInternal(R)` to the AM vault. The largest `op` whose `R` stays inside the measured AM bound,
then verified through the treasury's own forwarder **from the router address** (`eth_call`, read-only):

| pool | ratio | float + AM (wad) | AM bound | largest redeem op | LP balance | op / LP | observation at the ceiling |
|---|---|---|---|---|---|---|---|
| USDC | 5 % | 93,331,906,750,000,000,000,000 | = maxWithdraw | **93,331,906,750,999,999,999,999** (gate-bound) | 92,623,267,269,726,717,683,080 | 1.007651 | forwarder OK |
| USDT | 5 % | 17,954,630,220,000,000,000,000 | = maxWithdraw | **17,954,630,219,999,999,999,999** (gate-bound) | 17,056,044,329,555,879,086,551 | 1.052684 | forwarder OK |
| DAI | 5 % | 7,828,157,549,222,288,991,777 | 2,634,863,864,096,944,682,594 | **4,060,052,021,791,819,922,049** | 7,828,062,675,294,214,766,776 | 0.518653 | OK; +1 unit → REVERT `Dai/insufficient-balance` |
| stETH | 0.1 % | 31,439,337,477,235,892,455 | 2,275,127,575,314,467,793 | **2,271,589,853,955,641,851** | 30,367,567,217,859,978,259 | 0.074803 | OK; +1 stETH → REVERT `BALANCE_EXCEEDED` |

- OBSERVED: at this pin USDC and USDT LP exits are **open to the whole float+AM** (the `float+vault > op` gate is the
  binding term, and the vault pays its full position); DAI is capped at **51.87 %** of the pool and stETH at **7.48 %**.
- OBSERVED: the failing step is the treasury's own `withdrawFromAssetManagementInternal(R)` (called `from = router`, the
  only authorised caller), not a harness artefact — the stETH leg reverts with Lido's `BALANCE_EXCEEDED`, the DAI leg
  with `Dai/insufficient-balance`.
- INFERRED: the LP exit ceiling is `min(gate, AM market liquidity)` per pool; it is a third-party quantity in all four
  cases and it changes block by block (M-357). Still **not payable** — no unit is mispriced, no value is lost, and the
  redeemer receives fair value whenever the call succeeds (S28 §4, S25/M-081..M-086 unchanged).

## Method rules added (binding)

- **52.** A getter whose value is written by a third party's transaction is a **snapshot, not a parameter** — date it,
  name the setter and the selector, and re-read it before quoting any percentage derived from it (the stETH withdraw fee
  moved twice in 18 h, M-356).
- **53.** Before calling a number "changed", reproduce it **at its own pin**: M-343's USDC bound is exact at 26,733,767
  and gone at 26,739,438 — the change is real only because both ends were measured (M-357).
- **54.** The same struct *name* has different layouts across builds — decode by build, not by name (`AmmBalancesMemory`
  4 words legacy vs `AmmTypesBaseV1.Balance` 5 words BaseV1); an identity that still closes with mislabelled fields is
  the dangerous case (M-355b).

## Verdict

**No payable candidate. S28 verdict unchanged.** The tick closes the queued item (3)(a) (IPOR's own accounting of the AM
leg at a current pin) with a wei-exact identity, closes the DAI vault bound left `UNMEASURED` by S95, and corrects two
model assumptions: the stETH wall's fee is actively managed downward by a third party, and the legacy vaults' instant
liquidity oscillates rather than sitting at a fixed bound.
