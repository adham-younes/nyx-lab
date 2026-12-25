# S18 — ROUTER SHARED-LOCK RELEASE (M-022b) — reachable, no state advantage

Stage: s2u_router_lock_release_poc · tick 2026-12-25T02:41Z–03:30Z · **READ-ONLY**
(`eth_call` / `eth_getStorageAt` on `https://ethereum-rpc.publicnode.com` + local `anvil` fork;
no mainnet transaction was signed)
Fork pin **26,704,467** (block mined on the fork: 26,704,474) · live pin **26,704,531**
Harness: `findings/harness/router-lock-release-probe.sh` (self-contained: builds the probe, forks, A/B)
Raw: `findings/snapshots/20261225T0250Z/lock-release-probe.raw`, `trace-CTRL.json`, `trace-ATK.json`,
`pin-4pools.txt` (`findings/harness/pin-4pools.sh`)

This closes the last open lead of the static review (S13/M-022b). Nothing here is payable; the result is
a measured defence-in-depth defect, recorded because it is the only way the router's lock can be cleared
from outside.

---

## 0. Code under test (OBSERVED, Sourcify `match`, solc 0.8.26)

`IporProtocolRouterAbstract` (impl `0xcc735caf…`, in-scope proxy `0x16d10400…`):

```solidity
fallback(bytes calldata input) external payable returns (bytes memory) {
    return _delegate(_getRouterImplementation(msg.sig, SINGLE_OPERATION));
}
function _delegate(address implementation) private returns (bytes memory) {
    bytes memory returnData = implementation.functionDelegateCall(msg.data);
    _returnBackRemainingEth();
    _nonReentrantAfter();
    return returnData;
}
function _returnBackRemainingEth() private {
    uint256 routerEthBalance = address(this).balance;
    if (routerEthBalance > 0) {
        if (StorageLibBaseV1.getReentrancyStatus().value == _ENTERED) {
            (bool success, ) = msg.sender.call{value: routerEthBalance}("");   // <- attacker frame, lock held
            if (!success) revert(IporErrors.ROUTER_RETURN_BACK_ETH_FAILED);
        }
    }
}
// AccessControl.sol
function _nonReentrantBefore() internal { require(status != _ENTERED, IporErrors.REENTRANCY); status = _ENTERED; }
function _nonReentrantAfter()  internal { if (status == _ENTERED) status = _NOT_ENTERED; }
```

**Correction to S13's wording (OBSERVED).** S13 called `_nonReentrantAfter()` "unconditional". It is
`if (status == _ENTERED)`. That condition is exactly the mechanism, because it tests the *global* flag,
not "did this frame take the lock": a routed **view** branch never calls `_nonReentrantBefore()`, but its
`_delegate` still runs `_nonReentrantAfter()` and therefore clears the lock the *outer* frame is holding.
`IporErrors.REENTRANCY = "IPOR_016"` (not IPOR_009 as S13 assumed); `ROUTER_RETURN_BACK_ETH_FAILED = "IPOR_018"`.

---

## M-041 — the lock IS releasable from the refund callback (OBSERVED, A/B in one block)

Probe: a contract whose `receive()` is entered by the router's ETH refund (outer
`provideLiquidityEth(beneficiary, 0.1 ETH)` with `msg.value = 0.11 ETH` → 0.01 ETH refund). Inside
`receive()` it makes two state-changing calls back into the router (`provideLiquidityEth(self, 0.04)` and
`provideLiquidityEth(self, 0.01)`).
- mode 2 = **control**: straight to the state-changing calls.
- mode 1 = **attack**: one routed view call first (`getIpTokenExchangeRate(address)` → routed to the
  BaseV1 lens branch, one of the 34 unguarded selectors from the S13 census), then the same two calls.

Both probes and a standalone 0.05 ETH reference provide were mined in **one block** (M-031 method:
`evm_setAutomine false` + `--async` + one `evm_mine`).

| | tx | gasUsed | nested call #1 (0.04 ETH) | nested call #2 (0.01 ETH) |
|---|---|---|---|---|
| CONTROL (no view first) | `0x79c4ea94…17ee` | 588,859 | **revert `Error("IPOR_016")`** | **revert `Error("IPOR_016")`** |
| ATTACK (view first) | `0xcc46950a…72f0` | 746,078 | **success** | **success** |
| REFERENCE (standalone 0.05 ETH) | `0x479652fc…032c` | 297,395 | — | — |

