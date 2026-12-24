# S10 — s2l_eth_refund: payable ETH provide path, refund / stranding / residual sweep

Stage: s2l_eth_refund (queued by tick 2026-12-24T23:26Z).
Block pin: 26,703,582 (`eth_call` read-only against `https://ethereum-rpc.publicnode.com`)
+ local anvil fork of the same block.
Raw evidence: `findings/snapshots/20261224T234315Z/eth-refund.raw`.
Harness: `findings/harness/eth-refund-probe.sh` (live reads pinned; all state changes on the
local fork — no mainnet transaction is signed or broadcast).

## 0. Surface (OBSERVED, live pinned reads at block 26,703,582)

| item | value |
|---|---|
| router `0x16d1…26fd` ETH balance | **0** |
| router stETH balance | **1 wei** |
| `provideLiquidityEth(address,uint256)` selector | `0xf727e8e5` — registered, routes to the stETH pools service |
| `getConfiguration().stEth` | `0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84` (Lido) |

Deployed-era source shape (repo HEAD, `AmmPoolsServiceStEth`): `provideLiquidityEth` requires
`ethAmount > 0 && msg.value > 0`, then `_depositEth` does `IStETH.submit{value: ethAmount}(address(0))`,
reads `balanceOf(address(this))` — the **router's whole stETH balance**, not a delta — transfers it
to the treasury and mints `stEthAmount*1e18/exchangeRate` ipTokens.
Router side: `IporProtocolRouterAbstract._delegate` calls `_returnBackRemainingEth()` after the
delegatecall and **before** `_nonReentrantAfter()`, refunding `address(this).balance` — the router's
**entire** ETH balance — to `msg.sender`.

## 1. Measurements (OBSERVED, anvil fork @ 26,703,582)

Accounts: A = `0x…BadC0de5`, B = `0x…B0b0002` (both funded via `anvil_setBalance` +
`anvil_impersonateAccount`; fork-local only). Timestamps advanced with
`evm_setNextBlockTimestamp` between sends (Lido `AccountIsLocked` guard, S9 method rule).

| # | call | result |
|---|---|---|
| T0 | baseline | routerETH 0, A 10,000 ETH, B 10,000 ETH, A_ip 0, B_ip 0, treasury stETH 25,622,013,893,001,175, LP 30.341206397602501524 |
| T1 | A `provideLiquidityEth(A, 1e18)` **value 2e18** | success (gasUsed 304,377). A net spend **1.000021669897711036 ETH** = 1e18 value + 21,669,897,711,036 gas − 1e18 refund ⇒ **excess 1e18 refunded**. A_ip = 860,211,988,151,874,611. treasury stETH +1e18. **routerETH 0** |
| T2 | B `provideLiquidityEth(B, 1e18)` value 1e18 | success (gasUsed 297,119). B net spend 1.000018572613947952 ETH (value+gas). B_ip = 860,211,997,986,149,333. **routerETH 0** |
| T3 | A `provideLiquidityEth(A, 2e18)` value 1e18 | **revert** `StEthSubmitFailed(2000000000000000000, "IPOR_338")` — Lido `submit{value:2e18}` underfunded. State unchanged, routerETH 0 ⇒ no partial consumption, no strand |
| T4 | donate 1 stETH to the router (Curve pool `0xDC24…7022` impersonated), then B provides 1 ETH | B_ip **+1,720,424,053,153,476,199** (= 2e18 stETH worth at rate ≈1.1625, i.e. B's own 1 ETH **plus the donated 1 stETH**). treasury stETH +1,999,999,999,999,999,998; router stETH back to **1 wei** |
| T5 | strand 1 ETH into the router (`receive()`, gasUsed 25,954), then B provides 1 ETH with value 1e18 | B_ETH delta = **10,678,491,087,129 wei = gas only** (287,279 gas) ⇒ B was refunded 2 ETH: its own 1e18 plus the stranded 1e18. B_ip +860,211,988,151,874,766 (the normal 1-ETH mint). routerETH back to **0** |

## 2. Findings

- **OBSERVED / no finding — excess `msg.value` is refunded.** The refund path works on the deployed
  router (T1). Sending more ETH than `ethAmount` costs the sender nothing beyond gas.
- **OBSERVED / no finding — underfunded submits revert atomically** (T3). No path leaves ETH behind
  when an inner call reverts, because the whole transaction reverts.
- **OBSERVED / INFORMATIONAL — the router does not isolate per-call deltas.**
  `_returnBackRemainingEth` refunds `address(this).balance`, and `_depositEth` credits
  `balanceOf(address(this))`, so both the whole stranded ETH balance (T5) and the whole stranded
  stETH balance (T4) are handed to the *next* caller / depositor.
  This is a "sweep of pre-stranded balances" primitive, not a theft primitive: the stranded state
  must already exist, and today the router holds **0 ETH and 1 wei stETH**, so nothing is sweepable.
  A user who mistakenly transfers stETH/ETH to the router loses it to whoever calls next; the loss
  is self-inflicted and not reachable through any in-scope flow (no in-scope call leaves a residual
  balance — T1/T2/T3 all end at routerETH 0).

## 3. Verdict

**s2l_eth_refund CLOSED as no-finding.** The payable provide path is refund-correct, revert-atomic,
and the only anomaly (whole-balance refund / whole-balance credit) needs a pre-existing stranded
balance that no in-scope flow creates. Not payable, not reportable.

Corollary worth keeping: the refund is issued *before* `_nonReentrantAfter()`, so the status is still
`_ENTERED` while the router calls back into `msg.sender`; a reentrant nonReentrant call from the
refund receiver is rejected. No reentrancy surface here.

## 4. Next

Static review of `IpToken` (the three in-scope ipTokens are non-upgradeable ⇒ any accounting bug is
permanent) — mint/burn/transfer, `onlyPoolsService` gating, and the exchange-rate rounding used on
`burn`. Then, if a payable lead appears: pinned 2023 build reconstruction (still blocked on solc).
