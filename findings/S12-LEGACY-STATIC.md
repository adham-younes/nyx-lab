# S12 — Legacy build static review (USDC/USDT treasury + storage) + weETH storage (M-020, M-021)

Tick: 2026-12-25T00:20–00:45Z. Stage `s2o_legacy_treasury_static` (queued by the 00:12Z tick).
Grant G-5c3e21e6a836 expires 2026-12-25T04:45Z — still in the future at this tick, but **every action here was
read-only**: Sourcify source fetch + `eth_call` at a pinned block. No mainnet transaction was signed or sent.
RPC: `https://ethereum-rpc.publicnode.com`. Pin block **26,703,779**.

Raw evidence:
- `findings/snapshots/20261225T0021Z/src/` — Sourcify sources (5 impls) + the JSON responses
- `findings/snapshots/20261225T0036Z/probe.raw` — full `eth_call` transcript
- `findings/snapshots/20261225T0036Z/gated-surface-census.txt` — machine-generated write-surface census
- `findings/harness/legacy-treasury-probe.sh` — the probe (cast call only, `--block` pinned)

## 0. Deployed-era source, pinned (OBSERVED)

| impl | serves | solc | Sourcify | source file |
|---|---|---|---|---|
| 0x866d6c951c4b29120e5a545440280ad8d4a0eb49 | treasury USDC 0x1370…7Dc9 | 0.8.26 | **exact_match** | `contracts/amm/AmmTreasury.sol` (189 L) |
| 0xabcb3ad4f5ec4f662c4e253916d952244049a82b | treasury USDT 0x28BC…b687 | 0.8.26 | **exact_match** | identical to the above (byte-identical source) |
| 0x91c35e8edc103468692d2394b48b0b3d228f6ab1 | storage USDC 0xB3d1…4ba5 | 0.8.26 | match | `contracts/amm/AmmStorage.sol` (829 L) |
| 0x622827f76a106aa9f4399d8e2f5ff9822a593f2e | storage USDT 0x364f…B1CE | 0.8.26 | match | identical to the above |
| 0x4f4f1613e9bb13e874d1d066dfeb2aacfe84ef8c | storage weETH 0x77Fe…e3b5 | 0.8.20 | match | `AmmStorageBaseV1.sol` (flattened) |

`diff` between the USDC and USDT treasury sources: **no differences**. Same for the two storages. Both legacy
treasuries report `getVersion() = 2000`; both storages `2000`.

## 1. Wiring verified on-chain (OBSERVED, pin 26,703,779)

| read | USDC | USDT |
|---|---|---|
| `storage.getConfiguration()` | (0x1370…7Dc9, 0x16d1…26fd) | (0x28BC…b687, 0x16d1…26fd) |
| `treasury.getConfiguration()` | (USDC, **6**, 0xB3d1…4ba5, 0x43Ee…7cA2, 0x16d1…26fd) | (USDT, **6**, 0x364f…B1CE, 0xAbAb…8E3e, 0x16d1…26fd) |
| `owner()` storage / treasury | 0xD92E9F03…D248 / same | same / same |
| `paused()` storage / treasury | false / false | false / false |
| `token.balanceOf(treasury)` | 2,750.208094 USDC | 751.222950 USDT |
| `token.balanceOf(storage)` / `(router)` | 0 / 0 | 0 / 0 |
| `token.allowance(treasury → router)` | MAX − 6,209,167.786794 | **MAX** |

So the immutable `_ammTreasury` / `_iporProtocolRouter` baked into each storage implementation are exactly the
in-scope treasury and the in-scope router: the `onlyRouter` / `onlyAmmTreasury` gates protect the in-scope
buckets, and no second (out-of-scope) contract holds write rights. The USDC allowance deficit is the cumulative
amount the router has pulled from that treasury (`transferFrom`) since the last `forceApprove(MAX)` — OBSERVED
value, INFERRED meaning; it confirms the redeem path is allowance-pull from the treasury, not a mint.

## 2. Write-surface census (OBSERVED, `gated-surface-census.txt`)

Parser walks each deployed implementation, classifies every `external`/`public` function, and flags any
state-changing one without a guard.

| contract | external/public | state-changing | **unguarded** |
|---|---|---|---|
| AmmTreasury (legacy) ×2 | 14 | 10 | **0** |
| AmmStorage (legacy) ×2 | 30 | 16 | **0** |
| AmmStorageBaseV1 (weETH) | 18 | 7 | **0** |

Guards in use: `onlyRouter` (7 on the legacy storage, 6 on BaseV1, 3 on the treasury), `onlyAmmTreasury` (2),
`onlyOwner` (5), `onlyPauseGuardian` (1), `initializer` (1, already consumed — M-009 measured
"already initialized" on both storages). **M-020: no unguarded write path exists on the legacy build or on the
in-scope weETH storage.** This is the static counterpart of the empirical sweep in S11/M-019.

## 3. Solvency of the legacy pools at the new pin (OBSERVED + arithmetic)

Buckets from `storage.getExtendedBalance()` (wad, 18 dec); AM valued as
`shares × totalAssets / totalSupply` (binding method rule from S7/M-007 — never `balanceOf`).