Decoded probe events (`Recv`/`ViewCall`/`Inner`):

```
-- CTRL --
Recv(amount=10000000000000000, gasLeft=0x4343d2, runNo=1)          # refund, lock held
Inner(idx=1, ok=false, gasLeft=0x4142a7, ret=0x08c379a0…"IPOR_016")
Inner(idx=2, ok=false, gasLeft=0x3f95fb, ret=0x08c379a0…"IPOR_016")
-- ATK --
Recv(amount=10000000000000000, gasLeft=0x438593, runNo=1)          # refund, lock held
ViewCall(ok=true, gasLeft=0x41de45)                                # routed view -> _delegate -> release
Inner(idx=1, ok=true, gasLeft=0x3f6b65, ret=0x)
Inner(idx=2, ok=true, gasLeft=0x3d4869, ret=0x)
```

Call tree (`debug_traceTransaction`, callTracer; router + probe frames):

```
-- CTRL --
 CALL 0x16d10400 sel=0xf727e8e5 value=0.11 ETH                      # outer provideLiquidityEth
   CALL 0x838b84a5 sel=0x        value=0.01 ETH                     # router -> probe.receive() (refund)
     CALL 0x16d10400 sel=0xf727e8e5 value=0.04 ETH  err=execution reverted  out=0x08c379a0…IPOR_016
       DELEGATECALL 0xcc735caf sel=0xf727e8e5        err=execution reverted  # reverts inside _nonReentrantBefore
     CALL 0x16d10400 sel=0xf727e8e5 value=0.01 ETH  err=execution reverted  out=0x08c379a0…IPOR_016
-- ATK --
 CALL 0x16d10400 sel=0xf727e8e5 value=0.11 ETH
   CALL 0x39630c2a sel=0x        value=0.01 ETH                     # refund callback
     CALL 0x16d10400 sel=0x07b540e8 value=0     out=0x…10212bef8e   # routed VIEW, lock released here
     CALL 0x16d10400 sel=0xf727e8e5 value=0.04 ETH out=None         # state-changing, lock free
     CALL 0x16d10400 sel=0xf727e8e5 value=0.01 ETH out=None
```

`reentrancyStatus` (slot 1000004) was `1` before and after both transactions; router ETH `0`.

**OBSERVED**: a routed view selector called from the refund callback releases the shared lock, and
state-changing selectors then execute while the outer `_delegate` frame is still on the stack.

## M-042 — the released lock grants no pricing or ordering advantage (OBSERVED)

The two nested provides are full, ordinary provides (Lido `Submitted`, ipstETH `Transfer`+`Mint` in the
receipt). Priced against a standalone provide **in the same block**:

| route | value in | ipstETH minted |
|---|---|---|
| nested inside the refund callback (0.04 + 0.01) | 0.05 ETH | 43,019,690,177,122,320 |
| standalone `provideLiquidityEth`, same block | 0.05 ETH | 43,019,690,177,122,319 |

Difference **1 wei** (integer floor), i.e. no discount, no double credit, no fee avoidance. The nested
calls also cannot borrow the `_onlyOwner` branch: `_onlyOwner()` is evaluated per call in
`_getRouterImplementation`, independently of the lock.

## M-043 — `batchExecutor` offers no alternative release point (OBSERVED, source)

```solidity
function batchExecutor(bytes[] calldata calls) external payable nonReentrant returns (bytes[] memory) {
    for (...) { implementation = _getRouterImplementation(bytes4(calls[i][:4]), BATCH_OPERATION);
                returnData[i] = implementation.functionDelegateCall(calls[i]); }
    _returnBackRemainingEth();   // once, after the loop
}
```
Items are raw `functionDelegateCall`s — the batch path never runs `_delegate`, so a view *item* cannot
release the lock, and there is no refund (hence no attacker frame) between items. The escape therefore
requires the fallback path, i.e. an external callback, i.e. the ETH refund.

## M-044 — why this is not payable (INFERRED from M-041..M-043 + the S11/S12/S13 read)

The refund callback runs **after** `implementation.functionDelegateCall(msg.data)` has returned (code
order, visible in the trace). No in-scope service is mid-update at that point, and the released lock is
only reachable from that callback. For the defect to have impact, some in-scope path would have to make
an attacker-controlled external call *while* it is mid-state; the measured external calls are
`stETH.submit` (Lido), `WETH.withdraw`, the ether.fi deposit, the out-of-scope ERC-4626 vault, and ERC-20
transfers — none of which call back into caller-supplied code, and none of the in-scope assets are
hook-bearing tokens (no ERC-777/677/721 receive hooks). Secondary consequence measured: the nested view
call also passes through `_returnBackRemainingEth` with `status == _ENTERED`, so it would refund the
router's whole ETH balance to `msg.sender`; the balance was `0` at that point and any value the caller
sends is its own.

