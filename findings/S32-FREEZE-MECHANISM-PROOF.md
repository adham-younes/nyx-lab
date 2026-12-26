# S32 — freeze mechanism PROVEN read-only; reachability REFUTED; BaseV1 bucket labels corrected

Tick: 2026-12-26T01:01Z–01:20Z. Stage: `post_window_readonly` (grant `G-5c3e21e6a836` expired
2026-12-25T04:45Z).
Chain access: `eth_call` / `eth_getStorageAt` / `eth_getCode` only. **Read-only** — no fork, no
transaction, no gate operation, no wrapper. RPC `https://ethereum-rpc.publicnode.com`, pin
**block 26,711,146** (`0x197946a`).

Work item `s7_freeze_reachability`: the brief still carries "the freeze mechanism
(AmmTreasuryBaseV2.getLiquidityPoolBalance toUint256) is confirmed but its reachability is not".
S5 recorded it as a HYPOTHESIS that could only be settled by `anvil_setStorageAt` on a fork. This
tick settles **both halves** with `eth_call` state overrides and a static writer census.

Harness: `findings/harness/freeze-margin-mechanism-probe.py` (new, read-only, reusable).
Raw: `findings/snapshots/20261226T0104Z/freeze-margin.txt` +
`findings/snapshots/20261226T0104Z/storage-layout-excerpt.txt` (runtime-matched source excerpt).

> **VERDICT — OBSERVED:** the `SafeCast.toUint256` freeze is real and now demonstrated on the
> deployed bytecode: one wei of over-accounted collateral makes `getLiquidityPoolBalance()` — and
> with it the **in-scope router's** `getIpTokenExchangeRate(stETH)` — revert
> `SafeCast: value must be positive`. **Reachability is REFUTED**: the freeze margin is
> **30.346541134995899114 stETH (96.5887 % of assets)** and every writer of every subtracted term is
> `onlyRouter`, with all 24 `openSwap*` selectors paused (S31/M-099), no open swaps, and the AM leg
> priced at `maxWithdraw == convertToAssets` (gap 0 wei). No payable candidate; S28's verdict stands.

---

## 1. M-103 (OBSERVED) — 9/9 implementation slots unchanged; a 9th watched proxy added

EIP-1967 impl slot read at the pin, compared with S30/M-093:

| proxy | impl | vs S30 |
|---|---|---|
| router `0x16d1…26fd` | `0xcc735caf…61d6` | SAME |
| treasury stETH `0x6339…eE4E` | `0x30ae182c…153c` | SAME |
| treasury weETH `0xcC2f…4196` | `0xb1c0ccb1…f0c0` | SAME |
| treasury USDC `0x1370…7Dc9` | `0x866d6c95…eB49` | SAME |
| treasury USDT `0x28BC…b687` | `0xabcb3ad4…a82B` | SAME |
| storage USDC `0xB3d1…4ba5` | `0x91c35e8e…6AB1` | SAME |
| storage USDT `0x364f…B1CE` | `0x622827f7…3F2E` | SAME |
| storage weETH `0x77Fe…e3b5` | `0x4f4f1613…EF8C` | SAME |
| **storage stETH `0x08a8Ec03…97c6`** | **`0x95257efe3ab9d36969d0014553eafcdca594a281`** | **new baseline** |

The stETH `AmmStorage` proxy was never in the impl-slot watch list (S1's map listed only the weETH
storage). It is now recorded; it is a UUPS proxy with 177 B of proxy code, Sourcify
`match`/`match`, solc 0.8.20+commit.a1b79de6, single source file `AmmStorageBaseV1.sol`.

## 2. M-104 (OBSERVED, correction) — `getBalance()` words 2 and 3 are NOT `liquidityPool`/`vault`

The deployed source of *this* storage build (runtime-matched, excerpt in the snapshot) declares

```solidity
library StorageTypesBaseV1 {           // four uint128 -> two packed storage words
    struct Balance { uint128 totalCollateralPayFixed; uint128 totalCollateralReceiveFixed;
                     uint128 iporPublicationFee;      uint128 treasury; }
}
function getBalance() external view returns (AmmTypesBaseV1.Balance memory) {
    ... totalCollateralPayFixed, totalCollateralReceiveFixed, iporPublicationFee, treasury,
        totalLiquidationDepositBalance
}
```

