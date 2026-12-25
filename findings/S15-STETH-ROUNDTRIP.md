# S15 — stETH pool provide/redeem round-trip (s2r), rebalance-threshold behaviour, and the vault-fee drift trap (M-028)

Tick: 2026-12-25T01:3xZ · read-only (`eth_call` view reads + a local `anvil` fork; **no mainnet transaction**)
Surface: the only in-scope pool with BOTH a live treasury float (`0.025622` stETH) and a live Asset-Management
position, whose provide/redeem round-trip had never been measured with an independent holder (S3 covered weETH).
Harness: `findings/harness/steth-roundtrip-probe.sh`
Raw:     `findings/snapshots/20261225T0130Z/steth-roundtrip.raw` (+ `S15_{provide,redeem}_*.json` receipts)
Fork pin: **block 26,704,076** on `https://ethereum-rpc.publicnode.com`, fresh `cast wallet new` key (M-027).

## 0. Deployed-era source (OBSERVED, Sourcify `match`, solc 0.8.26)

`AmmPoolsServiceStEth` `0xcd96ba8995e6e0146df363b80e6f1f2b93fbebbc` (router delegatecalls it, so `address(this)`
is the router) and the shared `AmmPoolsServiceBaseV1`, plus `AmmTreasuryBaseV2` `0x30ae182c…` and `AmmLib`:

```
provideLiquidityStEth(beneficiary, amt):                     redeemFromAmmPoolStEth(beneficiary, ipAmt):
  LP0   = treasury.getLiquidityPoolBalance()                   LP0  = treasury.getLiquidityPoolBalance()
  rate  = LP0 * 1e18 / ipToken.totalSupply()   <-- BEFORE     rate = LP0 * 1e18 / supply   <-- current
  require LP0 + wadAmt <= cap                                 wadAsset = floor(ipAmt*rate/1e18)
  stETH.safeTransferFrom(msg.sender, treasury, amt)           amount   = floor(wadAsset*(1e18-redeemFeeRate)/1e18)
  mint  = floor(wadAmt * 1e18 / rate)          <-- BEFORE     _rebalanceIfNeededBeforeRedeem(wadAmountToRedeem)
  _rebalanceIfNeededAfterProvideLiquidity(...)                ipToken.burn(msg.sender, ipAmt)
    if wadAmt >= autoRebalanceThreshold (1e18) and             treasury --safeTransferFrom--> beneficiary (amount)
    rebalanceAmount>0: treasury.depositToAssetManagementInternal(...)
```

And `AmmTreasuryBaseV2.getLiquidityPoolBalance()`:

```
= asset.balanceOf(treasury) + AM.maxWithdraw(treasury) - totalCollateralPayFixed - totalCollateralReceiveFixed
  - iporPublicationFee - treasury - totalLiquidationDepositBalance        (IporTypes cast .toUint256(), can freeze)
```

Two consequences that set up the measurement: (1) **mint is computed before the rebalance**, so whether the
1-stETH rebalance fires cannot affect the mint for that call; (2) `getLiquidityPoolBalance()` reads the live
`AM.maxWithdraw(treasury)`, so any change in the AM vault's valuation between blocks moves the stETH pool rate.

## 1. M-028 — `AM.maxWithdraw` (hence `getLiquidityPoolBalance`) is TIME-DEPENDENT; per-block forks have a vault-fee floor (OBSERVED)

Two empty `evm_mine` steps at the fork pin, no transactions:

| block | AM.maxWithdraw(treasury) | getLiquidityPoolBalance |
|---|---|---|
| t0 | 31,380,946,162,829,894,830 | 30,334,797,917,346,981,809 |
| t0+1 | 31,380,946,159,844,630,998 | 30,334,797,914,361,717,977 |
| t0+2 | 31,380,946,156,859,367,166 | 30,334,797,911,376,454,145 |

Δ = **−2,985,263,832 wei exactly, every block** (≈ −2.985e-9 stETH/s). The out-of-scope ERC-4626 vault
`0xB8a451107A9f87FDe481D4D686247D6e43Ed715e` charges a continuous management fee, and `getLiquidityPoolBalance`
inherits it. **This is a METHOD trap, not an IPOR bug:** every mined fork block advances `block.timestamp`, so any
"wei-level leak" smaller than ~3e9 wei/block is the vault fee, not the pool's arithmetic. The AM vault is **not one
of the 11 in-scope addresses**, so its fee is expected and non-reportable. All deltas below are compared to this
control.

## 2. Round-trip with an independent holder: −0.5% fee, no leak (OBSERVED, fork)

Fresh key seeded with 30 stETH from the Curve stETH/ETH pool (a real holder, not the treasury), approval to the
router, then provide → redeem-all. Snapshot/revert between cases so every case starts from the identical state.

| case | provide | ipTokens minted | rate pre (LP/supply) | treasury stETH Δ | AM maxWithdraw Δ | redeem out | net vs principal | fee floor (−0.5%) | excess vs fee |
|---|---|---|---|---|---|---|---|---|---|
| A (under) | 0.999 | 859,533,010,064,635,827 | 1.162259027170100837 | +998,999,999,999,999,999 | −2,985,263,832 | 994,004,999,905,298,194 | −4,995,000,094,701,806 | −4,995,000,000,000,000 | **−94,701,806** |
| B (over) | 1.001 | 861,253,796,871,572,035 | 1.162259027170100837 | +6,785,554,274,765,930 | +994,214,443,430,893,027 | 995,994,999,924,069,637 | −5,005,000,075,930,363 | −5,005,000,000,000,000 | **−75,930,363** |
| B2 (at) | 1.000 | 860,393,403,468,103,931 | 1.162259027170100837 | +6,784,554,274,765,931 | +993,215,443,430,893,026 | 994,999,999,924,146,088 | −5,000,000,075,853,912 | −5,000,000,000,000,000 | **−75,853,912** |

