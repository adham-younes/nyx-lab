# S16b — the stETH ETH/WETH provide paths BYPASS the auto-rebalance (M-035), plus an independent replication of S16

Tick: 2026-12-25T02:25Z · read-only (`eth_call` + local `anvil` fork; **no mainnet transaction**)
Harness: `findings/harness/steth-rebalance-bypass-probe.sh`
Raw: `findings/snapshots/20261225T0225Z/rebalance-bypass.raw`
Fork pin: **block 26,704,271** (`ts 1,798,164,131`) on `https://ethereum-rpc.publicnode.com`, fresh `cast wallet new` keys (M-027).
Relation to S16: S16 (concurrent tick, pin 26,704,174) measured whole-balance credit, refunds and per-value parity.
This file adds the one behaviour S16 did not measure — **rebalance policy** — and independently reproduces S16's
donation results at a different pin.

## 0. Static basis (OBSERVED, Sourcify full match, `AmmPoolsServiceStEth` 0xcd96BA89…, solc 0.8.26)

`AmmPoolsServiceBaseV1._provideLiquidity` (the direct stETH path) ends with

```solidity
_rebalanceIfNeededAfterProvideLiquidity(ammPoolsParamsCfg, wadAssetAmount);
```

`AmmPoolsServiceStEth._depositEth` (used by `provideLiquidityEth` and `provideLiquidityWEth`) ends with the
`mint` and the event — **it never calls the rebalance helper**. Threshold = `autoRebalanceThreshold (1) × 1e18 ×
multiplier (1)` = 1e18; ratio = 10 → 0.1% treasury / 99.9% AM.

## 1. M-035 — A/B at 1.1 (above threshold): the ETH path leaves 100% in the treasury (OBSERVED, fork)

| case | call | status | mint | treasury stETH Δ | AM.maxWithdraw Δ |
|---|---|---|---|---|---|
| K | `provideLiquidityEth(1.1 ETH)` | 0x1 | 946,432,970,235,773,084 | **+1,100,000,000,000,000,000** | **0** |
| L | `provideLiquidityStEth(1.1 stETH)` | 0x1 | 946,432,970,328,912,085 | +6,884,547,014,604,291 | **+1,093,115,450,760,866,915** |
| M | `provideLiquidityEth(0.999 ETH)` | 0x1 | 859,533,215,780,530,157 | +998,999,999,999,999,999 | −2,985,263,832 |

Drift control (M-034): `AM.maxWithdraw` moved **−179,115,829,920 wei over +60 s = −2,985,263,832.00 wei/s**, so K's
AM delta of exactly 0 is a real absence of deposit, not a cancelled fee; L's AM delta is the deposit
(+1.0931e18) plus that fee; M's −2.985e9 is the fee alone.

- OBSERVED: K (1.1 ETH, above threshold) leaves the **entire** deposit in the treasury — no AM deposit, ratio 100%
  treasury. L (same value, direct route) keeps ≈0.1% and pushes 1.0931 stETH to the vault, exactly the policy.
- OBSERVED: M (0.999 ETH, below threshold) also leaves the deposit in the treasury, which is *correct* for the
  direct path too (S15); it is included as the control that the ETH path is not simply always-rebalancing.
- OBSERVED: the mint spread between K and L (93,139,001 ipstETH wei ≈ 8e7 stETH wei) is below the 2.985e9 wei/s
  fee accumulated between their two tx timestamps, so the **bypass does not change the mint** — consistent with
  S15's finding that the mint is computed before the rebalance branch.
- INFERRED: users entering via ETH/WETH move the pool's treasury/AM ratio above the configured 0.1% target, and it
  stays there until a direct-route provide or an appointed `rebalanceBetweenAmmTreasuryAndAssetManagementStEth`
  call corrects it.
- INFERRED: LP value is unaffected — `getLiquidityPoolBalance()` = `treasury.balanceOf + AM.maxWithdraw − buckets`,
  so the funds are counted whether they sit in the treasury or in the vault.
- INFERRED: the M-016 AM-cap deposit grief (fill the ERC-4626 `maxDeposit` so a ≥1 stETH direct provide reverts)
  **cannot** block the ETH/WETH routes, because they never touch the vault. This removes the grief vector for those
  routes; it does not create a new one.

**Verdict M-035:** a real behavioural divergence between routes, **not payable** — no value loss, no theft, no DoS
beyond the already-closed M-016. Recorded because route symmetry must never be assumed (method rule M-031b).

## 2. Independent replication of S16 at a different pin (OBSERVED, fork 26,704,271)

Same harness family, fresh keys, snapshot/revert between cases; 0.1 ETH of value per route:

| route | ipstETH minted | note |
|---|---|---|
| direct `provideLiquidityStEth` | 86,039,360,430,961,093 | control |
| `provideLiquidityEth` | 86,039,360,439,428,275 | +8,467,182 wei = sub-drift |
| `provideLiquidityWEth` | 86,039,360,430,961,093 | identical to direct |

- Donation capture (reproduces S16/M-029 at this pin): 1 stETH donated to the router → next 0.1-ETH provider minted
  **946,432,964,740,572,019 = 11.0000×** baseline; router stETH back to 1 wei.
- Underpayment (reproduces S16/M-030): 1 ETH donated to the router + `provideLiquidityEth(1.0 ETH)` with
  `msg.value = 1 wei` → `status 0x1`, mint **860,393,604,394,282,746** (the full 1-ETH mint), caller ETH delta
  −3,610,912,153,515 wei = gas only.
- Empty-router control: `provideLiquidityEth(1.0 ETH, msg.value 0.5 ETH)` → `status 0x0`, revert
  `0xded1634e` = `StEthSubmitFailed(1e18, "IPOR_338")`, no state change.
- Stray `msg.value` on the WETH path: 0.05 ETH attached to a 0.1-WETH provide → caller ETH delta
  −5,740,207,609,976 wei = gas only (refunded), mint unchanged.

Both pins agree, so M-029/M-030 are pin-independent and reproducible from clean state.

## 3. Method note (harness bug worth keeping)

`cast wallet new --json` in foundry 1.5.1 returns a **bare list**, not `{"data":[…]}`; and an in-session
`evm_revert` can leave the fork tx-pool with a stale tx for a reused sender/nonce, making a later `cast send` land
as `status 0x0` even though the same call succeeds via `cast call`. Use one fresh key per ETH-value case and an
explicit `--gas-limit` (the first underpayment run here was a false `0x0` from exactly this; re-verified 3/3 with
`status 0x1` on clean forks). Never reuse an actor across `evm_revert` boundaries for value accounting.

## 4. Verdict

**No finding.** M-035 is a policy inconsistency with no value impact; the S16 results replicate at a second pin.