**Verdict: M-022b CLOSED — reachable, no state advantage, not payable.** Correct fix (informational):
make the release conditional on a "did I take the lock" flag, as OZ's `_reentrancyGuardEntered` pattern
does, or set the lock in the view branches too.

---

## M-045 — fresh 4-pool pin at 26,704,531 (OBSERVED) — no drift, identities hold

`bash findings/harness/pin-4pools.sh latest`

| pool | supply | treasury / float | AM `maxWithdraw` | rate | coverage |
|---|---|---|---|---|---|
| ipstETH | 26.099860015917816652 | 0.025622013893001175 | 31.380929690144069839 | 1.162258396258084939 | 1.035331x |
| ipweETH | 0.438684912160995870 | 0.486320372188819783 | 0 | 1.108586957762390199 | 1.000000x |
| ipUSDC | 70,196.480103912275467038 | 2,750.208094 | 90,542.162510 | 1.318922700763264179 | 1.007654x |
| ipUSDT | 12,839.637171776289259984 | 751.222950 | 17,200.126676 | 1.328134394199930699 | 1.052694x |

- stETH and weETH `rate` equals `LP/supply` **exactly** (soap = 0), as in S15/S16.
- USDC standing surplus = `float + AM − LP(accrued)` = **708.639481**, USDT = **898.585890** — identical
  to the S17 full-drain residual decomposition (380 + 323.624163 + 5.015318 / 460 + 435.560886 + 3.025005),
  i.e. no live redemption has touched either pool since S17 (which ran on forks only).
- Coverage denominators differ between ticks: this table is `assets / LP`; S12/S17 quoted
  `assets / (LP × 0.995)` (net of the 0.5% redeem fee). Both are consistent (e.g. USDC 1.007654 gross =
  1.012717 net; USDT 1.052694 gross = 1.057984 net).
- stETH `AM.maxWithdraw` fell 9,457,315,819,785 wei between pins 26,704,265 and 26,704,527 (262 blocks
  ≈ 3,144 s) ⇒ **−3.008e9 wei/s**, confirming M-034's per-second vault fee (−2.985e9 wei/s) within 1%.

## M-046 — method traps hit this tick (binding for later ticks)

1. **Never pre-fund a probe contract with a plain ETH transfer if it implements `receive()`** — the
   funding transaction itself executes the callback. First run of this harness did exactly that: the
   0.05 ETH pre-fund ran `receive()` once (spending it), so in the measured run the 0.04 ETH nested call
   failed with **empty** revert data (`insufficient balance for transfer`) while the 0.01 ETH one hit
   `IPOR_016`. That combination looks like a protocol anomaly but is purely an unfunded send. Correct
   pattern: `run()` forwards `msg.value − innerFund` to the router and keeps `innerFund`.
2. **`cast send --create` and other variadic-arg subcommands swallow trailing options** — put
   `--rpc-url/--private-key/--value/--gas-limit/--async` *before* the positional arguments, otherwise
   `error: unexpected argument '--rpc-url' found`.
3. `cast send --async` prints a **bare transaction hash** even with `--json` (no JSON object) — parse the
   raw stdout, not `["transactionHash"]`.
4. `cast call <router> "getIpTokenExchangeRate(address)" <asset>` takes the **asset** (stETH/weETH/USDC),
   not the ipToken: passing `ipweETH` reverts `IPOR_017` (`ASSET_NOT_SUPPORTED`), which is correct
   behaviour, not a finding.

---

## Verdict

**No finding.** M-022b is real and reproducible (the shared lock is releasable by any routed view call
made from the ETH refund callback) but yields no state advantage on the deployed build, because the
callback runs only after the service delegatecall has returned and no in-scope path calls back into
caller code mid-state. Class **CLOSED**.

With this, every in-scope contract has been read (S11/S12/S13) and every in-scope value path has been
executed on a fork (S3/S14/S15/S16/S16b/S17/S18). Remaining open items are outside attacker reach:
`s2d_reconstruct` (needs an archive RPC) and the EIP-712-gated swap open/close surface (M-009: no
reachable `messageSigner`).
