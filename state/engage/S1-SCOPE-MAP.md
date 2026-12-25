# S1 — SCOPE MAP (IPOR, Immunefi) — measured 2026-12-24

RPC: Alchemy eth-mainnet (verified, block 0x197734b). Read-only chain access only.

## In-scope assets -> implementation mapping (EIP-1967 slot, verified by eth_getCode/eth_getStorageAt)

| in-scope proxy | impl | size (B) | identified family (selector Jaccard) |
|---|---|---|---|
| 0x77Fe…e3b5 AmmStorageWeEthProxy | 0x4f4f1613e9bb13e874d1d066dfeb2aacfe84ef8c | 24064 | AmmStorageBaseV1 (0.67) |
| 0xcC2f…4196 AmmTreasuryWeEthProxy | 0xb1c0ccb170f0af6ec8ad6a8622d0136fb744f0c0 | 12759 | AmmTreasuryBaseV2 (0.47) |
| 0x6339…eE4E AmmTreasuryEthProxy | 0x30ae182cc30d312dd4f2824c635b8dc5f805153c | 12759 | AmmTreasuryBaseV2 (0.47) |
| 0x16d1…26fd IporProtocolRouterProxy | 0xcc735caf5354415308dbd826e9734a70b69461d6 | 20036 | IporProtocolRouterEthereum (0.69) |
| 0x1370…7Dc9 AmmTreasuryUsdcProxy | 0x866d6c951c4b29120e5a545440280ad8d4a0eb49 | 12974 | AmmTreasury (0.47) |
| 0x28BC…b687 AmmTreasuryUsdtProxy | 0xabcb3ad4f5ec4f662c4e253916d952244049a82b | 12974 | AmmTreasury (0.47) |
| 0xB3d1…4ba5 AmmStorageUsdcProxy | 0x91c35e8edc103468692d2394b48b0b3d228f6ab1 | 24259 | AmmStorage (0.62) |
| 0x364f…B1CE AmmStorageUsdtProxy | 0x622827f76a106aa9f4399d8e2f5ff9822a593f2e | 24259 | AmmStorage (0.62) |
| 0x7c0e…1a88 ipUSDC (no proxy) | — | 8827 | IpToken (0.56) |
| 0xaC5B…6125 ipweETH (no proxy) | — | 11157 | IpToken (0.65) |
| 0xc404…1F0c ipstETH (no proxy) | — | 8057 | IpToken (0.62) |
| 0x9Bd2…edC6 ipUSDT (no proxy) | — | 4412 B | IpToken (0.65) — **added S27** (byte count; ipUSDC is also 4412 B) |

### S27 scope reconciliation (2026-12-25, read-only)
- OBSERVED: the Immunefi program asset list has **13 entries**; entry #3 **"Primacy of Impact"** is a
  program-level designation (`url=https://immunefi.com`, no address), not a contract. Net **12 contracts**.
- The 12th contract, originally absent from this map, is **ipUSDT `0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6`**
  (description "ipUSDT"); S11/M-018 had read only ipUSDC/ipweETH/ipstETH. Measured in `findings/S27-SCOPE-REAUDIT.md`:
  not a proxy, `name="IP USDT"`, `decimals=18`, `totalSupply=12839637170776289259984`, slot7 manager = ROUTER,
  30 PUSH4 selectors identical to ipUSDC, no permit/hooks, direct mint/burn → `IPOR_327`. Same hardened class, no bug.
  Confirmed live: `router.getAmmPoolsLensConfiguration(USDT).ipToken == 0x9Bd2…edC6`.

Notes:
- Three pairs are identical implementations (USDC/USDT share AmmTreasury+AmmStorage; ETH and weETH share AmmTreasuryBaseV2 family). One code bug can hit several assets.
- IP tokens are NOT upgradeable -> their code is frozen; AMM/Treasury/Router are upgradeable (admin can patch, so impact framing matters: "only initial attack counts").
- Repo HEAD (434327d, 2025-11-14, solc 0.8.26/cancun/optimizer 600) does NOT reproduce deployed bytecode (0/11 exact match).
  Deployments: usdc/usdt 2023-04-05, eth 2023-11-27, weETH 2024-03-14 -> pinned historical build is required before any finding is claimed.
- Identification is by 4-byte selector overlap (methodIdentifiers vs PUSH4 immediates), which survives compiler/optimizer drift; exact bytecode match requires the original solc+settings.

## Next (stage 1 remainder)
1. Pin exact commit per deployment date; build in worktree with historical solc; require exact runtime bytecode match (metadata stripped).
2. Only then: static pass (slither) + manual review on the matched source.
3. Priority surface for review: AmmTreasuryBaseV2 (swap/close/liquidation accounting), AmmStorage layouts (proxy storage, upgrades), Router (delegatecall surface, function id routing), IpToken (mint/burn accounting).