So the five returned words, and the five terms `AmmTreasuryBaseV2.getLiquidityPoolBalance()`
subtracts, are
`(totalCollateralPayFixed, totalCollateralReceiveFixed, iporPublicationFee, treasury, totalLiquidationDepositBalance)`.
There is **no `liquidityPool` and no `vault` bucket in a BaseV1 storage at all**.

Measured at the pin (OBSERVED):

| pool | collatPF | collatRF | iporPublicationFee | treasury bucket | liqDeposits |
|---|---|---|---|---|---|
| stETH | 0 | 0 | **360,000,000,000,000,000** | **711,770,259,375,914,196** | 0 |
| weETH | 0 | 0 | 0 | 0 | 0 |

**Correction to S25/M-077, S29/M-091 and `state/engage/state.json`:** the values logged there as
`storage.liquidityPool = 0.36` and `storage.vault = 0.711770259375914196` are the
**`iporPublicationFee` and `treasury`** buckets. The numbers are right and every identity that
uses them still holds (they are the same two words the treasury subtracts), but the *names* are
wrong for BaseV1 pools and any reasoning that treats them as an LP/vault bucket is invalid. The
legacy USDC/USDT storage is a different contract (`AmmStorageTypes.Balance`, `int256 liquidityPool`
/`vault`) where those names are correct — the two layouts must not be mixed.

**Reconciliation, exact to the wei (OBSERVED):** stETH
`float 25,623,599,487,944,907 + maxWithdraw 31,392,687,794,883,869,329 − (36e16 + 711,770,259,375,914,196)`
= `30,346,541,134,995,899,114` = `getLiquidityPoolBalance()` (delta **0**). weETH
`486,320,372,188,819,783 − 0` = `getLiquidityPoolBalance()` (delta **0**).

## 3. M-105 (OBSERVED) — the freeze is now demonstrated on deployed bytecode, without a fork

Method: `eth_call` with a `stateDiff` override on the **AmmStorage proxy** (the contract whose
storage `getBalance()` reads). The `(iporPublicationFee | treasury<<128)` word was located by exact
value match at **slot 203** (stETH), the collateral word is **slot 202**, and that mapping was
confirmed by overriding slot 202 with a sentinel and re-reading `getBalance()[0]` through the real
contract (`0xabcdef123456789`, `[1..3]` unchanged ⇒ **CONFIRMED**). Overrides are call-scoped;
nothing is written on chain.

| step | call | result |
|---|---|---|
| baseline | `treasury.getLiquidityPoolBalance()` | `30,346,541,134,995,899,114` |
| mechanism | override `collatPF = float+maxWithdraw+1 = 31,418,311,394,371,814,237` | **REVERT** `SafeCast: value must be positive` |
| boundary | override `collatPF = lhs − rhs` (all other terms unchanged) | returns **0** (no revert) |
| cross-address | in the freeze state, `router.getIpTokenExchangeRate(stETH)` | **REVERT** `SafeCast: value must be positive` |
| cross-address | in the freeze state, `treasury.getLiquidityPoolBalance()` | **REVERT** `SafeCast: value must be positive` |
| control | no override, same block | `1,162,708,961,522,709,776` |

OBSERVED: the arithmetic is exactly as read in S5, the reverting selector is the OZ 4.x
`SafeCast` string (not an IPOR code), and the failure propagates **through the in-scope router
address**, so a frozen pool is observable from a scope-relevant entry point. `treasury.getAccruedBalance()`
also reverts in that state but with **empty revert data** — recorded as an OBSERVED quirk, not
interpreted (that selector answers `IPOR_012`-style behaviour elsewhere on this build).

This closes the half S5 called unproven. It does **not** create exploitability: the override state
is not reachable from any transaction (§4).

## 4. M-106 + M-107 (OBSERVED + INFERRED) — margin and reachability

**Freeze margin at the pin** (`float + maxWithdraw − Σ buckets`):

| pool | margin (asset) | share of `float + maxWithdraw` | what must happen |
|---|---|---|---|
| stETH | `30.346541134995899114` | **96.5887 %** | 30.3465 stETH of collateral/liquidation bucket must appear, **or** the AM leg must lose 96.6 % of its value |
| weETH | `0.486320372188819783` | **100.0000 %** | 0.4863 weETH of collateral bucket must appear (AM leg is empty, `maxWithdraw = 0`) |

**Writers of the subtracted terms (OBSERVED, static, runtime-matched source).** Five functions
touch `_balance`/`totalLiquidationDepositBalance`, and every one carries `onlyRouter`:

