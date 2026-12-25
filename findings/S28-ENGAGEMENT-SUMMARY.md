# S28 — ENGAGEMENT SUMMARY (IPOR, Immunefi) — verdict: NO PAYABLE CANDIDATE

Tick: 2026-12-25T06:00Z–06:03Z. Stage: `post_window_readonly` (grant G-5c3e21e6a836 expired 2026-12-25T04:45Z).
Work item: `s4_summary` — close the loop with a full surface census, every closed class, the one structural
issue and its non-payability reasoning, and an explicit verdict.
Chain access this tick: `eth_call` only, **read-only**, no transaction, no fork, no gate operation.
RPC: `ethereum-rpc.publicnode.com` (+ `eth.drpc.org` fallback). New raw: `findings/snapshots/20261225T0600Z/raw.txt`.

> **VERDICT — OBSERVED:** across all **12** in-scope contracts and every reachable surface measured since
> 2026-12-24, **no reproducible, payable vulnerability was found.** The only live structural issue (the stETH
> AM-vault exit wall, S26) is **NOT PAYABLE** (root cause is an out-of-scope third-party vault; the program
> forbids third-party testing and DoS). Every other class was measured and closed. No finding is claimed.

---

## 1. NEW MEASUREMENT THIS TICK — M-090: fresh four-pool drift pin @ block 26,705,462

Command (read-only; `totalSupply`/`balanceOf`/`maxWithdraw`/`getIpTokenExchangeRate` via `eth_call`, selectors
computed with keccak; full script + raw JSON in `findings/snapshots/20261225T0600Z/raw.txt`):

```
pin_block = 26705462   (prev pins: 26705365 S27, 26704531 M-045)
```

| pool | LP (accrued) | treasury float | AM maxWithdraw | surplus (float+AM−LP) | coverage |
|---|---|---|---|---|---|
| USDC (legacy) | 92,585.338040 | 2,750.208094 | 90,543.769427 | **708.639481** | 1.007654× |
| USDT (legacy) | 17,052.702394 | 751.222950 | 17,200.065334 | **898.585890** | 1.052695× |
| stETH (BaseV1) | 30.334747878354629775 | 0.025622013893001175 | 31.380896123837542801 | +1.0718 (AM>LP) | 1.035331× |
| weETH (BaseV1) | 0.486320372188819783 | 0.486320372188819783 | 0.000000000000000000 | 0 | 1.000000× |

**OBSERVED:** USDC surplus `708.639481` and USDT surplus `898.585890` are **identical to the wei** to M-045
(block 26,704,531) — the standing surplus is stable, not a transient. **OBSERVED:** weETH rate
`1.108586957762390199e18` identical to M-045, coverage exactly `1.000000×`. **OBSERVED:** stETH AM
`maxWithdraw` declined vs S26/M-083 (`31.3809028586` @26,705,266) to `31.3808961238375428` — consistent with the
`~3.0e9 wei/s` Fusion-vault fee (M-034), no anomalous jump. **INFERRED:** all four pools remain solvent
(coverage ≥ 1.0); the standing invariant "float + AM ≥ LP, surplus non-negative" holds at this pin. No new
surface, no anomaly, no candidate.

---

## 2. SCOPE CENSUS — 12 contracts (all read)

Immunefi reports "13 assets": **12 contracts + 1 program-level meta entry** ("Primacy of Impact", `url=https://immunefi.com`,
no address) — reconciled in S27/M-087. S1 tracked 11; the 12th, **ipUSDT**, was added and measured in S27/M-088.

