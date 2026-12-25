# S21 — IPOR_304 / liquidity-cap provenance (+ a legacy-route anomaly) — 2026-12-25

Scope: in-scope router `0x16d104009964e694761C0bf09d7Be49B7E3C26fd` and the legacy pools
service it delegatecalls. Read-only: `eth_call`, `eth_getStorageAt`, `eth_getCode`,
`debug_traceCall` (callTracer). No transaction, no fork, no mainnet write.

Raw: `findings/snapshots/20261225T0350Z/` (`pools-service.json` = Sourcify source of
`0x912AE5D9…f337`, `pools-abi.json`, `cap-probe.raw`).
Harness: `findings/harness/ipor304-cap-probe.py`.

## Falsifiable claims under test

- **H1 (M-055)** "USDC/USDT are at their liquidity cap, so any deposit reverts `IPOR_304`"
  is reproducible from the live configuration.
- **H2** the legacy deposit ceiling is `cfgMax = maxLiquidityPoolBalance * 1e18` and is
  reachable (i.e. a deposit large enough does hit `IPOR_304`, a smaller one does not).

---

## M-058 — the cap formula and the real numbers (OBSERVED)

`AmmPoolsService._provideLiquidity` (Sourcify `exact_match`, `0x912AE5D9…f337`, 21,056 B)
passes the cap as **wad**:

```solidity
// AmmPoolsService.sol:232
IAmmStorage(poolCfg.ammStorage).addLiquidityInternal(
    beneficiary, wadAssetAmount, uint256(ammPoolsParamsCfg.maxLiquidityPoolBalance) * 1e18);
```

```solidity
// AmmStorage.sol:244-252 (legacy impl 0x91c35e8e / 0x622827f7, unchanged)
function addLiquidityInternal(address account, uint256 assetAmount, uint256 cfgMaxLiquidityPoolBalance) external onlyRouter {
    require(assetAmount > 0, AmmErrors.DEPOSIT_AMOUNT_IS_TOO_LOW);
    uint128 newLiquidityPoolBalance = _balances.liquidityPool + assetAmount.toUint128();
    require(newLiquidityPoolBalance <= cfgMaxLiquidityPoolBalance, AmmErrors.LIQUIDITY_POOL_BALANCE_IS_TOO_HIGH);
    _balances.liquidityPool = newLiquidityPoolBalance;
}
```

`AmmConfigurationManager.getAmmPoolsParams` is an **internal library** read, so it resolves
against the *executing* contract's storage — the router's, because the service only ever runs
as a delegatecall target. Live reads at pin 26,704,799:

| storage holder | slot `keccak256(asset,1000008)` | decoded (max, threshold, ratio) |
|---|---|---|
| router `0x16d1…26fd` USDC | — | (500,000,000 ; 50 ; 500) |
| router USDT | — | (500,000,000 ; 50 ; 500) |
| pools service `0x912AE5D9…` USDC/USDT | — | (0 ; 0 ; 0) — expected: the service holds no config of its own |

So `cfgMax = 500,000,000 * 1e18 = 5e26` wad = **500,000,000 USDC**, against a stored
`_balances.liquidityPool` of **91,357.971575726726 USDC** (`getBalance()` word 2, identical to
S12 to the wei; USDT 16,872.119761555878 vs `cfgMax` 5e26).

**INFERRED:** headroom ≈ **499,908,642 USDC / 499,983,127 USDT**. `IPOR_304` cannot fire for
any amount a caller could actually fund. H1 is **not** reproducible from configuration;
M-055 is confirmed on the config side. The standing brief line "USDC and USDT pools are at
their liquidity cap (IPOR_304 on any deposit)" is wrong as a statement about the cap.

## M-059 — the legacy route does not reach the cap check at all (OBSERVED)

The decisive measurement is not the cap, it is that the call never gets there. Traces at
pin 26,704,776 (also reproduced at 26,703,288 = S6/M-012's pin and 26,703,979 = S17's pin):

```
CALL         eoa -> 0x16d10400…  used=42298  revert  "Address: low-level delegate call failed"
  DELEGATECALL router -> 0xcc735caf…(router impl) used=16005 revert same
    DELEGATECALL router -> 0x912ae5d9…(pools svc)  used=249   revert  output=0x  (EMPTY)
```

249 gas is less than one cold `SLOAD` (2,100): the service reverts before touching storage,
with **empty returndata** — which is exactly why the router surfaces OZ's
`Address: low-level delegate call failed` instead of an IPOR error string. Same result for
`provideLiquidityUsdc`, `provideLiquidityUsdt`, `provideLiquidityDai` and
`redeemFromAmmPoolUsdc` (all four selectors are present in the service's dispatcher as
`PUSH4` constants: `e8bd543f`@75, `d800fe8f`@64, `4cac99d0`@116, `4e854bd9`@127).

Direct calls to the service with the same calldata revert with empty data after
**21,760–21,940 gas, no sub-calls, amount-independent** (amount 0, 1 and 1e18 all give the
same frame gas) — a second, deeper empty revert in the non-delegatecall context.

