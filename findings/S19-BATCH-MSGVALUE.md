# S19 — `batchExecutor` msg.value accounting (s2v) — value-bounded; the batch refund IS a second lock-release point

Stage: s2v_batch_msgvalue_poc · tick 2026-12-25T03:02Z–03:35Z · **READ-ONLY**
(anvil fork of `https://ethereum-rpc.publicnode.com`, `eth_call`/`eth_getBalance`; no mainnet transaction signed)
Fork pin **26,704,570** (live head 26,704,578 at start of tick) · router proxy `0x16d10400…`, stETH service
`0xcd96BA89…`, weETH service `0x6966defb…` (all Sourcify `match`, solc 0.8.26)
Harness: `findings/harness/batch-msgvalue-probe.sh` (self-contained: builds a probe contract, forks, runs A–E)
Raw: `findings/snapshots/20261225T0306Z/batch-msgvalue.raw` (authoritative A–E run),
`findings/snapshots/20261225T0306Z/batch-msgvalue-E.raw` (same run, E section),
`findings/snapshots/20261225T0305Z/batch-msgvalue-modes45.raw` (superseded run, kept as the trap artifact
for trap 1/2)

`batchExecutor` was the last in-scope entry point never executed on a fork. Verdict: **value is
balance-bounded, no finding** — plus one correction to S18/M-043 (the batch path *does* offer a
lock-release point, in its own ETH refund callback).

---

## 0. Code under test (OBSERVED, Sourcify `match`, impl `0xcc735caf…`)

```solidity
function batchExecutor(bytes[] calldata calls) external payable nonReentrant returns (bytes[] memory) {
    for (uint256 i; i != length; ) {
        implementation = _getRouterImplementation(bytes4(calls[i][:4]), BATCH_OPERATION);
        returnData[i] = implementation.functionDelegateCall(calls[i]);   // raw delegatecall, no _delegate
        unchecked { ++i; }
    }
    _returnBackRemainingEth();   // once, after the loop
    return returnData;
}
```

Every item is a delegatecall, so **each item sees the full batch `msg.value`** while the only real funding is
the router's ETH balance. Two in-scope items validate `msg.value`:

| item | check | what it actually validates in a batch |
|---|---|---|
| `AmmPoolsServiceStEth.provideLiquidityEth(b,ethAmount)` | `require(msg.value > 0)` | the batch total, not this item's funding |
| `AmmPoolsServiceWeEth.provideLiquidity(weEth, ETH, b, amount)` | `if (msg.value != inputAssetAmount) revert WrongAmount(IPOR_006)` | the batch total vs this item's amount |

Both then spend from `address(this).balance` (`IStETH.submit{value: ethAmount}`, ether.fi deposit), so the
falsifiable question is whether an item can be credited for ETH it did not supply.

---

## M-047 — over-funding is deposited, not double-counted (OBSERVED, A)

`batchExecutor([provideLiquidityEth(b1,1e17), provideLiquidityEth(b2,1e17)])`, `msg.value = 2e17`:

| measure | value |
|---|---|
| status | `0x1` |
| ipstETH minted to b1 | `86,039,391,014,432,866` |
| ipstETH minted to b2 | `86,039,391,014,432,866` (identical — same block, same rate) |
| router ETH after | `0` |
| caller ETH delta | `−2.000034871996213966e17` = 0.2 ETH + 34.87e12 wei gas |
| refund | none (the two items consumed the whole balance) |

Each item consumed 0.1 ETH of the batch value exactly once; no refund was due, none was made.

## M-048 — under-funding reverts atomically (OBSERVED, B/C1/C2 — exact revert data via `cast call`)

| case | batch | result |
|---|---|---|
| B | `msg.value 1e17`, two `provideLiquidityEth(1e17)` | revert `StEthSubmitFailed(1e17, "IPOR_338")`; ipstETH mint 0, router ETH 0 |
| C1 | `msg.value 1e17`, [`provideLiquidity(weETH,ETH,1e17)`, `provideLiquidityEth(1e17)`] | revert `StEthSubmitFailed(1e17, "IPOR_338")` — the weETH item passed `msg.value == amount`, spent the 1e17, then Lido had nothing to submit |
| C2 | `msg.value 1e17`, [`provideLiquidityEth(1e17)`, `provideLiquidity(weETH,ETH,1e17)`] | revert `Address: low-level delegate call failed` (OZ `Address` wrapper around the ether.fi deposit failing with an empty router balance) |

All three are whole-transaction reverts: `msg.value` is never partially consumed across items, and no
half-applied mint survives.

