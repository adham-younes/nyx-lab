# S37 — the two routed services never read: stakeService / flowService (delegatecall privilege surface)

Tick 2026-12-26T03:10Z. Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired
2026-12-25T04:45Z). **Read-only**: `eth_call` / `eth_getCode` / `eth_getStorageAt` plus Sourcify
source reads. No transaction, no fork, no gate operation, no wrapper.
RPC `https://ethereum-rpc.publicnode.com`, pins **26,711,619 / 26,711,624**.

Harness: `findings/harness/stake-flow-privilege-probe.py` (new).
Raw: `findings/snapshots/20261226T0310Z/stake-flow-privilege.txt`.

> **VERDICT — OBSERVED:** no new payable candidate. This tick closes the last **unread dispatch
> branch** of the in-scope router and adds a **new watch dimension**: the router's token
> allowances. Both power-token services are permissionless at the router level and every token
> pull they make is either `from == msg.sender` or bounded by an internally-computed amount, so
> the MAX allowances the router holds over the four in-scope ipTokens are **gated by accounting,
> not by allowance**. Measured live: the unstake path is alive end-to-end through the router and
> stops at `PT_706` (account balance), and the accounting contract refuses a direct EOA call with
> `PT_722`. **S28 stands.**

---

## 1. M-126 — OBSERVED: 12 routed selectors hit two services that no prior tick had read

`IporProtocolRouterEthereum._getRouterImplementation` (Sourcify, pinned in S13) ends every branch
with `implementation.functionDelegateCall(...)` — *delegatecall*, not `call`. Two branches point at
services outside the 11 in-scope addresses:

| branch | service | selectors |
|---|---|---|
| `stakeService` | `0x3790383f8685b439391dc1bc56f7b3f82236f6c7` | `stakeLpTokensToLiquidityMining`, `unstakeLpTokensFromLiquidityMining`, `stakeGovernanceTokenToPowerToken`, `stakeGovernanceTokenToPowerTokenAndDelegate`, `unstakeGovernanceTokenFromPowerToken`, `pwTokenCooldown`, `pwTokenCancelCooldown`, `redeemPwToken` |
| `flowService` | `0xd3486d81d52b52125b9fb1ae9d674645ece665ac` | `delegatePwTokensToLiquidityMining`, `updateIndicatorsInLiquidityMining`, `undelegatePwTokensFromLiquidityMining`, `claimRewardsFromLiquidityMining` |

Neither service is guarded at the router: each branch only calls `_nonReentrantBefore()` (the
shared router lock). Both are Sourcify **`runtimeMatch: match`** (`StakeService.sol` 1,237 L,
6,471 B runtime; `FlowsService.sol` 1,173 L).

Live pointers @26,711,619 — router `getConfiguration()` **18/18 SAME** as the S36/M-125 baseline:

```
flowService  = 0xd3486d81d52b52125b9fb1ae9d674645ece665ac
stakeService = 0x3790383f8685b439391dc1bc56f7b3f82236f6c7
stakeService.getConfiguration() = flowService.getConfiguration()
  liquidityMining = 0xcc3fc4c9ba7f8b8aa433bc586d390a70560ff366
  powerToken      = 0xd72915b95c37ae1b16b926f85ad61cca6395409f   (pwIPOR, 18 dec)
  governanceToken = 0x1e4746dc744503b53b4a082cb3607b169a289090   (IPOR, 18 dec)
```

## 2. M-127 — OBSERVED: transfer-site census of both services — no attacker-chosen `from`

All 9 `safeTransferFrom` sites in the two deployed sources:

| site | `from` | `amount` | attacker control |
|---|---|---|---|
| StakeService `stakeLpTokensToLiquidityMining` | `msg.sender` | `min(balanceOf(msg.sender), maxAmount)` | none (own funds) |
| StakeService `unstakeLpTokensFromLiquidityMining` | **liquidityMining** | `lpTokenAmounts[i]` | **destination only** |
| StakeService `stakeGovernanceTokenToPowerToken` | `msg.sender` | arg | none |
| StakeService `stakeGovernanceTokenToPowerTokenAndDelegate` | `msg.sender` | arg (≤ delegated sum enforced) | none |
| StakeService `unstakeGovernanceTokenFromPowerToken` | **powerToken** | `removeGovernanceTokenWithFeeInternal(...)` return | destination only |
| StakeService `redeemPwToken` | **powerToken** | `redeemInternal(msg.sender)` return | destination only |
| FlowsService `claimRewardsFromLiquidityMining` | **liquidityMining** | `claimInternal(...)` return | none |

The three pulls whose `from` is a protocol contract all draw an amount the **callee computes**
(`redeemInternal`, `removeGovernanceTokenWithFeeInternal`, `claimInternal`) or that the callee has
just validated (`removeLpTokensInternal`). An arbitrary `transferTo` is the caller's own funds.
**No site takes an attacker-chosen (`from`, `amount`) pair ⇒ no allowance-abuse primitive.**

## 3. M-128 — OBSERVED: the router holds MAX allowances over the four in-scope ipTokens

