# S69 — weETH backing measured through the weETH lane's own route (S68's last UNKNOWN)

Tick 2026-12-28T01:41Z–02:05Z · stage `post_window_readonly` · head pin **26,725,617** (`0x197ccf1`)
Read-only throughout: `eth_call`, `eth_getStorageAt`, `eth_getCode`. **No fork, no transaction, no gate
operation.** Grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z (renewal operator-held:
`findings/RENEWAL-REQUEST.md`).

Unit of work **s43_weeth_backing** — procedure rank (a): the one measurement the previous tick left open.
S68/M-217 reported weETH backing UNMEASURED because two wrong routes were tried (the router lens answers
`IPOR_017` and `storage.getExtendedBalance()` reverts empty). The weETH pool is **BaseV1**, so its own
route is the service's immutable wiring → treasury → storage → asset, never the legacy lens.

Harness (new): `findings/harness/weeth-pools-nav-probe.py` (read-only, heads `pools-am-nav-probe.py`
for `eth_call`/keccak; no fork, no cast).
Raw: `findings/snapshots/weeth-backing-20261228T0142Z/probe.txt`.

```bash
RPC=https://ethereum-rpc.publicnode.com python3 findings/harness/weeth-pools-nav-probe.py
```

> **VERDICT — no finding, one UNKNOWN closed.** The weETH pool is 100 % float (its AM vault is empty),
> fully backed at **1.108587** (accrued yield, not surplus), and a full-supply redemption is covered by
> **exactly 1 wei**. Zero weETH user flow since pin 26,704,531. Nothing payable; S28 verdict unchanged.

---

## 1. M-219 (OBSERVED) — the weETH lane's wiring, read from the service itself

| item | value |
|---|---|
| service (router delegatecall target) | `0x6966defb920d4d0aa8886feddc7f84e1b1c5a318` (`AmmPoolsServiceWeEth`) |
| `asset()` | `0xcd5fe23c85820f7b72d0926fc9b05b43e359b7ee` (weETH, 18 dec) |
| `ipToken()` | `0xac5b04988bc71bee96f8d93040777db3ef166125` (ipweETH, in scope) |
| `ammTreasury()` | `0xcc2ff2d38666723ea56c122097f6215b90d74196` (= `0xcC2f…4196`, **in scope**; impl `0xb1c0ccb1…f0c0`) |
| `ammStorage()` | `0x77fe3a8e8d1d73df54ca07674bf1bd6c5841e3b5` (= `0x77Fe…e3b5`, **in scope**; impl `0x4f4f1613…ef8c`) |
| `ammAssetManagement()` | `0x087b40429637f5366175b1c9379613b01d00a860` |
| `redeemFeeRate()` | `5_000_000_000_000_000` (0.5 %) |
| `wEth()` | `0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2` |

Cross-check: `treasury.asset()` returns the same weETH address as `service.asset()` (`SAME`), and
`ipweETH.balanceOf(treasury) = 0`. The address pair used in S32/S33 (`0x0d45315a…` treasury, `0x219a9264…`
storage) are the **implementation** contracts, not the proxies — the in-scope objects are the proxies above.

## 2. M-220 (OBSERVED) — `getLiquidityPoolBalance()` reconciles to the wei

```
storage getBalance()   collatPF=0 collatRF=0 iporPublicationFee=0 treasury=0 liqDeposits=0   (bucket_sum 0)
treasury.getLiquidityPoolBalance() = 486320372188819783
recomputed float + maxWithdraw - buckets = 486320372188819783        delta 0
```

This is the same identity S32/M-104 verified on the same bytecode: BaseV1 storage has **no** `liquidityPool`
or `vault` bucket, and every one of the five subtracted terms is zero on weETH. `getAccruedBalance()`
reverts **with empty revert data** — the exact quirk S32 §3 recorded at pin 26,711,146, reproduced at this
pin (OBSERVED, not interpreted).

## 3. M-221 (OBSERVED) — the weETH AM vault is empty: the pool is 100 % treasury float

| probe | value |
|---|---|
| `am.asset()` | weETH (`0xcd5f…b7ee`) |
| `am.totalSupply()` / `am.totalAssets()` | `0` / `0` |
| `am.balanceOf(treasury)` (shares) | `0` |
| `am.convertToAssets(0)` / `am.maxWithdraw(treasury)` | `0` / `0` |
| idle weETH held by the AM | `0` |
| `am.maxDeposit(treasury)` | `2^256−1` (uncapped, empty vault) |
| `NAV − maxWithdraw` gap | `0` wei |

⇒ The "AM leg" that dominates the stETH pool (30.35 of a 30.35 LP) **does not exist** on weETH: the whole
LP balance is `weETH.balanceOf(treasury)`. Consequence: the S24/S25 H1 class (`maxWithdraw < NAV` ⇒ mint below
NAV) has no object here, and the rebalance path (rebalancer-gated) has nothing to move. S32's weETH freeze
margin "100.0000 %, AM leg empty, `maxWithdraw = 0`" reproduces exactly.

## 4. M-222 (OBSERVED + UNKNOWN) — coverage is exact to the wei, with **no surplus**

```
ipweETH.totalSupply            = 438684912160995870
rate = LP / supply             = 1108586957762390198   (1.108586957762390198)
rate_nav (same, AM empty)      = 1108586957762390198
redeemFeeRate                  = 5e15 (0.5 %)
full-supply redeem, gross owed = 486320372188819782 wad
full-supply redeem, net  owed  = 483888770327875684 wad
exit capacity = float + maxWithdraw = 486320372188819783 wad
EXIT GAP (capacity − gross)    = +1 wei   => COVERED
```