| # | in-scope proxy / token | impl | family | primary findings |
|---|---|---|---|---|
| 1 | `0x16d1…26fd` IporProtocolRouterProxy | `0xcc73…61d6` | IporProtocolRouterEthereum | S13, S18, S19, S23 |
| 2 | `0x6339…eE4E` AmmTreasuryEthProxy | `0x30ae…153c` | AmmTreasuryBaseV2 | S11, S25 |
| 3 | `0xcC2f…4196` AmmTreasuryWeEthProxy | `0xb1c0…f0c0` | AmmTreasuryBaseV2 | S11, S14 |
| 4 | `0x1370…7Dc9` AmmTreasuryUsdcProxy | `0x866d…eb49` | AmmTreasury (legacy) | S6, S12, S17, S21, S24 |
| 5 | `0x28BC…b687` AmmTreasuryUsdtProxy | `0xabcb…a82b` | AmmTreasury (legacy) | S6, S12, S17, S22, S24 |
| 6 | `0xB3d1…4ba5` AmmStorageUsdcProxy | `0x91c3…6ab1` | AmmStorage (legacy) | S12, S22 |
| 7 | `0x364f…B1CE` AmmStorageUsdtProxy | `0x6228…3f2e` | AmmStorage (legacy) | S12, S22 |
| 8 | `0x77Fe…e3b5` AmmStorageWeEthProxy | `0x4f4f…ef8c` | AmmStorageBaseV1 | S12, S14 |
| 9 | `0x7c0e…1a88` ipUSDC (immutable) | — | IpToken | S11, S27 |
| 10 | `0x9Bd2…edC6` ipUSDT (immutable) | — | IpToken | S27 |
| 11 | `0xaC5B…6125` ipweETH (immutable) | — | IpToken | S11 |
| 12 | `0xc404…1F0c` ipstETH (immutable) | — | IpToken | S11, S25 |

**OBSERVED:** the three upgradeable families (Router / Treasury / Storage) share code across assets, so one code
bug would have hit several assets — none was found. **OBSERVED:** ipTokens are not proxies (frozen code);
AMM/Treasury/Router/Storage are upgradeable (admin can patch). All 12 have Sourcify runtime-matched source at
the historical deployment era (S3a/M-020), so the "pinned build" blocker is void.

---

## 3. CLOSED CLASSES (S3–S27)

| class | finding | measurement | status |
|---|---|---|---|
| LP provide/redeem round-trip | fee-correct (−0.5% weETH), no leak | S3 | closed, no bug |
| LP deposit caps | "at cap" claim withdrawn; deposits open (arg = asset units) | S4/S21/S22 | closed |
| `getLiquidityPoolBalance` freeze | mechanism confirmed in source, not attacker-reachable (subtracted terms need signer/owner) | S5/S11/S12 | closed |
| legacy USDC/USDT pools | zero collateral, freeze getter absent | S6 | closed |
| router ABI / pauses | resolved; swap open is signer-gated | S7/S8 | closed |
| oracle update permission | `IPOR_202` for any EOA but no `updateIndex(address)` on build; rate is balanceOf-derived | S7/S13 | closed |
| rebalance ordering | deposit griefing confirmed (fill vault cap), exit DoS refuted, not payable | S9/S16b | closed |
| ETH refund / msg.value | excess refunded; whole-balance credit + missing `msg.value≥ethAmount` = donor-only | S10/S16/S25 | closed, not payable |
| IpToken + treasury write surface | stock OZ, manager=ROUTER, all 12 treasury fns gated for EOA | S11/S12 | closed |
| router static | shared-lock release reachable, no state advantage; batch refund is 2nd lock-release point | S13/S18/S19 | closed |
| weETH input paths | spread 1 wei, residue 0, non-ETH msg.value refunded | S14 | closed |
| stETH round-trip | vault-fee drift accounted; rounding half-up ≤0.5 wei | S15/S24/S25 | closed, not payable |
| stETH ETH/WETH paths | bypass auto-rebalance (M-035), value-equivalent | S16/S16b | closed |
| legacy redeem / full drain | full-holder drain reconciled, residual = surplus only | S17/S22/S24 | closed |
| trust graph | live wiring census, no rogue binding | S20 | closed |
| swap signature binding | digest binds all 10 params + EIP-191/712 | S23 | closed |
| stETH/weETH/legacy pool service static | read end-to-end, NAV gap 0 wei, service clean | S24/S25 | closed |
| **stETH exit wall** | vault pays only idle stETH (2.25), reverts `BALANCE_EXCEEDED` above; max single redeem 1.959 ipstETH ≈ 7.5% of LP | S25/S26 | **real, NOT PAYABLE** |
| scope re-audit | "13" = 12 contracts + 1 meta; ipUSDT measured, no bug | S27 | closed |

