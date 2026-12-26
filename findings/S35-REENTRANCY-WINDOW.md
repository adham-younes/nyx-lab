# S35 — reentrancy-window PoC: M-022b's "guard defeat" is reachable and buys nothing

Tick 2026-12-26T02:10Z · stage `s10_reentrancy_window` · mode = **post_window_readonly**
(no gate op, no mainnet transaction; local anvil fork only).

This closes the last **UNKNOWN** left open in the engagement: S13 §2/M-022b ("`_delegate` releases the
shared reentrancy lock unconditionally … guard defeat is reachable from a contract caller's `receive()`")
was recorded from code shape only, with **no PoC built**. It now has one.

## 0. Object under test (OBSERVED, deployed source)

`IporProtocolRouter` proxy `0x16d104009964e694761C0bf09d7Be49B7E3C26fd` → impl
`0xcc735caf5354415308dbd826e9734a70b69461d6` (Sourcify `match`, solc 0.8.26; fetched this tick from
`sourcify.dev/server/v2/contract/1/0xcc735caf…?fields=sources,compilation`, 43 files).

```solidity
// contracts/router/IporProtocolRouterAbstract.sol
fallback(bytes calldata input) external payable returns (bytes memory) {
    return _delegate(_getRouterImplementation(msg.sig, SINGLE_OPERATION));
}
function _delegate(address implementation) private returns (bytes memory) {
    bytes memory returnData = implementation.functionDelegateCall(msg.data);
    _returnBackRemainingEth();          // posts address(this).balance to msg.sender IF status == ENTERED
    _nonReentrantAfter();               // unconditional: also for the 34 view branches that never locked
    return returnData;
}
function _returnBackRemainingEth() private {
    uint256 routerEthBalance = address(this).balance;
    if (routerEthBalance > 0) {
        if (StorageLibBaseV1.getReentrancyStatus().value == _ENTERED) {
            (bool success, ) = msg.sender.call{value: routerEthBalance}("");
            if (!success) revert(IporErrors.ROUTER_RETURN_BACK_ETH_FAILED);
        }
    }
}
```

`_getRouterImplementation` takes the lock (`_nonReentrantBefore()`, error string `IPOR_016`) **only** for
the single-operation state-changing selectors; the lens/view selectors return without locking. The
router's own functions (`paused(bytes4)`, `owner()`, `batchExecutor`) never enter `_delegate`.

Consequence (the mechanism, OBSERVED in code): a *successful* fallback call always ends with
`_nonReentrantAfter()`, so any routed call — including a pure view — resets the lock. The only
attacker-controlled frame that executes while the lock is held is the ETH refund callback
(`msg.sender.call{value:}("")`), which runs **after** the service call has returned.

## 1. Method (READ-ONLY: local fork, no mainnet transaction)

Harness: `findings/harness/router-reentrancy-window-probe.sh` (drives)
+ `findings/harness/ReentrancyProbe.sol` (attacker contract, compiled on the fly with solc 0.8.26).

* fork: `anvil --fork-url https://ethereum-rpc.publicnode.com --fork-block-number <pin>`, anvil 1.11.0;
  final run pinned at block **26,711,431**.
* fresh key per run + `anvil_setBalance` (M-027: never use anvil default accounts for ETH-delta tests).
* each case is self-contained: `attack(mode, amount=0.1 ETH, park=0.2 ETH)` parks 0.2 ETH in the router
  inside the same tx, then calls `provideLiquidityEth(probe, 0.1 ETH)` with `msg.value = 1 wei`. The
  service submits 0.1 ETH to Lido, 0.1 ETH remains on the router, and `_returnBackRemainingEth()` posts
  it to the probe → `receive()` runs while `reentrancyStatus == ENTERED`. Exactly one callback per case.

Probe `receive()` behaviour per mode, then a nested call through the router:

| mode | pre-call inside `receive()` | nested call |
|---|---|---|
| 0 | — | `redeemFromAmmPoolStEth(this, 1)` |
| 1 | routed view `getIpTokenExchangeRate(stETH)` | `redeemFromAmmPoolStEth(this, 1)` |
| 2 | native view `paused(0xdeadbeef)` | `redeemFromAmmPoolStEth(this, 1)` |
| 3 | routed view `getIpTokenExchangeRate(stETH)` | `provideLiquidityEth(this, 0.1 ETH)` with 0.1 ETH |
| 4 | unrouted selector `unroutedProbeSelector()` | `redeemFromAmmPoolStEth(this, 1)` |

## 2. M-115 (OBSERVED) — result matrix, block 26,711,431

Raw: `findings/snapshots/20261226T0210Z/router-reentrancy-window.raw`
probe `0x83dBdDF883fc1cA81CCD144B8E3855a0bec043A5`, actor `0xC347beA4626660F05A767B0e56F439FA9F9F5816`.

| mode | callbacks | pre-call ok | nested ok | nested revert data | decoded |
|---|---|---|---|---|---|
| 0 | 1 | n/a | false | `0x08c379a0…49504f525f303136` | `Error("IPOR_016")` |
| 1 | 2 | true | **true** | `0x` | success |
| 2 | 3 | true | false | `0x08c379a0…49504f525f303136` | `Error("IPOR_016")` |
| 3 | 4 | true | **true** | `0x` | success |
| 4 | 5 | false (`0x08c379a0`, source string `IPOR_012`) | false | `0x08c379a0…49504f525f303136` | `Error("IPOR_016")` |

* mode 0 — with the lock held, the nested state-changing call is rejected by the router guard: **`IPOR_016`**.
  Positive control that the callback really does run inside a locked frame.
* mode 1 — **the guard is gone** after one routed *view* call: the same nested `redeemFromAmmPoolStEth`
  executes (`nestedOk = true`, empty return data).
* mode 2 — a *native* router view (`paused(bytes4)`) does not release the lock: still `IPOR_016`. This is
  the discriminator: it is not "any call", it is "any call routed through the fallback".
* mode 4 — an *unrouted* selector reverts inside `_getRouterImplementation`, i.e. before `_delegate` is
  even entered, so the lock survives (`IPOR_016` on the nested call). `0x08c379a0` = `Error(string)`;
  the string is `IporErrors.ROUTER_INVALID_SIGNATURE = "IPOR_012"` (OBSERVED source; the payload bytes
  were not decoded — INFERRED).
* router ETH residue after every case: **0 wei** (`_returnBackRemainingEth` swept it); probe ETH fell by
  exactly 0.1 ETH per provide (4.9 → 4.8 → 4.7 → 4.5 → 4.4 ETH, mode 3 = 0.2 ETH for two provides).

## 3. M-116 (OBSERVED + INFERRED) — exact reachability statement

OBSERVED: guard defeat is reachable from a contract caller's `receive()` during the ETH refund, by
calling any **routed** selector (`IPOR_016` vs success). INFERRED from the source: the release is
`_nonReentrantAfter()` in `_delegate`, so it requires the delegatecall to *return*; a revert in
`_getRouterImplementation` (unrouted, or paused selector, `IPOR_015`) aborts before `_delegate`, and
native functions never reach it. That is consistent with modes 2 and 4.

So M-022b's HYPOTHESIS is **CONFIRMED as a mechanism** (previously UNKNOWN/untested).

## 4. M-117 (OBSERVED) — the defeat buys nothing

* The nested provide is priced exactly like the outer one. ipstETH minted per 0.1 ETH of value:
  mode 0 `86,006,074,610,823,643`; mode 2 `86,006,074,627,668,050`; mode 4 `86,006,074,644,375,626`;
  mode 3 total `172,012,149,272,098,014` = 2 × `86,006,074,636,049,007` (outer + nested provide in the
  same tx). The single-provide spacing is `8.42e9 wei/block` ≈ the AM vault fee (S25/M-034), i.e. pure
  time drift, not a pricing difference.
* The probe paid 0.1 ETH for each provide; ipstETH received = value at NAV. No discount, no bonus, no
  extra claim, no privilege: the nested frame is a normal second call that could have been made in the
  next transaction for the same price.
* `router` ETH is 0 after every case, so no value is retained or misdirected by the extra frame.

**VERDICT: M-022b closes as `mechanism OBSERVED, reachable, impact NIL` (informational).** It is not
payable: no privilege boundary is crossed (pause flags, `onlyOwner`, service gates and `onlyRouter`
writers all still apply inside the nested frame), no funds are gained or lost, and the reentered state
window is *after* the outer service call completed, so no accounting is observed mid-update.

Latent risk (recorded, not claimed): the defect becomes exploitable the day any routed service makes an
attacker-controlled external call **before** finishing its own state update (e.g. a token with a hook, a
callback-bearing AM vault); the fix is the OZ pattern — set/track "did this frame take the lock" and only
release it if so. Reported as hardening, not as a vulnerability.

## 5. Method notes (new, reusable)

1. **`IPOR_338` doubles as an "under-parked balance" fingerprint.** `AmmPoolsServiceStEth._depositEth`
   is `try IStETH.submit{value: ethAmount}(address(0)) { …body… } catch { revert StEthSubmitFailed(amount, IPOR_338) }`.
   A `try/catch` in Solidity does **not** catch reverts raised in the success body — so `IPOR_338` with
   `amount == assetAmount` proves the *Lido* call itself failed. The first draft of this harness hit it
   whenever the outer provide ran after `_returnBackRemainingEth()` had already swept the parked ETH:
   build fork cases self-contained (park inside the same tx, park > amount).
2. Never simulate the refund window with `eth_call`: `receive()` requires a real CALL from the router, so
   this class of hypothesis needs a fork + a contract caller (or `stateDiff`-free real execution).
3. Distinguish "released the lock" from "reverted before locking" by the nested call's revert: `IPOR_016`
   = still locked; anything else (or success) = the guard was passed.

## 6. Reproduce

```bash
# READ-ONLY: local anvil fork; no transaction is sent to mainnet.
bash findings/harness/router-reentrancy-window-probe.sh          # pin = current head
BLOCK=26711431 bash findings/harness/router-reentrancy-window-probe.sh
# raw output: findings/snapshots/20261226T0210Z/router-reentrancy-window.raw
```

Requires `anvil`, `cast`, `forge` in `~/.foundry/bin` (this tick installed foundry v1.11.0 from the
signed-checksum release tarball; sha256 verified against the published `.sha256`).
