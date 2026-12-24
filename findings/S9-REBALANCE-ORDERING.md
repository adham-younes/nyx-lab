# S9 — s2k_rebalance_ordering: treasury↔AM rebalance path, third-party exit DoS

Stage: s2k_rebalance_ordering (queued by tick 2026-12-24T23:35Z).
Note: numbered S9, not S8 — a parallel tick landed `S8-SWAP-OPEN-IS-SIGNER-GATED.md` first.
Block pin: 26,703,435 (`eth_call` read-only) + local anvil fork of the same block.
Raw evidence: `findings/snapshots/20261224T232548Z/{rebalance-probe,fork-cap-dos,fork-recheck}.raw`.
Harness: `findings/harness/rebalance-probe.sh` (cast call only).

## 1. Deployed code path (OBSERVED, source + selector registration)

The stETH pool is served by the 2023-era `AmmPoolsServiceStEth` (ethereum chain), which inherits
`AmmPoolsServiceBaseV1` — i.e. the rebalance-enabled base:

```
provideLiquidityStEth(address,uint256) = 0x137a3595  -> registered (fails deeper, not IPOR_012)
redeemFromAmmPoolStEth(address,uint256) = 0x0d2ef998 -> registered
provideLiquidityWstEth / redeemFromAmmPoolWstEth    -> IPOR_012 (unregistered on this router)
```

`_provideLiquidity` ends with `_rebalanceIfNeededAfterProvideLiquidity` (may call
`AmmTreasuryBaseV2.depositToAssetManagementInternal` → `IERC4626.deposit`), and `_redeem` calls
`_rebalanceIfNeededBeforeRedeem` before burn/transfer (may call
`withdrawFromAssetManagementInternal` → `IERC4626.withdraw`). Both treasury calls are
`onlyRouter nonReentrant whenNotPaused`.

## 2. Live configuration (OBSERVED, pin 26,703,435)

| pool | maxLiquidityPoolBalance | autoRebalanceThreshold | ammTreasuryAndAssetManagementRatio |
|---|---|---|---|
| stETH | 4294967295e18 (uint32 max) | **1** (→ 1e18 wad, multiplier 1x) | **10** (→ 0.10% stays in treasury, 99.90% pushed to AM) |
| weETH | 4294967295e18 | **0** | **0** (rebalance disabled entirely) |

stETH treasury `0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E`:
- `stETH.balanceOf(treasury)` = 25,622,013,893,001,175 wei (0.0256 stETH)
- `getLiquidityPoolBalance()` = 30.341211700510749666 stETH
- AM (`ammAssetManagement()`) = `0xB8a451107A9f87FDe481D4D686247D6e43Ed715e`
  - `totalAssets` 1973.603682050936080720, `totalSupply` 178866.130025621427589414
  - treasury position 2844.611436591447877984 shares = **31.387359945993662687 stETH**
  - `maxWithdraw(treasury)` = 31.387359945993662687 (full position liquid)
  - **`maxDeposit(treasury)` = 2177.292055967128859685 — finite, and identical for an arbitrary
    address (`maxDeposit(0x…DeaDBeef)` = same value) ⇒ a global vault capacity, not a whitelist.**
- `paused()` does not exist on the vault (revert data `0x1425ea42`) — pause is not the lever.

weETH: `maxDeposit = 2^256-1`, `totalAssets = totalSupply = 0`, treasury holds 100% of the asset
itself, ratio 0 ⇒ **no AM coupling at all** (rebalance is a no-op there).

## 3. Rebalance arithmetic (OBSERVED, source; INFERRED safety)

