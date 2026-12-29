# S97 — The AM-vault value-moving surface, measured: instant-withdrawal fuse sets, NAV decomposition wei-exact, market limits inert (M-350 … M-354)

Tick s70 · 2026-12-29T05:4xZ (sandbox clock) · read-only: `eth_call` / `eth_getStorageAt` only.
No transaction, no fork, no gate operation.
Stage: `post_window_readonly` (grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; renewal
operator-held, see `findings/RENEWAL-REQUEST.md`).

This tick closes the unit queued since s67/s68/s69: **`PlasmaVaultMarketsLib` +
`AssetDistributionProtectionLib.checkLimits` on the AM vaults** — "the only paths that can move
value during a flow through an in-scope pool", previously UNMEASURED. It is closed here at the
level that matters: *which vaults have a value-moving set at all*, and *whether the vault's NAV
decomposition is internally consistent*.

Sources used (deployed-era, bytecode-verified, not the repo HEAD):
- stETH AM vault `0xb8a45110…715e` — Sourcify `match`, matchId **23839746**, 65 sources
  (`findings/snapshots/s70-20261229T0542Z/steth-vault-sourcify.json`)
- USDC AM vault `0x43Ee0243…7cA2` — Sourcify `exact_match`, matchId **5453398**, 47 sources
  (already on disk from S95: `findings/snapshots/s95-20261229T0504Z/usdc-vault-sourcify.json`)
- Both builds declare the **same** slot constants (checked line by line): `FuseStorageLib.CFG_FUSES_ARRAY
  = 0xad43e358…ab00`, `PlasmaVaultStorageLib.CFG_PLASMA_VAULT_INSTANT_WITHDRAWAL_FUSES_ARRAY =
  0xd243afa3…ac00`, `MARKET_LIMITS = 0xc2733c18…f000`, `REWARDS_CLAIM_MANAGER_ADDRESS = 0x08c46928…2d00`,
  `PLASMA_VAULT_TOTAL_ASSETS_IN_ALL_MARKETS = 0x24e02552…7300`.

---

## M-350 (OBSERVED) — the withdraw-side market path is a **no-op on the stETH vault**

`PlasmaVault.withdraw()` (stETH build, `contracts/vaults/PlasmaVault.sol:664`) computes
`assetsToWithdrawFromMarkets = assets_ + WITHDRAW_FROM_MARKETS_OFFSET` (or `+ convertToAssets(sharesToRelease)*10001/10000`)
and calls `_withdrawFromMarkets(...)`, which runs
`PlasmaVaultMarketsLib.withdrawFromMarkets` only when `assets_ >= idle`. That function's loop is
guarded by `PlasmaVaultLib.getInstantWithdrawalFuses()`:

```solidity
address[] memory fuses = PlasmaVaultLib.getInstantWithdrawalFuses();
markets = new uint256[](fuses.length);
for (uint256 i; left != 0 && i < fusesLength; ++i) { ... instantWithdraw ... }
```

Measured at pin **26,733,961** (`0x197ed89`) and again at **26,733,967** (`0x197ed8f`):

| vault | instant-withdrawal fuses | supply fuses | idle | totalAssets() |
|---|---|---|---|---|
| stETH `0xb8a45110…715e` | **0** | 15 | 2.237120219807836829 stETH | 1975.990588540373675779 stETH |
| weETH `0x087b4042…a860` | **0** | 1 | 0 | 0 |

OBSERVED consequence: on the stETH vault `withdrawFromMarkets` loops **zero** times — no
delegatecall into a fuse, no `instantWithdraw`, no market balance re-read. `_updateMarketsBalances([])`
then runs `updateMarketsBalances([], …)`, which returns immediately (`_checkBalanceFusesDependencies([])`
short-circuits on `marketsLength == 0`, the loop is skipped, `deltasInUnderlying == 0` so the stored
total is not touched) after one unconditional `IPriceOracleMiddleware.getAssetPrice(asset)` read.
So the whole market leg of a withdraw on this vault is a **price-oracle read plus nothing**.

This independently re-derives S94/M-338 at two new pins and explains, mechanically, why the measured
exit wall is `ceil(idle·1e18/(1e18−fee))`: 1973.7547 of the vault's 1975.9906 stETH (99.88 % of NAV)
sits in supply fuses that the withdraw path **cannot reach**.