This is the blast radius that the census in §2 rules out — recorded as a **watch dimension**
(previously unmeasured; S12 had only the legacy `treasury → router` USDC/USDT allowance):

| token | `allowance(LiquidityMining → router)` | `balanceOf(LiquidityMining)` |
|---|---|---|
| ipUSDC  | MAX (2^256−1) | 19,166.415656429285409245 |
| ipUSDT  | MAX | 10,508.648389871750421495 |
| ipstETH | MAX | 3.127212933596017287 |
| ipweETH | MAX | 0.428487025493547586 |
| IPOR    | MAX | 6,697,328.052802221217969299 (from LM) / 12,521,485.624402463118847737 (from pwIPOR) |

So a routed function that could choose `from` over these tokens would drain ~19.2k ipUSDC /
10.5k ipUSDT / 3.13 ipstETH / 0.43 ipweETH of **other users' staked LP**. The only thing that
stops it is the accounting gate in M-129.

## 4. M-129 — OBSERVED: the accounting gate is the guard, and it holds at a live pin

`LiquidityMiningEthereum` (impl `0x0a06ec4004c02fd514ee02c455d20062f7c45edc`, Sourcify
`match`, BEHIND a 680 B ERC-1967 proxy `0xcc3fc4c9…f366`):

```solidity
function removeLpTokensInternal(UpdateLpToken[] memory u) external onlyRouter whenNotPaused {
    for (...) {
        require(u[i].lpTokenAmount > 0, VALUE_NOT_GREATER_THAN_ZERO);
        require(accountIndicators.lpTokenBalance >= u[i].lpTokenAmount, ACCOUNT_LP_TOKEN_BALANCE_IS_TOO_LOW);
        ...
```

Live, from a fresh EOA with 0 staked (through the in-scope router, i.e. in the exact delegatecall
frame that holds the MAX allowance):

```
router.unstakeLpTokensFromLiquidityMining(0xdEaD,[ipUSDC],[1])  -> REVERT PT_706   (balance too low)
router.stakeLpTokensToLiquidityMining(0xdEaD,[],[])             -> REVERT PT_721   (empty input)
router.claimRewardsFromLiquidityMining([])                      -> REVERT PT_721
LiquidityMining.addLpTokensInternal([...]) from an EOA          -> REVERT PT_722   (CALLER_NOT_ROUTER)
LiquidityMining.routerAddress()                                 -> 0x16d1…26fd      (== in-scope router)
liquidityMining.paused() = 0 ; powerToken.paused() = 0
```

The `PT_706` is the decisive read: the call reached `removeLpTokensInternal` (the router passes
`onlyRouter` because the frame *is* the router) and was refused by **per-account accounting**, not
by an allowance. `PT_722` proves the accounting cannot be inflated directly either.

INFERRED: since balances can only be created by `addLpTokensInternal` (which requires
`_lpTokens[lpToken]` support and credits exactly the amount pulled from the staker), the
`transferFrom(liquidityMining, transferTo, lpTokenAmounts[i])` that follows can never exceed the
caller's own stake. Requires the staker to have been the benefactor, not a victim.

## 5. METHOD (new, binding)

1. **A 4-byte-only probe is not a routing test.** OZ `Address.functionDelegateCall` re-throws an
   inner revert with empty returndata as `Error("Address: low-level delegate call failed")` — the
   same `0x08c379a0` prefix as `IPOR_012`. Classify by the *string*, and confirm liveness with
   **full calldata** and a **service-level error** (`PT_721`/`PT_706` here), never by the wrapper.
2. **A failed ABI decode reverts with EMPTY data**, indistinguishable from "no function matched".
   To prove a function exists in a service, grep the runtime for `PUSH4 <selector>` (both services
   dispatch with `PUSH4`); do not conclude "missing function" from an empty revert.
3. **ABI offsets are absolute and cumulative**: the second dynamic array of
   `(address,address[],uint256[])` sits at `0x60 + 32·(1+len₁)` — `0x80` only when the first array
   is empty. Two runs of this probe were discarded for exactly this (raw header notes them).
4. `getConfiguration()` on a *service* is a plain view on immutable addresses and can be read
   directly from the service address (no proxy hop); `LiquidityMining.routerAddress()` is a public
   immutable and reads through the proxy.

## 6. Trigger scoreboard (S28 §5 / S32 §4 / S36 §(vi))

(i) impl slot change — not re-run this tick (S36 @26,711,514: 9/9 SAME); (ii) writer loses
`onlyRouter` — NO (`IPOR_008`, plus `PT_722` here); (iii) `openSwap` unpaused — NO (S36/M-122:
24/24); (iv) `maxWithdraw < convertToAssets` — NO (S36/M-120: gap 0); (v) non-dust router residue —
NO (S36/M-124: 1 wei); (vi) wiring re-point — **NO** (18/18 SAME, re-read this tick);
(vii) *new* — a routed frame that can choose `from`: **NONE** (§2).

**No new surface, no payable candidate. S28 stands.** Renewal remains operator-held
(`findings/RENEWAL-REQUEST.md`); execution stays paused (post-window).