## M-049 — the refund is the true remainder (OBSERVED, D)

`msg.value = 2e17`, items `[provideLiquidityEth(1e17), provideLiquidityEth(5e16)]`:
status `0x1`, total mint `129,059,086,534,266,892` (0.15 ETH of value), caller ETH delta
`−1.50029589012678810e17` (0.15 ETH + gas), **0.05 ETH refunded** to `msg.sender`, router ETH `0`.
So `_returnBackRemainingEth()` pays out `balance − Σ consumed`, not the whole balance and not `msg.value`.

## M-050 — the batch refund callback IS a lock-release point (OBSERVED, E) — corrects S18/M-043

S18/M-043 concluded that the batch path offers no release point because items are raw delegatecalls. That is
true for view *items*, but `_returnBackRemainingEth()` runs **inside** `batchExecutor` (i.e. with the batch's
`nonReentrant` lock held) and calls `msg.sender` — the same attacker-controlled frame as in M-041, one path
later. Probe: `run(1e17)` forwards `msg.value = 1.1e17` to `batchExecutor([provideLiquidityEth(probe,1e17)])`,
so `receive()` is entered by the 0.01 ETH refund. Fresh probe deployment **per mode** (see the trap below).

| mode | first action inside `receive()` | viewOk | nested `provideLiquidityEth(probe,0.005)` | probe ipstETH |
|---|---|---|---|---|
| 2 control | none — straight to the nested call | n/a | **revert `IPOR_016`** (lock held) | 86,039,391,031,215,204 (outer item only) |
| 6 attack | routed view `getIpTokenExchangeRate(stETH)`, gas-capped 300k | true (`1.1622e18`) | **success** | 90,341,360,582,775,964 |
| 1 attack | same view, uncapped (18.7M available) | true (`0x10212bcdf3431099`) | **success** | 90,341,360,582,775,964 |

`90,341,360,582,775,964 − 86,039,391,031,215,204 = 4,301,969,551,560,760` ipstETH for the nested 0.005 ETH —
i.e. the nested call is an ordinary, correctly priced provide, executed with the batch's lock free while the
outer `batchExecutor` frame is still on the stack.

**Impact: none.** The refund happens after the loop (code order, M-043), so no item is mid-update when the
lock is released; the nested call sees fully settled treasury/storage/ipToken state. Same conclusion as
M-044 for the fallback path. Recorded because route symmetry must not be assumed: the guard defect is
reachable through **both** refund sites (fallback `_delegate` and `batchExecutor`), and only the fallback
path's reachability had been measured before this tick.

---

## Harness traps (binding for later ticks)

1. **A latch in the probe silently skips the attack arm.** My first probe set `seen = true` on the first
   refund and never reset it, so in a single anvil session modes 3/2/1 ran against the same contract and
   only the *first* mode ever executed the callback logic — the three modes reported byte-identical gas
   values (`gasAfterView 103662` three times). Fix: reset all counters at the top of `run()` **and** deploy a
   fresh probe per A/B case. Any A/B whose two arms report identical gas is a skipped arm, not a negative result.
2. **Never `staticcall` into the router from the callback.** The view branch still runs `_nonReentrantAfter()`
   (SSTORE), which is illegal in a static context: the probe's `ROUTER.staticcall(view)` consumed the whole
   forwarded gas (18.7M → 0.58M) and returned `false` with empty data. The same call as `ROUTER.call(view)`
   costs ~150k and succeeds. A `staticcall` "failure" here is an artifact, not protocol behaviour.
3. **`cast call --from X --value V` is the cheapest exact-revert probe**: it returns the custom-error bytes
   (`0xded1634e` = `StEthSubmitFailed(uint256,string)`) without mining a tx. Use it for every case that is
   *expected* to revert; keep `cast send` for the cases that must produce state.
4. Foundry 1.5.1 rebuilt from the release tarball this tick (sandbox is ephemeral):
   `curl -sL .../v1.5.1/foundry_v1.5.1_linux_amd64.tar.gz | tar xz -C ~/.foundry/bin`.

---

## Verdict

`s2v_batch_msgvalue_poc` **CLOSED, no finding**. `batchExecutor` cannot create or duplicate value: each item
can only spend ETH that exists, over-funding is returned as the exact remainder, under-funding reverts the
whole batch. The one new structural fact is M-050: the batch's ETH refund is a second lock-release point
(no state advantage, informational). With this, **every in-scope entry point has now been executed on a
fork** — the remaining surface is static-only (out-of-scope dependencies) and the archive-RPC blocker (M-008).