## M-351 (OBSERVED) — the actual value-moving set on withdraw, enumerated

Same pin. `MARKET_ID()` read on every element:

| vault | instant-withdrawal fuses | addresses (MARKET_ID) |
|---|---|---|
| USDC `0x43Ee0243…7cA2` | **6** | `0x465d639e…36a2`(1), `0xf6016a18…c34e`(4), `0x95acdf1c…485d`(3), `0x9425cc51…f217`(11), `0xd08cb606…c8df`(14) ×2 |
| USDT `0xAbAb980f…8E3e` | **7** | same five markets; `0xd08cb606…c8df`(14) appears **3×** |
| DAI `0x20e934c7…ac44` | **4** | `0xb48cf802…e9b`(15), `0xd08cb606…c8df`(14) ×2, `0x5e58d1f3…a88`(**200001**) |
| stETH / weETH | **0** | — |

OBSERVED: the three stable vaults are the ones where a withdraw can pull value out of markets, and
they are also the ones whose withdraw bound exceeds idle (S95/M-343: USDT 1.548× idle, USDC idle+8,248 wei).
The stETH/weETH vaults have no such set. INFERRED: "the AM leg can be rebalanced during a flow" is a
property of the **stable vaults only**; for the stETH vault the answer is settled negative by an empty array.

## M-352 (OBSERVED, wei-exact) — the NAV decomposition identity holds on all four vaults

Residual hunt first (this is the point of the measurement): a naive
`totalAssets() == idle + Σ totalAssetsInMarket` check **fails** on USDC/USDT/DAI by 2,329.46 USDC /
349.57 USDT / 11.07 DAI. Scanning market ids 1…250 does **not** remove it — because the missing
quantity is not a missing *amount*, it is a missing **term**. The deployed `totalAssets()` override is:

```solidity
function totalAssets() public view virtual override returns (uint256) {
    uint256 grossTotalAssets = _getGrossTotalAssets();               // idle + markets + rewardsClaimManager.balanceOf()
    uint256 unrealizedManagementFee = PlasmaVaultFeesLib.getUnrealizedManagementFee(grossTotalAssets);
    if (unrealizedManagementFee >= grossTotalAssets) { return 0; }
    ...
```

`_getGrossTotalAssets()` adds `IRewardsClaimManager(rewardsClaimManagerAddress).balanceOf()` when a
rewards claim manager is set. With that term included the identity closes **to the wei** at pin 26,733,967:

| vault | idle | stored markets | rewardsClaimManager.balanceOf() | unrealized mgmt fee | `totalAssets()` | residual |
|---|---|---|---|---|---|---|
| stETH | 2,237,120,219,807,836,829 | 1,973,754,672,863,508,197,957 | 0 (`0x2adf0b1f…90ce`) | 1,204,542,942,359,007 | 1,975,990,588,540,373,675,779 | **0** |
| USDC | 11,267,390,085 | 153,929,413,661 | 2,382,920,386 (`0x7a79b558…9aea`) | 53,466,094 | 167,526,258,038 | **0** |
| USDT | 11,111,648,450 | 62,049,578,051 | 357,343,979 (`0x2d1a21f4…2792`) | 7,774,560 | 73,510,795,920 | **0** |
| DAI | 1,075,031,521,067,770,857,853 | 5,348,481,203,547,208,643,450 | 12,012,063,205,806,181,119 (`0x1f8397de…ded0`) | 939,591,516,681,490,585 | 6,434,585,196,304,104,191,837 | **0** |

Also wei-exact in the same run: `stored PLASMA_VAULT_TOTAL_ASSETS_IN_ALL_MARKETS == Σ totalAssetsInMarket`
(residual **0** on all four; non-zero market ids: stETH {1, 7, 14, 20, 44}, USDC {14}, USDT {1, 11},
DAI {14, 200001}). The 1,973.75 stETH in stETH markets is therefore booked, not phantom, and the
2,329.46 "USDC hole" was my instrument's missing leg, not the vault's.

INFERRED: no phantom or double-counted NAV in any of the four vaults at this pin; IPOR's
`maxWithdraw`-based AM valuation (S24/M-074) reads a NAV that is fully decomposed and sourced.

## M-353 (OBSERVED) — the market-limits protection is **not activated** on any vault

