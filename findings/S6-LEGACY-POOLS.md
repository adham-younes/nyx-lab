# S6 — Legacy USDC/USDT pools: 6-decimal path, deposit ceiling, and where the freeze class does NOT apply

Tick 2026-12-24T22:41Z. Pinned block **26,703,288**. RPC `https://ethereum-rpc.publicnode.com`.
All calls are `eth_call` (read-only). No transaction was sent. No fork needed for these numbers.

In-scope addresses used: AmmTreasuryUsdc `0x137000352B4ed784e8fa8815d225c713AB2e7Dc9`,
AmmStorageUsdc `0xB3d1c1aB4D30800162da40eb18B3024154924ba5`, AmmTreasuryUsdt
`0x28BC58e600eF718B9E97d294098abecb8c96b687`, AmmStorageUsdt `0x364f116352EB95033D73822bA81257B8c1f5B1CE`,
router `0x16d104009964e694761C0bf09d7Be49B7E3C26fd`.

## M-010 — Legacy pools have ZERO open collateral; the S5 freeze mechanism is absent from this build

### OBSERVED — raw structs (block 26,703,288)

```bash
cast call 0xB3d1c1aB4D30800162da40eb18B3024154924ba5 \
  "getExtendedBalance()(uint256,uint256,uint256,uint256,uint256,uint256)" -b 26703288 -r $R
# (0, 0, 91357971575726717683080, 89316402963000000000000,
#  380000000000000000000, 323624163078294877047)
#  ^collatPF ^collatRF ^storedLP        ^storedVault   ^pubFee ^treasuryBucket

cast call 0x364f116352EB95033D73822bA81257B8c1f5B1CE \
  "getExtendedBalance()(uint256,uint256,uint256,uint256,uint256,uint256)" -b 26703288 -r $R
# (0, 0, 16872119761555879086551, 17019482702000000000000,
#  460000000000000000000, 435560885665680743737)
```

| pool | collatPF | collatRF | stored LP | stored vault | pubFee | treasury bucket | lastSwapId |
|---|---|---|---|---|---|---|---|
| USDC | **0** | **0** | 91,357.971575726717683080 | 89,316.402963 | 380.0 | 323.624163078294877047 | 1,378 |
| USDT | **0** | **0** | 16,872.119761555879086551 | 17,019.482702 | 460.0 | 435.560885665680743737 | 463 |

USDC asset-management leg (vault `0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2`, from
`AmmTreasuryUsdc.getConfiguration()`): `totalAssets` 167,437.058929, `totalSupply`
14,867,106.895239 shares, treasury shares 8,038,834.755073, `convertToAssets(shares)`
**90,535.358230**, `maxWithdraw(treasury)` **90,535.358574**, `maxRedeem(treasury)` = full
share balance, `maxDeposit(treasury)` 134,048.253167. Treasury holds 2,750.208094 USDC directly.
`AmmPoolsLens.getAmmBalance(USDC)` = (0, 0, 92,576.925808726717683080, 90,535.357196).

### OBSERVED — the BaseV2 freeze getter does not exist on the legacy treasuries

```bash
cast call 0x137000352B4ed784e8fa8815d225c713AB2e7Dc9 "getLiquidityPoolBalance()(int256)" -b 26703288 -r $R
# Error: execution reverted, data: "0x"        <- no such selector on the legacy build
cast call 0x28BC58e600eF718B9E97d294098abecb8c96b687 "getLiquidityPoolBalance()(int256)" -b 26703288 -r $R
# Error: execution reverted, data: "0x"
cast call 0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E "getLiquidityPoolBalance()(int256)" -b 26703288 -r $R
# 30341217003418997808   (30.341217003418997808 stETH — BaseV2 build, for contrast)
```

### INFERRED

`AmmTreasuryBaseV2.getLiquidityPoolBalance()` — the `SafeCast.toUint256` underflow in S5 — is
**not reachable on the USDC/USDT pools at all**: the in-scope USDC/USDT treasury proxies point at
the legacy `AmmTreasury` implementation (12,974 B, `0x866d6c95…`), which has no such selector.
The legacy analogue is `AmmLib.getAccruedBalance`'s `require(liquidityPool >= 0)` and
`AmmStorage._updateStorageWhenInteractionWithAssetManagement`'s
`require(ammLiquidityPoolBalance >= -interest)`. Both need the AM leg to lose more than
`storedLP + storedVault` (USDC: 180,673.4) while the AM holds 90,535.4 — i.e. a >50% vault
loss, not an attacker action. **s2h / M-005 is closed for USDC and USDT.**

For stETH/weETH the mechanism exists but the liability buckets there are small and not
attacker-settable (S5), so the class remains HYPOTHESIS-only, as recorded.

## M-011 — Standing accounting identity re-measured at a new block: still pool-favorable

```
assets      = token.balanceOf(treasury) + convertToAssets(AM.sharesOf(treasury))
liabilities = collatPF + collatRF + accruedLP + pubFee + treasuryBucket
```
- USDC: assets 2,750.208094 + 90,535.358230 = **93,285.566324**; liabilities 92,576.925809 +
  380.0 + 323.624163 = **93,280.549972**; delta **+5.016352** (S2 recorded +5.015318 at an
  earlier block — consistent, drift is interest accrual).