- OBSERVED: every round-trip returns **less** than the principal; the loss is the **0.5% redeem fee** and the
  residual (`excess vs fee`) is **negative** (user loses) and **< one block of vault-fee drift** in every case
  (−9.5e7, −7.6e7 wei vs the 2.985e9 wei/block control), i.e. it is the depositor absorbing their pro-rata share of
  the pool's AM-vault fee over the ~1-2 seconds the fork held the LP, **not** an IPOR arithmetic leak.
- OBSERVED: `treasury_stETH Δ` on the under-threshold case is `amt − 1 wei` (998,999,999,999,999,999 for a 0.999e18
  input). That 1 wei is Lido stETH **share** rounding on `safeTransferFrom` (the treasury's `balanceOf` rises by
  `amt−1` while the depositor is credited the full `wadAmount`). Pool-unfavourable by ≤1 wei per provide;
  economically unreachable (1e18 provides to leak 1 stETH, each paying gas). Informational, not a finding.

## 3. Rebalance threshold: `>= 1 stETH` fires the deposit, and the deposit is priced fairly (OBSERVED, fork)

- OBSERVED: 0.999 stETH does **not** rebalance (treasury keeps the full deposit; `AM.maxWithdraw` moves only by the
  one-block drift). 1.001 stETH **and exactly 1.000 stETH** both rebalance — the condition is `wadOperationAmount >=
  autoRebalanceThreshold` — draining the treasury back toward the 0.1% target:
  - B (1.001): of the 1.001 provided, `+0.994214` stETH was deposited to AM (`AM.maxWithdraw` +994,214,443,430,893,027,
    `AM.shares` +90,123,279,546,911,081,521), leaving `+0.006786` stETH in the treasury.
  - The ERC-4626 `Deposit` event in the provide receipt: **assets 994,214,445,725,234,070, shares
    90,123,279,546,911,081,521, implied price 0.011031716230518712** vs the fork-start vault price
    **0.011031716231325269** → the deposit was priced **at (marginally below) the fair vault price**; the only
    difference is the same per-block fee drift. There is **no ≥1-share rounding anomaly** on the rebalance deposit.
- OBSERVED (invariant): a provide is rate-neutral. `mint = floor(amt·1e18/rate)` with `rate=LP/supply`, so after the
  deposit `LP'=LP+amt` and `supply'=supply+amt·supply/LP` give `rate'=rate` up to integer floor. Depositing cannot
  move the rate in the depositor's favour.
- OBSERVED (test C, two consecutive provides in one frame): after the 1.001 provide triggered a rebalance, a second
  0.5 stETH provide minted `430,196,701,766,848,306` vs `floor(0.5e18·1e18/rate_after)=430,196,701,724,566,561`
  (diff +42,281,745 wei of ipToken ≈ +4.9e7 wei stETH). That positive diff is the same vault-fee drift: the second
  provide is mined one block later, the pool rate is marginally lower, so it mints marginally more. Direction is the
  pool paying the (tiny) real loss it just accrued — not a control-flow difference caused by the rebalance.

## 4. Answer to the open hypothesis (c/d)

- (c) "provide may push funds into the ERC-4626 vault and redeem may pull them back with a rounding leak": the push
  happens **at fair vault price** (measured above); the pull (`_rebalanceIfNeededBeforeRedeem` → `vault.withdraw`)
  happens inside the same redeem tx and the treasury pays `amountToRedeem` exactly. No measurable IPOR-side leak
  beyond the vault's own continuous fee. **REFUTED.**
- (d) "provide just under vs just over the threshold produces different mint for the same value": **REFUTED by
  construction and by measurement** — the mint is computed before the rebalance branch, and the three cases' mint
  equals `floor(amt·1e18/rate_tx)` where `rate_tx` is the tx-block rate; the only spread is the per-block vault-fee
  drift (≤ 8.5e7 wei of ipToken), not a threshold effect.

## 5. Verdict

**No finding.** The stETH LP provide/redeem round-trip is fee-correct (−0.5%), the rebalance is triggered at
`>= 1 stETH`, deposits at the fair vault price, and is rate-neutral up to integer floor. Every residual delta is
bounded by, and directionally consistent with, the out-of-scope AM vault's **−2,985,263,832 wei/block** continuous
fee (M-028), and all residuals are pool-favourable (the LP loses). Class **CLOSED**.

Reusable method rule (M-028, binding for future work): on an `anvil` fork, an empty block advances
`block.timestamp` by 1s and moves `AmmTreasuryBaseV2.getLiquidityPoolBalance()` by the AM vault's per-block fee.
Either freeze time (single `evm_setNextBlockTimestamp` window) or carry an explicit two-block drift control and
treat sub-drift deltas as noise. Do **not** quote wei-level "leaks" from a multi-block fork without this control.