`AssetDistributionProtectionLib.checkLimits` opens with `if (!isMarketsLimitsActivated()) return;`
and `isMarketsLimitsActivated()` is `limitInPercentage[0] != 0` (slot 0 of the `MARKET_LIMITS` struct is
the activation sentinel). Measured on all five vaults at the same pin: **sentinel = 0**, and every
per-market limit read (`limitInPercentage[1,3,4,7,11,12,14,15,19,44,200001]`) is **0**.

OBSERVED consequence: on these vaults `checkLimits` returns immediately — the per-market exposure cap
enforces nothing, and the only real limits on a withdraw are (a) the fuses' own liquidity and (b) the
`WithdrawManager` fee (stETH build). This is a *governance/risk configuration* observation on
third-party (non-scope) vaults, not a protocol bug; recorded so that no later tick models
`checkLimits` as an active constraint.

## M-354 (OBSERVED, re-confirms S24/M-074 at a new pin) — `maxWithdraw` is NAV-valued, not idle-capped

At pin 26,733,967: stETH treasury `0x63395EDA…eE4E` holds 2,844,611,436,591,447,877,984 shares;
`maxWithdraw(treasury)` = **31,405,526,299,380,093,019** = `shares·totalAssets/totalSupply` **exactly**,
while the vault's idle is only 2.237120 stETH. Same equality for USDC (90,577.701113) and USDT
(17,202.639102). So `maxWithdraw` is not liquidity-capped on either build, the M-074 "gap = 0" result
still holds 288,901 blocks later, and IPOR's exchange rate legitimately counts AM value that the vault
cannot pay out instantly. Consistent with S94/M-339: what caps a withdrawal is the **fee**, not the
valuation.

---

## Payability

**No finding, not payable.** This tick characterises the AM vaults (non-scope dependencies holding
in-scope pool assets) and finds (i) the stETH withdraw path's market leg dead by construction,
(ii) the stable vaults' value-moving fuse sets enumerated, (iii) the NAV decomposition wei-exact with
no phantom term, (iv) no active market limit. Nothing here is reachable from an in-scope entry point
as a value leak; S28 verdict stands.

## Method rules (binding, extends the set)

- **(50)** A residual in a balance identity is a missing **term** before it is a missing **amount**:
  enumerate the term list from the deployed source (`rewardsClaimManager.balanceOf()`, the unrealized
  fee) *before* widening a market-id scan — 2,329 USDC of "phantom NAV" was exactly one unmodelled
  term (M-352). A scan that keeps a residual after 250 ids is evidence about the formula, not the ids.
- **(51)** An empty fuse array is a **positive** measurement of a dead code path, not an absent
  measurement: with 0 instant-withdrawal fuses, `withdrawFromMarkets` cannot delegatecall anything and
  the source's own loop guard proves it (M-350). Report it as a closed surface, with the array length
  printed next to the path it disables.

## Reproduce from clean state

```bash
python3 -m pip install --quiet pycryptodome   # only for standing-watch.sh, not needed here
env -u RPC -u NYX_RPC RPC=https://eth.drpc.org python3 findings/harness/am-market-surface.py
#  -> A impl/asset/idle/TA/TS, B instant fuses + MARKET_ID, C supply fuses, D NAV identity,
#     E limits sentinel + per-market limits, F treasury shares/NAV        (raw: market-surface.raw)
```

Raw artefacts in `findings/snapshots/s70-20261229T0542Z/`:
`steth-vault-sourcify.json` (Sourcify v2, matchId 23839746), `market-surface.raw` (pin 26,733,961),
`market-id-scan.raw` (pin 26,733,967, ids 1…250), `market-total-stored.raw` (pin 26,733,967, M-352/M-354).

## Standing watch, s70

```
WATCH 0x197ed82 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 float=0.025628328806696185 AM=31.405526693741963230 LP=30.359384763172745221 coverage=1.035303x rate=1.163201057195598906
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90577.704905 LP=92619.273518 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17202.639822 LP=17055.276882 surplus=898.585890 coverage=1.052687x
```

Block `0x197ed82` = **26,733,954**. All six drift terms 0; 24 paused / 52 not-paused of 76 with
0 DISAGREE; WIRING GREEN; coverage byte-identical to s65–s69 (USDC surplus 708.639481 /
USDT 898.585890 unchanged since M-045). pycryptodome installed first (eighth tick in a row).
Raw `findings/snapshots/watch-s70-20261229T0542Z/`.