Control that the same address and the same dispatch work:

| probe | result |
|---|---|
| `getAmmPoolServiceConfiguration(USDC)` via router **and** directly | returns `(0xA0b8…eB48, 6, ipToken 0x7c0e72f4…1a88, storage 0xB3d1…4ba5, treasury 0x13700035…7dc9, AM 0x43Ee…7cA2)` |
| `getAmmPoolServiceConfiguration(0)` | `IPOR_017` (data-bearing revert) |
| `iporOracle()` direct | `0x421C69EA…6876` |
| `router` slot 1000002 (paused) / 1000004 (reentrancy) | `0` / `1` |
| `RouterFunctionPaused[provideLiquidityUsdc / Usdt / redeemUsdc]` | `0` / `0` / `0` |

Every state read the legacy path needs is healthy: storage proxies still point at the S12
impls (`0x91c35e8e` USDC / `0x622827f7` USDT), `getBalance()` matches S12, `getSoapIndicators()`
is all-zero, `oracle.calculateAccruedIbtPrice(USDC, now)` returns
`0x1154379e5264c4a5`, `AM.maxWithdraw(treasury)` returns `0x1514ca7b60`,
`ipUSDC.totalSupply()` returns `0xedd5bdb119df2c45b1e`.

## M-060 — cause: UNKNOWN, and it contradicts two earlier measurements (OBSERVED)

- S6/M-012 recorded `IPOR_304` for `provideLiquidityUsdc(deadbeef, 1e18)` **through this same
  router** at pin 26,703,288, and a monotone ceiling at ≈4.999e14 wad.
- S17 recorded a full-drain of every legacy LP holder through `redeemFromAmmPoolUsdc` on a
  fork pinned at 26,703,979.

Both are incompatible with the 249-gas empty revert measured **at those same pins**. One of
the two is wrong; the difference is not state, it is call shape. Candidates, ranked:

1. **The earlier probes did not go through the router fallback.** `cast call` with an
   explicit `--from` and a block tag behaves exactly like my `eth_call`, so this is the
   weakest candidate, but it is the only one that reconciles the data without a code change.
2. The deployed build of `0x912AE5D9…` differs from the Sourcify `exact_match` source used
   here in a way that puts a context-dependent guard (a warm-slot read of router storage, or
   a bare `require`) in front of `_provideLiquidity`. A guard that passes when
   `address(this) == service` and fails when `address(this) == router` is not something the
   verified source contains.
3. `debug_traceCall` on `eth.drpc.org` mis-reports the inner frame. Ruled out for the gas
   figure: plain `eth_call` on `eth.ethereum-rpc.publicnode.com` returns the identical
   `Address: low-level delegate call failed` error, and the direct call's gas is stable
   across three amounts.

This is an **anomaly report, not a vulnerability**. Nothing is claimed as payable:
a route that reverts sends no funds anywhere, and the tokens stay in the legacy treasury /
AM vault.

## M-061 — why it matters if it is real (HYPOTHESIS, explicitly not claimed)

If the legacy provide/redeem selectors are genuinely dead for every caller, the LP capital in
the two legacy pools (stored LP 91,357.97 USDC + 16,872.12 USDT, of which 2,750.21 / 751.22
is float and the rest sits in the out-of-scope AM vaults) would have no protocol exit path,
i.e. a permanent freeze of ~$108k. That is a severity-1 class impact and it is **not** what
the evidence supports yet, because S17 drained those pools on a fork at 26,703,979. Until the
two results are reconciled, treat the freeze as UNKNOWN.

## Next unit of work (queued, one tick)

`s2y_legacy_route_reconcile`: re-run S17's exact redeem sequence (anvil fork, fresh pin,
impersonated holder, `cast send` to the router) and, in the same session, the exact
`cast call --from …` provide probe of M-012. Three outcomes:
(a) both reproduce their old results → my `eth_call`/JSON-RPC route differs from `cast`, and
the finding is a method bug in this tick, closed as no-finding;
(b) both revert empty → the legacy routes are dead now and were alive then; bisect the pin
to find the block where behaviour changed (`eth_call` at 26,703,979 … latest is archive-only
on publicnode, so use `eth.drpc.org`, which served historical `debug_traceCall` fine);
(c) redeem works, provide does not → isolate to the provide branch.

Method traps recorded this tick (binding):
- `int(word,16)` accepts a leading `0x`, but slicing a `0x`-prefixed hex string in 64-char
  chunks silently shifts every word by one byte (my first read produced `lp=0` and a garbage
  `vault`). Strip `0x` before chunking. Same class of error as M-056(a).
- An ABI-encoded address argument is 24 zero *hex chars* + 40 address chars = 64. `"0"*24 +
  "deadbeef"` is 32 chars and produces `Address: low-level delegate call failed` for a reason
  that has nothing to do with the protocol.
- `ethereum-rpc.publicnode.com` now refuses archive `eth_call` ("Archive requests require a
  personal token"); recent pins still work. `eth.drpc.org` serves historical
  `debug_traceCall` with `callTracer` but rejects the struct logger (HTTP 400).
