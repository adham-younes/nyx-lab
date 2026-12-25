# S13 — IporProtocolRouter static review (M-022, M-023, M-024)

Tick: 2026-12-25T01:00Z · read-only (eth_call + local anvil fork; no mainnet transaction)
Target: in-scope `IporProtocolRouterProxy` `0x16d104009964e694761C0bf09d7Be49B7E3C26fd`
Impl: `0xcc735caf5354415308dbd826e9734a70b69461d6` (Sourcify `match`, solc 0.8.26+commit.8a97fa7a, name
`IporProtocolRouterEthereum`) — this is the last in-scope contract whose logic had not been read end-to-end.

## 0. Live binding at pin 26,703,890 (OBSERVED)

```
$ cast storage 0x16d1…26fd 0x360894a1…2bbc     -> 0x…cc735caf5354415308dbd826e9734a70b69461d6
$ cast storage 0x16d1…26fd 0                    -> 0x…01      (Initializable consumed)
$ cast storage 0x16d1…26fd 1000000              -> 0x…d92e9f039e4189c342b4067cc61f5d063960d248
$ cast storage 0x16d1…26fd 1000001              -> 0x…00      (no appointed owner pending)
$ cast storage 0x16d1…26fd 1000004              -> 0x…01      (reentrancyStatus = _NOT_ENTERED)
$ cast call   0x16d1…26fd "paused(bytes4)(uint256)" <sel> -> 0 for provideLiquidityStEth,
   provideLiquidity(address,address,address,uint256), provideLiquidityUsdc, redeemFromAmmPoolStEth,
   openSwapPayFixed28daysStEth, transferToTreasury, closeSwapsStEth
```

Router storage ids are fixed slots `1_000_000 + enum` (`StorageLibBaseV1`): Owner 1000000, AppointedOwner 1000001,
Paused 1000002 (declared, no getter, unused), PauseGuardian 1000003, ReentrancyStatus 1000004,
RouterFunctionPaused 1000005, …, AssetServices 1000012. The router is UUPS; `_authorizeUpgrade` is `onlyOwner`.
Raw: `findings/snapshots/20261225T0100Z/router-state.raw`.

## 1. M-022 — dispatch census: every routed selector is either router-locked, router-owner-gated, or a pure view (OBSERVED)

Mechanical census (not prose): `findings/harness/router-dispatch-census.py <sourcify-src>` parses
`_getRouterImplementation`, splits on top-level `} else if (`, and classifies each branch by the presence of
`_nonReentrantBefore()` / `_onlyOwner()`. Output `findings/snapshots/20261225T0100Z/router-dispatch-census.tsv`:

| guard in the dispatch branch | selectors |
|---|---|
| `_nonReentrantBefore()` (router sets the lock before the delegatecall) | 60 |
| `_onlyOwner()` | 16 |
| neither (view/lens only) | 34 |
| **state-changing with neither** | **0** |
| total | 110 (110 distinct) |

So no state-changing selector is reachable through the fallback without either the router reentrancy lock or the
router owner check. The 34 unguarded selectors are all lenses (`getAmmBalance`, `getSoap`, `getIpTokenExchangeRate`,
`getPwTokenExchangeRate`, `getClosingSwapDetails`, …) plus 4 governance *view* getters.

**Dispatch-gate asymmetry worth recording (not a bug, already measured):** `transferToTreasury` and
`transferToCharlieTreasury` are in the `_nonReentrantBefore()` group, **not** in the `_onlyOwner()` group — the router
does not gate them. They are gated inside `AmmGovernanceService` instead; M-009 measured `IPOR_404` /
`IPOR_406` for an unprivileged caller, and `batchExecutor` smuggling was measured `IPOR_404`. Consistent, so the
gate is not missing, only relocated. (The owner group — `setAmmPoolsParams`, `setMessageSigner`, `setAssetServices`,
`deposit/withdrawFromAssetManagement`, `addSwapLiquidator`, … — is `_onlyOwner()` **without** the router lock; owner-only,
so no attacker exposure.)

## 2. M-022b — `_delegate` releases the reentrancy lock unconditionally (OBSERVED code, HYPOTHESIS impact)

```solidity
function _delegate(address implementation) private returns (bytes memory) {
    bytes memory returnData = implementation.functionDelegateCall(msg.data);
    _returnBackRemainingEth();      // sends the router's WHOLE ETH balance to msg.sender when status == ENTERED
    _nonReentrantAfter();           // unconditional: resets the shared lock even if this branch never set it
    return returnData;
}
```

`_nonReentrantAfter()` runs for **every** fallback call, including the 34 view branches that never called
`_nonReentrantBefore()`. Therefore any caller that reaches the router while the lock is held can release it by
calling a routed view selector. The only attacker-controlled frame that executes while the lock is held is the ETH
refund callback (`msg.sender.call{value:}("")` inside `_returnBackRemainingEth`), i.e. after the service call has
already returned — no protocol state is mid-update at that point.