**OBSERVED:** two systematic false-positive traps were caught and corrected during the engagement and are
recorded so they are not re-litigated: (a) S24's storage-derived rate formula was +2.29% off (rate lens is
`treasuryLP/supply` half-up, S25/M-079); (b) M-060 "legacy route anomaly" was a calldata bug, not a contract
bug (S22/M-062..065).

---

## 4. THE ONE STRUCTURAL ISSUE — stETH AM-vault exit wall (NOT PAYABLE)

- **OBSERVED (S25/M-081, S26/M-083..086):** the stETH treasury's asset-management leg is `Fusion stETH looping
  Ethereum` (`fusnstETH 0xb8a451107a9f87fde481d4d686247d6e43ed715e`). `maxWithdraw` reports 100% of NAV
  (~31.38 stETH) but the vault pays only its idle stETH (~2.25) and reverts `Error("BALANCE_EXCEEDED")` above it.
  The pool's own redeem inherits this: simulated end-to-end `redeemFromAmmPoolStEth` max = 1.959310172142068038
  ipstETH ≈ 2.277 stETH gross ≈ **7.5%** of the 30.3348 stETH LP per call; the vault's async flow
  (`requestRedeem`/`redeemFromRequest`) is absent from the treasury, so the AMM cannot use it. Idle is not
  systematically refilled (S26/M-086).
- **Why NOT PAYABLE (OBSERVED program terms + code):** the failing contract is the **third-party Fusion vault,
  not one of the 12 in-scope addresses**; the program forbids testing with third-party smart contracts and
  forbids DoS against project assets; in-scope code is arithmetically correct (NAV gap 0 wei, nothing mispriced
  or lost — impact is liveness only); smart-contract Critical is a flat $1,000. A report would be a
  misrepresentation-of-assets risk.
- **HYPOTHESIS (recorded, not claimed):** one 0.5%-fee redeem takes the whole idle window, leaving ~0.0196 stETH
  for the other ~92.5% of LP — a griefing shape, but it belongs to the vault's own program, not IPOR's.

---

## 5. BLOCKERS / UNKNOWNS (honest residuals)

- **UNKNOWN:** the Fusion vault's instant-withdraw fuse configuration (no getter in the ABI) — the *capacity* is
  measured (~2.25 stETH idle), the *config* is not readable. Does not change payability (still out of scope).
- **BLOCKED:** event reconstruction / deep historical pins need an archive RPC (`M-008`); free endpoints serve
  `eth_call` historical state only ~120 blocks back and `eth_getLogs` only ~2,000 blocks / ~10,000 recent.
- **UNKNOWN:** nothing else in scope is unread. All 12 contracts have been read statically and every
  state-changing external path measured or proven gated.

---

## 6. STATUS & NEXT

- Stage: `post_window_readonly`. Execution on gate-bound targets is **not authorised** after 2026-12-25T04:45Z;
  this tick and all recent ticks are read-only. Renewal is operator-held — see `findings/RENEWAL-REQUEST.md`
  and `docs/RENEWAL.md` (the agent cannot mint a code).
- **VERDICT (restated):** no payable candidate. If the loop continues, the only productive direction is to keep
  one cheap four-pool drift pin per tick to catch a new event, and to re-open static review only if the router
  or a treasury implementation slot changes on-chain (upgrade) — nothing in the current state justifies further
  spend on the same surfaces.