- USDT: assets 751.222950 + 17,200.215995 (S4 lens AM) = **17,951.438945**; liabilities
  17,052.853054 + 460.0 + 435.560886 = **17,948.413940**; delta **+3.025005** (unchanged).

METHOD NOTE (correction to S2 prose): S2 stated the AM balance "== stored `vault` bucket
exactly, so vault bookkeeping is in sync". That is false — stored vault is 89,316.402963 while
the AM is worth 90,535.358230 (unbooked interest 1,218.955267, credited to LPs only through the
accrued view). The identity is unaffected because both sides use the accrued value.

## M-012 — Both legacy stable pools are closed to new LP capital (IPOR_304)

Deposit probe from an arbitrary caller (`--from 0x…deadbeef`). The ceiling check runs **before**
the token transfer, so the caller needs no balance or allowance: amounts under the ceiling fall
through to `ERC20: transfer amount exceeds allowance` (USDC) or the Tether transfer revert, and
amounts over it revert `IPOR_304` (= `LIQUIDITY_POOL_BALANCE_IS_TOO_HIGH`).

```bash
cast call 0x16d104009964e694761C0bf09d7Be49B7E3C26fd "provideLiquidityUsdc(address,uint256)" \
  0x00000000000000000000000000000000deadbeef <WAD> \
  --from 0x00000000000000000000000000000000deadbeef -b 26703288 -r $R
```

| amount (wad) | USDC | USDT |
|---|---|---|
| 1e12 | pass ceiling | pass ceiling |
| 1e14 | pass ceiling | pass ceiling |
| 4.90e14 | pass ceiling | — |
| 4.98e14 | pass ceiling | — |
| 5.00e14 | **IPOR_304** | **IPOR_304** |
| 1e15 / 1e17 / 1e18 | **IPOR_304** | **IPOR_304** |

Fine binary search on USDC gives a ceiling between 4.98e14 and 5.00e14 wad
(max accepted ≈ 4.999e14, i.e. **≈0.0005 USDC**). Predicate verified monotone over
4.90e14 → 5.10e14. USDT shows the same ~5e14 ceiling.

### INFERRED / HYPOTHESIS

- INFERRED: both legacy stable pools sit at their configured LP ceiling, so deposits are refused
  by design (consistent with S4's USDT result; **S4's "USDC untested" gap is now closed**). No
  funds at risk; redemption is unaffected (see M-013).
- INFERRED: the enforcing value is the legacy `AmmStorage.addLiquidityInternal` check
  `LP + amount <= cfgMax` (`AmmErrors.LIQUIDITY_POOL_BALANCE_IS_TOO_HIGH`, source line 250).
- **METHOD RULE (do not repeat the S4 mistake):** `router.getAmmPoolsParams(USDC)` and
  `getAmmPoolsParams(USDT)` both return **(5e26, 50, 500)** — identical for two pools with
  different LP, i.e. BaseV1 default values, *not* the cap the legacy service enforces. Never
  read legacy pool parameters through the router lens.
- HYPOTHESIS (unresolved, not a finding): the ceiling sits ~4.99e14 wad above stored LP on
  *both* pools, which is not a round multiple of 1e18 or 1e21 and therefore does not look like a
  stored `maxLiquidityPoolBalance`. Either the 2023 build sets the cap just above the live LP
  (a sunset cap), or the deployed cap has a unit quirk that repo HEAD does not reproduce
  (deployed ≠ HEAD, S1). Locating the exact stored value needs the pinned 2023 build; no impact
  either way since the pools are closed and redemptions work.

## M-013 — Redemption on the legacy pools is not blocked by the collateral-ratio gate

OBSERVED: `collatPF = collatRF = 0` on both pools (M-010). `_calculateRedeemedCollateralRatio`
returns `totalCollateral * 1e18 / (LP - redeemed)` = **0** whenever collateral is zero, and the
gate is `<= redeemLpMaxCollateralRatio`, so it can never trip while the pools carry no swaps.
The remaining redeem gates are `ipTokenAmount <= ipToken.balanceOf(msg.sender)` and
`treasuryBalance + vault > wadRedeemAmount`; the latter is satisfied with wide margin
(USDC: 93,285.57 available vs 92,114.04 needed to redeem the whole ipUSDC supply at the live
rate net of the 0.5% fee).

INFERRED: LP exits remain open on both legacy pools; the deposit ceiling is not a fund freeze.

## Verdict

No payable finding in this unit of work. Two hypotheses are now closed with measurements
(S5's freeze class for the legacy pools; S4's untested USDC deposit path), one standing
invariant is re-confirmed at a new block, and one method error (router lens params) is corrected.

## Raw evidence

`findings/snapshots/20261224T230500Z/legacy-pools.raw` — every command above, re-executed and
captured verbatim at block 26,703,288 (50 lines, includes the two absent-selector reverts and the
two identical router-lens param tuples).