- OBSERVED: the code shape above (deployed source, Sourcify match).
- HYPOTHESIS: guard defeat is reachable from a contract caller's `receive()` (call a view selector → lock cleared →
  call a state-changing selector without `IPOR_009`/`REENTRANCY`), but it yields no state advantage because the
  outer service frame has already completed.
- UNKNOWN (not measured): no PoC built. Not claimed as a finding. Would become exploitable the day a routed service
  makes an attacker-controlled external call mid-state; the correct fix is to move `_nonReentrantAfter()` behind a
  "did I take the lock" flag (the same pattern OZ uses in `_reentrancyGuardEntered`).

## 3. M-023 — the router validates *nothing* the services rely on (OBSERVED code + fork measurement)

The router's only checks are the pause flag and `_onlyOwner()`. It performs **no** validation of `poolAsset`,
`inputAsset`, `beneficiary`, `amount > 0`, or `msg.value`; it does not enforce `beneficiary == msg.sender` on
provide/redeem, and it never inspects the service's own state. Everything is delegated to the implementation.

The weETH branch routes `provideLiquidity(address poolAsset, address inputAsset, address beneficiary, uint256)` to
`AmmPoolsServiceWeEth` (`0x6966defb920d4d0aa8886feddc7f84e1b1c5a318`, Sourcify `match`, solc 0.8.26). That service
does validate the pair (`UnsupportedAssetPair(IPOR_ASSET_NOT_SUPPORTED, poolAsset, inputAsset)` for anything other
than weETH×{weETH, eETH, ETH, WETH}) and `inputAssetAmount != 0`. So the validation exists — one layer down.

**Measured behaviour of the ETH path on a fork (OBSERVED).** `_depositEthToEethLiquidityPoolExternal` credits the
caller with `IEEthLiquidityPool.getTotalEtherClaimOf(iporProtocolRouter)` — the router's **whole** eETH claim, not the
delta — then `_wrapEethToWeEth` wraps that whole claim and `_provideLiquidityWeEthToAmmPoolWeEth` mints ipweETH for
`weEthFrom == router` by `safeTransfer` from the router's own balance.

```
$ bash findings/harness/weeth-generic-provide-probe.sh            # anvil fork, pin 26,703,888
baseline provide: OK
ipweETH(B) after 0.1 ETH provide = 81164939487462887            # 0.08116 ipweETH for 0.1 ETH
eeth deposit: OK ; eETH(A) = 999999999999999998
eETH donation to router: OK ; router eETH after donation = 999999998999999998
second provide: OK
ipweETH(B) after second 0.1 ETH provide = 973979273037905250
delta minted for the same 0.1 ETH = 892814333550442363          # 11× the baseline
router eETH after second provide = 1 ; router ETH = 0
```

So a 1 eETH balance sitting in the router is **captured in full by the next caller of the ETH (or WETH) provide
path**: the same 0.1 ETH deposit minted 0.8928 ipweETH instead of 0.0812, and the router's eETH went back to 1 wei.
This is the same whole-balance-credit class as M-017 (`_depositEth` credits `balanceOf(address(this))`).

Why it is **not payable**:
- OBSERVED: the router holds 1 wei of eETH at pin 26,703,886/888 — rounding dust that survives every call; no
  in-protocol flow leaves a spendable eETH balance behind (the ETH/WETH paths deposit and consume the whole claim
  inside one call; the eETH path wraps exactly `inputAssetAmount` from the caller).
- INFERRED: the only way to create the pre-existing balance is an out-of-band `eETH.transfer` **to the router**, i.e.
  a donor losing their own funds. An attacker cannot make a third party's legitimate deposit strand eETH, and
  donating to capture your own donation is value-neutral.
- The same fork run shows the router refunds ETH to 0 after each payable call, i.e. the M-017 refund path is intact
  on this branch too.

Verdict: **no finding**; recorded because the router (in scope) is the contract that makes the weETH service's
generic entry point reachable, and the whole-claim credit is a measured property of that reachable path.

## 4. Class verdict

- Router dispatch: 110/110 selectors classified, **0 unguarded state-changing** paths (M-022).
- Router validation: none of its own; the delegated services validate — measured for the weETH generic provide
  (M-023), and previously for governance (M-009) and pools (M-011/M-016).
- Two defence-in-depth weaknesses recorded, neither payable: the unconditional `_nonReentrantAfter()` in `_delegate`
  (§2) and the whole-balance eETH credit in the weETH ETH/WETH path (§3).
- With this, **all 11 in-scope addresses' deployed logic has been read**: 3 IpTokens (S11), 2 legacy treasuries +
  2 legacy storages + 1 BaseV1 storage (S12), 2 BaseV2 treasuries (S11/M-019), router (this file).

Remaining non-static leads unchanged: swap-driven rate depression (needs an EIP-712 `messageSigner` signature) and
cross-version storage layout (needs an admin upgrade).