`updateStorageWhenOpenSwapPayFixedInternal` (5321), `updateStorageWhenOpenSwapReceiveFixedInternal`
(5338), `updateStorageWhenCloseSwapPayFixedInternal` (5354), `updateStorageWhenCloseSwapReceiveFixedInternal`
(5367), `updateStorageWhenTransferToTreasuryInternal` (5396), `updateStorageWhenTransferToCharlieTreasuryInternal`
(5381).

**EOA probes (OBSERVED):** `updateStorageWhenTransferToTreasuryInternal(1)` and
`updateStorageWhenTransferToCharlieTreasuryInternal(1)` from `0x…deadbeef` both revert with the
custom error `0x83849d95` carrying `deadbeef` and the string **`IPOR_008`**
(`CallerNotIporProtocolRouter`) — i.e. the router gate fires before any arithmetic. The open-swap
writer, called with a bare 4-byte selector, reverts with **empty** data (ABI decode failure, not a
gate observation — recorded as such, not used as evidence).

**Reachability chain (each link previously measured, re-used here):**
1. Raising `collatPF`/`collatRF`/`liqDeposits` needs a swap **open**. All **24** `openSwap*`
   selectors — `{stETH, USDC, USDT, DAI} × {pay, receive} × {28, 60, 90}d` — are paused and the
   pause check fires before ABI decoding (S31/M-099, M-101). No open swap exists anywhere
   (`getBalancesForOpenSwap()` = 0 on stETH/USDC/USDT, S23/M-071), so no close or liquidation path
   has an object to act on either.
2. `treasury`/`iporPublicationFee` buckets only move through the two `onlyRouter` transfers above,
   which are reached only via `transferToTreasury`/`transferToCharlieTreasury`, gated in
   `AmmGovernanceService` for an EOA (`IPOR_404`/`IPOR_406`, S13/M-022, S11/M-019) and reachable
   only by the owner.
3. The left-hand side cannot be pushed down by a third party: `maxWithdraw(treasury)` equals
   `convertToAssets(shares)` **to the wei** at this pin (gap 0), so draining vault liquidity does
   not move the pool's valuation (M-077 + re-measured here); `float` only moves through
   provides/redeems/rebalances, which transfer value in and out together.
4. The legacy USDC/USDT treasuries have **no** `getLiquidityPoolBalance()` (S6/M-010), so this
   exact freeze does not exist on them; their analogue (`AmmLib.getAccruedBalance`) requires an AM
   loss larger than the whole AM position (S12/M-020) and is closed.

**INFERRED:** reachability of the `toUint256` freeze from an unprivileged actor is **REFUTED** in
the current deployment state. S5's HYPOTHESIS is resolved into: mechanism = OBSERVED, reachability
= REFUTED. Freeze class **CLOSED** (DoS-only even if reached; program forbids DoS against project
assets).

**Falsification triggers (re-open this file if any becomes true):**
- any bucket writer loses `onlyRouter`, or a new storage impl appears (watch §1's 9 slots);
- any `openSwap*` selector is unpaused, or `getBalancesForOpenSwap()` returns non-zero;
- `maxWithdraw(treasury) < convertToAssets(shares)` on any pool (vault change), or an actual AM loss
  > 96.6 % of the stETH leg;
- a legacy treasury gains a `toUint256`-style liquidity-pool getter.

## 5. Repro

```bash
python3 findings/harness/freeze-margin-mechanism-probe.py            # latest block
python3 findings/harness/freeze-margin-mechanism-probe.py 26711146   # this pin
# source excerpt of the runtime-matched storage impl:
curl -s "https://sourcify.dev/server/v2/contract/1/0x95257efe3ab9d36969d0014553eafcdca594a281?fields=sources" \
  | python3 -c "import json,sys;print(json.load(sys.stdin)['sources']['AmmStorageBaseV1.sol']['content'])" > AmmStorageBaseV1.sol
```

METHOD notes for later ticks (binding):
- a `stateDiff` override must name the **contract whose storage is read** (the storage proxy) and
  the **exact slot**; assume nothing about layout — locate the packed word by value, then prove the
  mapping with a sentinel override;
- `getBalance()` field order differs between `AmmStorageBaseV1` (BaseV1 pools) and the legacy
  `AmmStorage`; never copy labels between them;
- `SafeCast: value must be positive` (selector-less OZ 4.x string) is the freeze fingerprint, and it
  is visible from the router, not just the treasury.