| | USDC | USDT |
|---|---|---|
| stored `liquidityPool` | 91,357.971575726717683080 | 16,872.119761555879086551 |
| stored `vault` bucket | 89,316.402963 | 17,019.482702 |
| AM value (shares·TA/TS) | 90,542.424751 | 17,200.176497 |
| → unbooked interest | **+1,226.021788** | **+180.693795** |
| AM `maxWithdraw(treasury)` | 90,542.424750 | 17,200.176497 |
| treasury token float | 2,750.208094 | 751.222950 |
| assets = float + maxWithdraw | 93,292.632844 | 17,951.399447 |
| accrued LP = assets − pubFee − treasuryBucket | 92,589.008681 | 17,055.838561 |
| **accrued − stored LP** | **+1,231.037105** | **+183.718800** |
| full-supply exit need (0.5% redeem fee) | 90,901.181718 | 16,787.759163 |
| **coverage of a full exit** | **1.0263×** | **1.0693×** |
| AM `maxDeposit(treasury)` | 134,057.228849 | 1,804.241433 |

Reading:
- **OBSERVED**: both legacy pools can pay every LP out at once (coverage > 1) — consistent with S6/M-013.
- **OBSERVED**: the stored `liquidityPool` bucket is *understated* by the unbooked AM interest (1,226.02 USDC /
  180.69 USDT). Legacy `_redeem` sizes the payout from the stored bucket, so a redeemer is paid on the older,
  lower number and forfeits their slice of the unbooked interest to the LPs who stay.
  **INFERRED: pool-favourable, not exploitable** — deposits are capped at ~5e-4 USDC (M-012), so nobody can
  deposit *after* the interest accrues and then redeem to capture it; a redeemer only loses value.
- **OBSERVED**: the +1,231.037105 / +183.718800 surpluses decompose exactly as unbooked interest + the standing
  M-011 surplus (+5.016 / +3.025): 1,226.021788 + 5.015317 = 1,231.037105 ✓, 180.693795 + 3.025005 = 183.718800 ✓.
  The standing identity from S2/S6 therefore still holds at pin 26,703,779.
- `getSoapIndicators()`: every field is 0 on both legs for both pools except `rebalanceTimestamp`
  (USDC 1,768,917,131 / 1,770,884,543; USDT 1,767,732,971 / 1,770,997,643) ⇒ totalNotional = 0 ⇒ SOAP = 0 ⇒ the
  legacy rate is not distorted by open swaps.

## 4. The one arithmetic smell in the legacy build (M-021, INFERRED, bounded)

`AmmTreasury.depositToAssetManagementInternal` / `withdrawFromAssetManagementInternal` convert the wad argument
with `IporMath.convertWadToAssetDecimals`, which for 6-decimal assets is `division(v, 1e12)` where
`division(x,y) = (x + y/2)/y` — **round-half-up**, not floor. The subsequent storage reconciliation uses the
*un-rounded* wad argument:

```solidity
// AmmStorage.updateStorageWhenDepositToAssetManagement(depositAmount=paramWad, vaultBalance=convertToWad(maxWithdraw))
int256 interest = (vaultBalance - depositAmount).toInt256() - currentVaultBalance.toInt256();   // currentVaultBalance = stored bucket
// AmmStorage.updateStorageWhenWithdrawFromAssetManagement(withdrawnAmount=paramWad, vaultBalance=...)
int256 interest = (vaultBalance + withdrawnAmount).toInt256() - currentVaultBalance.toInt256();
```

Let `δ = actualAssets − paramWad` (in wad). Round-half-up gives `δ ∈ [−0.5e12, +0.5e12]` wei wad, i.e.
**|δ| ≤ 0.5 asset unit = 5e-7 USDC/USDT per call**. Then `LP_new = LP + (liveBefore − stored) + δ`:
- deposit path with `δ > 0` credits the pool up to 5e-7 USDC it does not own (a phantom, unbacked claim);
- withdraw path with `δ > 0` debits the pool the same dust.

Reachability: both treasury functions are `onlyRouter nonReentrant whenNotPaused` (census above) and the amount is
computed by `AssetManagementLogic` from live balances — an attacker cannot choose it, only influence it indirectly
by moving the treasury/AM balance through provide/redeem. The deposit direction additionally requires
`provideLiquidityUsdc` to pass the cap, which is only possible for ≤ ~5e-4 USDC (M-012). Worst case per call is
5e-7 USDC and the attacker gains nothing directly. **Not payable, no report.** Recorded because the rounding
direction (half-up instead of floor) is the exact class the program's "incorrect fee/rounding accounting" bucket
targets, and it is now measured rather than assumed.

## 5. Verdict

- **M-020**: the legacy USDC/USDT build and the in-scope weETH storage expose **0 unguarded state-changing
  functions**; the in-scope router and treasuries are the only writers of the in-scope buckets (immutable wiring
  verified on-chain).
- **M-021**: the only arithmetic irregularity (round-half-up wad→asset conversion) is bounded at 5e-7 USDC per
  router-only rebalance and is not attacker-addressable.
- Legacy pools are solvent for a full exit (1.03× / 1.07×) and their stored LP bucket is conservative.
- Class **CLOSED**. No payable finding. Remaining unread in-scope code: the **router implementation**
  `0xcc735caf…` (S11 only censused its selector table) — queued as `s2p_router_static`.