`AssetManagementLogic.calculateRebalanceAmountBeforeWithdraw(T, V, x, r) = (T+V−x)(1−r) − V`.
Withdrawal needed when negative; its magnitude = `V·r − T(1−r) + x(1−r) ≤ V` whenever `x ≤ T+V`,
so the amount handed to `IERC4626.withdraw` never exceeds `maxWithdraw`. No division by a variable
(only `/1e18`), `toUint256()` is applied only on the sign-checked branch, and
`_rebalanceBetweenAmmTreasuryAndAssetManagement` (manual path) is the only place with a
`wadTotalBalance > 0` require. **INFERRED: the "negative balance → toUint256 revert" and
"division by zero wadTotalBalance" candidates are structurally unreachable from user calls.**

## 4. Fork PoC — griefing DoS on deposits (OBSERVED, reproducible from clean fork)

Anvil fork of block 26,703,435; attacker `0x…BadC0de5` (impersonated, 4000 stETH minted via Lido
`submit`), timestamps advanced with `evm_setNextBlockTimestamp` (Lido share-lock otherwise trips).

| step | call | result |
|---|---|---|
| 1 | `provideLiquidityStEth(A, 1e18)` | **success**, 0.860211559806328564 ipstETH minted |
| 2 | `vault.deposit(2176.280891482847859996, A)` | success; `maxDeposit(treasury)` 2176.29 → **0.00996 stETH**; vault totalAssets 4150.8856 |
| 3 | `provideLiquidityStEth(A, 1e18)` | **REVERT** `ERC4626ExceededMaxDeposit(0x6339…eE4E, 999000000615569205, 9921025579891480)` |
| 4 | `provideLiquidityStEth(A, 5e17)` | **success** (0.5 stETH < threshold ⇒ no rebalance attempted) |
| 5 | `redeemFromAmmPoolStEth(A, 5e17)` | **success** (exit works with the cap full; forced an AM withdrawal since treasury held 0.0266 stETH) |
| 6 | attacker `vault.redeem(shares)` | success; `maxDeposit(treasury)` back to 2196.95; `provideLiquidityStEth(A,1e18)` simulates `0x` |

Root cause (INFERRED from the trace): `_rebalanceIfNeededAfterProvideLiquidity` pushes
`≈0.999·x` into the vault *inside* the deposit transaction and does not consult
`maxDeposit`; when the vault has no capacity the whole provide reverts.

## 5. Verdict

- **CONFIRMED**: a third party with ~2,176 stETH can, by depositing into the same ERC-4626 vault,
  make **every stETH `provideLiquidityStEth` ≥ 1 stETH revert** for everyone. Reproducible from a
  clean fork state with the call sequence above.
- **REFUTED**: it is *not* an exit DoS. `redeemFromAmmPoolStEth` still succeeds with the cap full
  (step 5), because redemptions only need `maxWithdraw`, which is untouched.
- **NOT PAYABLE** (assessment): no funds are lost or stolen, the attacker's capital is fully
  recoverable (step 6, vault was liquid), the bypass is trivial (deposit < 1 stETH per tx, step 4),
  and it only blocks new LP capital in a pool that already sits far below its uint32 cap. This is
  griefing/liveness coupling, i.e. informational at most under the program's impact matrix.
- Class **CLOSED**. No payable finding. The remaining stETH exposure is design-level: the pool's
  deposit liveness is coupled to a vault that is not one of the 11 in-scope addresses.

## 6. Method notes (binding for later ticks)

1. `getAmmPoolsLensConfiguration` and `balanceOfAmmTreasuryInAssetManagement` revert `IPOR_017` on
   BaseV1 assets — resolve treasury/AM from `AmmTreasuryBaseV2.ammAssetManagement()` instead.
2. On an anvil fork, consecutive `cast send`s share one block timestamp; Lido then reverts
   `AccountIsLocked` on stETH share transfers out of a contract (the treasury). Advance time with
   `evm_setNextBlockTimestamp` between steps or you will misread it as a protocol bug (it is not).
3. `maxDeposit` drifts slightly every block (vault totalAssets rebases); fill it with a ≥1e16 wei
   buffer or the fill itself reverts `ERC4626ExceededMaxDeposit`.