Contrast with the stable pools, which keep a large cushion after a full drain (S17/S61: USDC **708.639481**,
USDT **898.585890** surplus). The weETH pool has **zero** surplus: `LP == supply × rate` and the treasury float
is the entire LP, so the last LP out is paid in full and leaves **1 wei** behind. That is arithmetic, not an
anomaly — the ratio > 1 (`1.108587`) *is* the accrued weETH yield, fully claimed by ipweETH holders.

**UNKNOWN (1 wei, logged, not payable):** the in-scope router's `getIpTokenExchangeRate(weETH)` returns
`1108586957762390199`, exactly **+1 wei** above `floor(LP·1e18/supply)` measured at the same block. A
same-block control on the sibling BaseV1 pool shows the lens is **not** generally ceiling-rounded:

| pool | LP | supply | lens | floor | lens−floor |
|---|---|---|---|---|---|
| stETH | 30354358079364229166 | 26099860015917816652 | 1163008462913275155 | 1163008462913275155 | **0** |
| weETH | 486320372188819783 | 438684912160995870 | 1108586957762390199 | 1108586957762390198 | **+1** |

Two candidate explanations survive (`ceil` in the weETH path, or a 1-wei difference in the LP the lens reads);
`floor((LP+1)·1e18/supply)` is excluded (it yields +3). Magnitude 1 wei = 1e-18 weETH — below any payable
threshold by ~18 orders of magnitude. Recorded as UNKNOWN; the discriminating test (recompute from each
candidate LP source at one pin) is queued, not re-litigated here.

## 5. M-223 (OBSERVED) — zero weETH user flow across the engagement

M-045 (pin 26,704,531) recorded `ipweETH supply 0.438684912160995870`, `treasury 0.486320372188819783`,
`AM 0`, `rate 1.108586957762390199`. At pin 26,725,617:

- `totalSupply = 438684912160995870` — **byte-identical**;
- `weETH.balanceOf(treasury) = 486320372188819783` — **byte-identical**;
- AM still `0`; lens rate still `…199`.

⇒ 21,086 blocks with **no** weETH provide/redeem/rebalance at all (weETH is not a rebasing balance, so an
identical float is a true zero-flow statement, unlike stETH — S65/M-204d hazard does not apply here).

## 6. M-224 (OBSERVED) — no hidden asset leg anywhere in this lane

| probe | value |
|---|---|
| `weETH.balanceOf(router)` | `0` |
| `eETH.balanceOf(treasury)` | `0` |
| ether.fi LP `getTotalEtherClaimOf(treasury)` | `0` |
| `ipweETH.balanceOf(treasury)` | `0` |
| `weETH.totalSupply()` | `2035820942429315127592142` |

⇒ The weETH LP's only asset leg is the 0.48632 weETH float; the S33/M-111 "whole-claim eETH credit" surface is
still inert (treasury and router claims both ≈0), and no ipToken is stranded in scope (matches S68/M-216).

## 7. M-225 (OBSERVED) — implementation identity unchanged at this pin

| proxy | impl | runtime bytes | keccak |
|---|---|---|---|
| router `0x16d1…26fd` | `0xcc735caf…61d6` | 20,089 | `0x8e260cd5…4c85ce` |
| treasury stETH `0x6339…ee4e` | `0x30ae182c…153c` | 12,812 | `0x5e6d6744…09e11e` |
| treasury weETH `0xcc2f…4196` | `0xb1c0ccb1…f0c0` | 12,812 | `0x0d45315a…98e9217` |
| storage weETH `0x77fe…e3b5` | `0x4f4f1613…ef8c` | 24,117 | `0x219a9264…32e0a9` |

All four equal the S53/M-197 baseline keccaks ⇒ **no upgrade** across 26,718,543 → 26,725,617 for these
slots (and `admin` slot empty on all). The `0x0d45315a…` / `0x219a9264…` identifiers quoted in S32/S33 are
**code hashes**, not addresses — a mixing of the two columns is what made the earlier address reads look
inconsistent; the S1 scope map's impl **addresses** are the correct ones.

## 8. M-226 (INFERRED) — the weETH backing UNKNOWN is closed

weETH backing = `treasury.getLiquidityPoolBalance() = 0.486320372188819783 weETH` against
`ipweETH.totalSupply = 0.438684912160995870`, ratio **1.108587**, i.e. **backed ≥ 1:1 by the pool's own LP
claim**, with the excess equal to accrued weETH yield (same shape as the stable pools' surplus, S2).
Exit capacity covers a full-supply gross redemption to the wei. No AM coupling, no hidden leg, no
privileged writer exercised, zero flow.

**Falsification triggers (re-open if any becomes true):**
- `am.balanceOf(treasury) > 0` on weETH (a rebalance happened) with `maxWithdraw < convertToAssets`;
- `treasury.getLiquidityPoolBalance() < ipweETH.totalSupply()` (backing below 1.0);
- any nonzero weETH bucket in `storage.getBalance()` (collateral/liquidation deposits appearing);
- any `provide*`/`redeem*` weETH log (flow returning), which S68's Transfer census would now show.

**Method note for future ticks:** for BaseV1 pools read the wiring from the **pools service immutables**
(`asset/ipToken/ammTreasury/ammStorage/ammAssetManagement`) — S68's `backing` stage instead used the legacy
pools-service config getter, which answers `IPOR_017` for stETH/weETH and made a measurable pool look
unreachable.
