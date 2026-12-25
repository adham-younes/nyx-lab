# S24 — legacy pools service, read end-to-end (provide/redeem accounting) — NO FINDING

Stage `s3b_pools_service_static`. Read-only. No transaction, no fork.
Pin: **block 26,705,066** (`eth.drpc.org` head at 2026-12-25T04:41Z), RPC `https://ethereum-rpc.publicnode.com`.
Sources: Sourcify v2 `exact_match` bundle already on disk,
`findings/snapshots/20261225T0350Z/pools-service.json` (solc 0.8.26, optimizer 1,000,000, cancun),
extracted to `findings/snapshots/20261225T0350Z/src/` (re-extractable:
`python3 -c "import json,os;d=json.load(open('findings/snapshots/20261225T0350Z/pools-service.json'));os.makedirs('findings/snapshots/20261225T0350Z/src',exist_ok=True);[open(os.path.join('findings/snapshots/20261225T0350Z/src',k.split('/')[-1]),'w').write(v['content']) for k,v in d['sources'].items()]"`).
Harness: `findings/harness/pools-am-nav-probe.py`, `findings/harness/am-vault-liquidity-probe.py`.
Raw: `findings/snapshots/20261225T0442Z/{pools-am-nav.raw,am-vault-liquidity.raw}`.

Contract under review: `AmmPoolsService` `0x912AE5D95BD86F4aE6E580a0fA14A124C998f337` (21,056 B), the
delegatecall target the in-scope router `0x16d10400…26fd` uses for the six legacy provide/redeem selectors.
This is the only value surface still open at head (open swaps are paused, M-070; deposits are open, M-063).

## Static census of the deployed build

**OBSERVED (source, 480 lines) — external state-changing surface is 7 functions:**

| function | gate | notes |
|---|---|---|
| `provideLiquidityUsdc/Usdt/Dai` | none (permissionless by design) | pulls `msg.sender`, mints to `beneficiary` |
| `redeemFromAmmPoolUsdc/Usdt/Dai` | none (permissionless by design) | burns `msg.sender`, pays `beneficiary` |
| `rebalanceBetweenAmmTreasuryAndAssetManagement(asset)` | `AmmConfigurationManager.isAppointedToRebalanceInAmm(asset, msg.sender)` | **not** permissionless |

**OBSERVED — `_provideLiquidity` order of operations** (`AmmPoolsService.sol:208-253`):
`getAccruedBalance()` → `getExchangeRate(balance.liquidityPool)` → `addLiquidityInternal(beneficiary, wad, cap)`
→ `safeTransferFrom(msg.sender → ammTreasury, assetAmount)` → `mint(beneficiary, wadAssetAmount*1e18/rate)`
→ `_rebalanceIfNeededAfterProvideLiquidity`. The rate is read **before** the deposit is booked, and the mint
divides with floor, i.e. rounding is pool-favourable.

**OBSERVED — `_redeem` order of operations** (`:255-330`): balance check against `ipToken.balanceOf(msg.sender)`
→ accrued balance/rate → `_calculateRedeemAmount` (gross floor, 0.5% fee floor, `convertWadToAssetDecimals`
round-half-up) → liquidity check (`treasury float + balance.vault > redeemAmount`) → `_rebalanceIfNeededBeforeRedeem`
→ collateral-ratio gate → `burn(msg.sender)` → `subtractLiquidityInternal(wadRedeemAmount)` →
`transferFrom(ammTreasury → beneficiary)`. The storage is debited by `convertToWad(paid)` (exact), so the pool
books exactly what it pays out; the only slack is the half-up conversion, ≤ 0.5 asset unit = 5e-7 USDC per
redeem (same bound as M-021, direction: redeemer-favourable but debited in full ⇒ net-zero for the pool).

**OBSERVED — the redeem collateral gate is inert at this pin:** `redeemLpMaxCollateralRatio = 1e18` on all
three pools and `totalCollateralPayFixed = totalCollateralReceiveFixed = 0`, so
`_calculateRedeemedCollateralRatio` = 0 ≤ 1e18 always. It cannot block an exit today.

## The one valuation input that had never been measured: `maxWithdraw`

`AmmLib.getAccruedBalance` values the AM leg as
`liquidityPool = storage.liquidityPool + IERC4626(am).maxWithdraw(treasury) - storage.vault`
(`AmmLib.sol:80-96`). `maxWithdraw` is a *liquidity-shaped* getter, so the working hypothesis was:

