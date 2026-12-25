# S29 — upgrade watch + four-pool drift pin (tick 2026-12-25T15:35Z)

Stage: `post_window_readonly`. Chain access: `eth_call`/`eth_getStorageAt` only, **read-only**, no fork,
no transaction, no gate operation. RPC: `ethereum-rpc.publicnode.com`.

> **VERDICT — OBSERVED:** none of the eight upgradeable in-scope proxies changed its implementation
> slot since S28, and the pool state drifted only by ordinary redemptions. **No new surface, no candidate.**

## 1. M-091 — implementation-slot watch (the one condition S28 set for re-opening static review)

Slot `0x360894a1…2bbc` (EIP-1967), read at block **26,708,272** (S28's pin was 26,705,462):

| proxy | implementation now | vs S28 |
|---|---|---|
| IporProtocolRouter `0x16d1…26fd` | `0xcc735caf…61d6` | SAME |
| AmmTreasuryEth `0x6339…eE4E` | `0x30ae182c…153c` | SAME |
| AmmTreasuryWeEth `0xcC2f…4196` | `0xb1c0ccb1…f0c0` | SAME |
| AmmTreasuryUsdc `0x1370…7Dc9` | `0x866d6c95…eB49` | SAME |
| AmmTreasuryUsdt `0x28BC…b687` | `0xabcb3ad4…a82B` | SAME |
| AmmStorageUsdc `0xB3d1…4ba5` | `0x91c35e8e…6AB1` | SAME |
| AmmStorageUsdt `0x364f…B1CE` | `0x622827f7…3F2E` | SAME |
| AmmStorageWeEth `0x77Fe…e3b5` | `0x4f4f1613…EF8C` | SAME |

**OBSERVED:** 8/8 unchanged ⇒ the code S3–S27 audited is still the code running. S28's "re-open only on
an implementation change" condition is **not** met. Raw: `findings/snapshots/20261225T1535Z/impl_slots.txt`.

## 2. M-092 — four-pool drift pin at block 26,708,273

`totalSupply()` of each ipToken, **18 decimals** (see the trap below), against S28's accrued LP:

| token | supply now | S28 LP (06:00Z) | implied rate |
|---|---|---|---|
| ipUSDC | 70,196.480103912269 | 92,585.338040 | 1.318945592 |
| ipUSDT | 12,839.637170776290 | 17,052.702394 | 1.328129617 |
| ipweETH | 0.438684912161 | 0.486320372189 | **1.108586958** |
| ipstETH | 26.099860015918 | 30.334747878355 | 1.162257110 |

**Validation (OBSERVED):** the ipweETH implied rate `1.108586958` matches S28's independently measured
`getIpTokenExchangeRate = 1.108586957762390199e18` to nine decimals — the lens is consistent with the
engagement's own rate read, so the pin is trustworthy.

**OBSERVED:** ipstETH supply fell **−4.2349 (−13.96%)** in ~9.5 h while the ipweETH supply fell −0.0476.
That is the S26 exit wall being cycled (each call ≤1.959 ipstETH ≈ 7.5% of LP), not an anomaly: the pool
is paying out its idle window over time. It quantifies the liveness impact S26 already recorded and
changes nothing about payability (third-party vault, out of scope).

## 3. Methodology trap recorded (third false-positive of the engagement)
`ipUSDC`/`ipUSDT` are **18-decimal** ERC-20s even though the underlying assets are 6-decimal. Scaling the
raw `totalSupply` by 1e6 produces a value 1e12× too large and looks like a pool-draining anomaly on first
read. It is not. Recorded here with S24's rate-lens error and M-060's calldata bug so it is never
re-litigated.

## 4. Status
No payable candidate. Execution on gate-bound targets remains unauthorised after 2026-12-25T04:45Z;
renewal is operator-held (`findings/RENEWAL-REQUEST.md`). The next productive action is another cheap pin
**or** a re-read of the router/treasury only if a slot above ever changes.