> **H1 (falsifiable):** if `maxWithdraw(treasury) < convertToAssets(balanceOf(treasury))`, the pool
> understates its assets, so a depositor mints ipTokens below NAV and dilutes existing LPs (and a
> redeemer is paid below NAV).

**M-074 (OBSERVED, pin 26,705,066) — H1 REFUTED at this pin: the gap is exactly zero on all three pools.**

| pool | shares held by treasury | `convertToAssets` (NAV) | `maxWithdraw` | gap |
|---|---|---|---|---|
| USDC | 8,038,834,755,073 | 90,543.906925 | 90,543.906925 | **0 wei** |
| USDT | 1,547,652,293,674 | 17,200.091455 | 17,200.091455 | **0 wei** |
| DAI | 560,869,389,138,576,387,368,862 | 6,215.383023 | 6,215.383023 | **0 wei** |

The pool's own rate recomputed from storage + `maxWithdraw` reproduces the protocol's lens to 1 wei
(OBSERVED, `getIpTokenExchangeRate` via the router vs computed):

| pool | computed `(lp + maxWithdraw - vault)/supply` | lens `getIpTokenExchangeRate` | delta |
|---|---|---|---|
| USDC | 1.318947551225814863 | 1.318947551225814691 | 1.7e-16 |
| USDT | 1.328131651053879869 | 1.328131651053879800 | 6.9e-17 |
| DAI | 1.360293874277349824 | 1.360293874277349855 | −3.1e-17 |

**INFERRED:** the AM leg is valued at full share NAV at this pin; no depositor can mint below NAV and no
redeemer is short-changed by the valuation input. The sub-wei differences are the lens's own integer path.

**M-075 (OBSERVED, pin 26,705,066) — the second half of H1 (a redeem leg that cannot be paid) is also refuted.**
The vaults hold only a fraction of total assets as idle asset (USDC 11,263.206058 of 167,454.752698 = 6.7 %;
USDT 11,111.548427 of 73,477.548983 = 15.1 %; DAI 1,075.031521 of 6,435.298149 = 16.7 %), yet
`IERC4626.withdraw` simulated with `from = treasury` (the share owner) succeeds for every size up to the
full NAV, including **above** idle: USDC `withdraw(11,263.206059)` (idle + 1 wei) → OK,
`withdraw(20,000)` → OK, `withdraw(90,543.906925)` (100 % of the treasury position) → OK, shares returned
each time; USDT `withdraw(17,200.091455)` → OK. So the vault sources liquidity synchronously (fuse/strategy
redemption inside the call) and the redeem leg has no instant-liquidity wall at this pin.
This also explains S17's "`maxWithdraw` 90,542 → 674 after a drain": that fall was the *share value* being
burned by the drain, not a liquidity cap.

## Conclusion

- **No finding.** The only live value surface (legacy provide/redeem) prices its shares at NAV, mints with
  pool-favourable rounding, debits exactly what it pays, gates the one privileged path
  (`isAppointedToRebalanceInAmm`), and its AM leg is payable in full at this pin.
- Class closed: `s3b_pools_service_static` = **written census, no defect**. The expected result held.

## Residual hypotheses (not claimed, not payable as measured)

1. **HYPOTHESIS (unmeasured):** if a *future* state has `maxWithdraw < NAV` (vault genuinely unable to pay),
   a depositor mints below NAV. It needs the discount to *close afterwards* for profit: the depositor's own
   deposit is booked into `storage.liquidityPool` and `storage.vault` symmetrically, so a self-deposit cannot
   move the rate (algebra in `decisions.md`, M-074 note). Requires external liquidity restoration ⇒ market
   timing, not an exploit.
2. **HYPOTHESIS (unmeasured):** a third party holding AM-vault shares could withdraw idle, mint cheap, then
   re-deposit to restore NAV. Blocked at this pin because `maxWithdraw` is share-value based, not idle-based
   (M-074/M-075), so removing idle does not move the pool's rate. Would need a vault whose `maxWithdraw` is
   liquidity-capped; the deployed vaults are not.

## Exact commands

```bash
# M-074
python3 findings/harness/pools-am-nav-probe.py 26705066
# M-075
python3 findings/harness/am-vault-liquidity-probe.py 26705066
```
Both are `eth_call` only; the `from` field carries the impersonated sender, no transaction is broadcast.
