# S36 — STANDING WATCH TICK + NEW WIRING DIMENSION — 2026-12-26T02:22Z

Stage `post_window_readonly` (grant G-5c3e21e6a836 expired 2026-12-25T04:45Z). This tick is
**read-only**: `eth_call` / `eth_getStorageAt` / `eth_getCode` against a public mainnet RPC.
No transaction, no fork, no gate operation, no wrapper. Blocks **26,711,514 – 26,711,525**.

Purpose: run the whole standing recipe (four falsification triggers from S28/S32) at one pin, and
close a **gap in the watch itself** — every impl-slot pin so far observed the in-scope proxies but
not the router's *mutable* delegatecall wiring, which the owner can re-point without moving any slot.

Raw output: `findings/snapshots/20261226T0222Z/`
| file | probe |
|---|---|
| `block.txt` | head |
| `freeze-margin.txt` | `freeze-margin-mechanism-probe.py` (9 impl slots, buckets, freeze margin, writer gates) |
| `upgrade-watch-pin.txt` | `upgrade-watch-pin.py` (8 impl slots, ipToken code keccaks, four-pool pin, stETH wall) |
| `full-pause-census.txt` | `full-pause-census.py` (76 selectors × 2 read paths) |
| `weeth-dispatch-grid.txt` | `weeth-provide-dispatch-grid.py` (11-case provide grid) |
| `weeth-service-residue.txt` | `weeth-service-closure-pin.py` (router residue + redeem liveness) |
| `wiring-watch-pin.txt` | **new**: `wiring-watch-pin.py` (18 config pointers, AssetServices, governance config, code identity) |
| `router-impl-code-hash.txt` | **new**: keccak256 of router proxy + impl runtime |

---

## M-118 — OBSERVED: implementation slots unchanged (9/9), and the S1 size column is not a code-change signal

`freeze-margin-mechanism-probe.py` @26,711,514: **9/9 SAME** vs the S30 baseline, including the
stETH `AmmStorage` proxy `0x08a8Ec03…97c6` → impl `0x95257efe…a281` that S30 added to the watch.
`upgrade-watch-pin.py` @26,711,519 re-reads the same 8 proxy slots as S30/S32/S33/S34: all SAME.

New permanent baseline recorded this tick (no code keccak for the router existed in the record):

| target | runtime bytes | keccak256(runtime) |
|---|---|---|
| router proxy `0x16d1…26fd` | 177 | `0x14855f9ac06e56a8f3b7d7a8d3bd06867179107581206359c69b0855ff341906` |
| router impl `0xcc73…61d6` | 20,089 | `0x8e260cd5a0cc0663f69f512c7c077d4f11054bb6bf9fec38334bd7eb7a4c85ce` |

**Correction to avoid a false alarm:** S1's `size (B)` column for the *ipTokens* is not bytes — it
is `2 × bytes + 3` (the `cast code | wc -c` form): ipUSDC 8827 ↔ 4412 B, ipweETH 11157 ↔ 5577 B,
ipstETH 8057 ↔ 4027 B. S1's router figure (20036) fits neither unit and the current measurement
(20,089 B, 148 routeable selector constants — identical to S31's raw `# impl runtime 20089 bytes`)
must be used as the baseline. No code change is implied. OBSERVED sizes; the unit explanation is
INFERRED from the three ipToken pairs.

## M-119 — OBSERVED: the four immutable ipTokens are byte-identical to the S30 baseline

| token | bytes | keccak256(runtime) | vs S30 |
|---|---|---|---|
| ipUSDC `0x7c0e…1a88` | 4412 | `0xd0b52fed1a3487993a298e256ef21a3823c53a7fb93b88861bc2c506795d6cfb` | SAME |
| ipUSDT `0x9Bd2…edC6` | 4412 | `0x3d745ef0bc5d2fd27c12f2249984eaf9f927c301a553be2b90ed9d188beaa3db` | SAME |
| ipweETH `0xaC5B…6125` | 5577 | `0x4c10088bad3db1c1b18fe1e6b84c8af6fa9ef802d4977f10a8fdfb4767bd9098` | SAME |
| ipstETH `0xc404…1F0c` | 4027 | `0x882e759cdbf454be6b4873e5473b663204d9c1a7b29e5400c9dc9eff794b0f9a` | SAME |

## M-120 — OBSERVED: four-pool drift pin @26,711,519 (no drift beyond the vault fee)

| pool | ipToken supply | treasury float | AM leg | LP | coverage | rate |
|---|---|---|---|---|---|---|
| stETH | 26.099860015917816652 | 0.025623599487944907 | 31.392674427822836441 | 30.346527767934867145 | 1.035318 | 1.162708449372030625 |
| weETH | 0.438684912160995870 | 0.486320372188819783 | 0 | 0.486320372188819783 | 1.000000 | 1.108586957762390199 |
| USDC | 70196.480104 | 2750.208094 | 90555.259271 | 92596.827884 | 1.007653 | — |
| USDT | 12839.637171 | 751.222950 | 17200.767038 | 17053.404098 | 1.052692 | — |

USDC/USDT standing surplus `708.639481` / `898.585890` — **identical to the wei** to M-045 and to
every pin since S27. `maxWithdraw == convertToAssets` (gap 0) on both BaseV1 pools → trigger (iv)
`maxWithdraw < convertToAssets` **not fired**.

## M-121 — OBSERVED: freeze mechanism still reproduces; all bucket writers still `onlyRouter`

@26,711,514 the `stateDiff` override on the stETH AmmStorage proxy still drives the deployed code
to the freeze: `collatPF = lhs+1` (31,418,298,206,493,905,115) → `getLiquidityPoolBalance()`
reverts `SafeCast: value must be positive`, and the **in-scope router**'s
`getIpTokenExchangeRate(stETH)` reverts with the same string (control, no override = 1,162,708,456,237,321,231);
the exact boundary `collatPF = lhs − rhs` returns **LP = 0**. Layout re-confirmed by sentinel
(slot 202 collateral word, slot 203 `pubFee | treasury<<128` word). Bucket writers
`updateStorageWhenTransferToTreasuryInternal` / `…CharlieTreasuryInternal` still answer an EOA with
`0x83849d95` + `IPOR_008`. Freeze margin stETH `30.346527947117991175` (**96.5887 %**), weETH
`0.486320372188819783` (100 %, AM leg empty). Margin drift vs S34 (`30.346534935259818155`
@26,711,318) = `6,988,141,826,980` wei / 196 blocks = `3.565e10` wei/block ≈ `2.97e9` wei/s, which is
the S25/M-034 vault fee. Trigger (ii) *writer losing onlyRouter* **not fired**.

## M-122 — OBSERVED: pause census unchanged — 24 paused / 52 not, zero mismatches

`full-pause-census.py` @26,711,516: 76 state-changing selectors, read two independent ways
(storage `RouterFunctionPaused` slot 1,000,005 mapping and `paused(bytes4)`), **0 mismatches**;
7 selectors are absent from the impl's 148-constant compare set (as in S31). The 24 paused are
exactly `{stETH,USDC,USDT,DAI} × {pay,receive} × {28,60,90}d` `openSwap*` → trigger (iii) *an
openSwap selector unpaused* **not fired**.

## M-123 — OBSERVED: stETH exit wall unchanged (liveness only, out-of-scope root cause)

@26,711,519: vault `0xb8a45110…715e` totalAssets 1,973.972173776116523000 stETH / totalSupply
178,869.24014541; treasury 2,844.61143659 sh → NAV = `maxWithdraw` = 31.392674427822836441;
**idle 2.250461765041734101** (over-report 13.95×); `withdraw()` max `2.271303417569217447`,
first revert `2.271303417597768918` (+28,551,471 wei), `Error("BALANCE_EXCEEDED")`; bound-idle
0.020841652527483346 stETH. End-to-end `redeemFromAmmPoolStEth` with a state-override holder max
**1.960226297378540038 ipstETH = 2.279172 stETH = 7.510 %** of the 30.3465 stETH LP. Same wall,
same cause, same non-payability (S26/M-083..M-086).

## M-124 — OBSERVED: router residue is still dust → trigger (v) not fired

@26,711,516: router ETH `0` wei, stETH `1` wei, weETH `0`, WETH `0`, eETH `1` wei,
`getTotalEtherClaimOf(router)` `1` wei. The whole-balance credit surfaces (M-024/M-025b/M-029) are
therefore worth 1 wei; `redeemFromAmmPoolWeEth` from an EOA still answers `IPOR_403` (routed, alive).
weETH provide grid: 11/11 cases match S34 (zero→`WrongAmount(IPOR_004,0)`; weETH→weETH→`insufficient
allowance`; eETH→`0x8d6f21e1`; WETH→`SafeERC20: low-level call failed`; ETH positive control **OK,
minted 81,159,684,098,502,588 ipweETH** (drift-only vs S34's 81,160,555,936,692,434);
`msg.value!=amount`→`WrongAmount(IPOR_006,1)`; five `UnsupportedAssetPair(IPOR_017)` rows).

## M-125 — OBSERVED (NEW WATCH DIMENSION): the router's mutable wiring is unchanged

Every call the in-scope router makes to a service is a delegatecall to an address it reads from
**its own storage**, not from a proxy slot: `getConfiguration()` (18 pointers baked into the impl)
and `StorageLibBaseV1.AssetServices` (mapping at slot 1,000,012, per-asset `(pools, openSwap,
closeSwap)`), plus `getAmmGovernancePoolConfiguration(asset)` for the per-asset
storage/treasury/AM/charlie set. The owner can change the last two with
`setAssetServices` / `setAmmGovernancePoolConfiguration` **without moving any of the 9 proxy impl
slots**, so a green slot pin alone never proved the executed code path was unchanged. That gap is
now measured (new harness `findings/harness/wiring-watch-pin.py`, baseline embedded from S2/M-003
and S20/M-052):

- `getConfiguration()` selector `0x6bd50cef`, 18 static words: **18/18 SAME** (swapsLens
  `0x476c44e6…`, poolsLens `0x1f44c5ad…`, poolsLensBaseV1 `0xce96800a…`, assetManagementLens
  `0x1d4c4c07…`, openSwap `0x4ef45ecc…16d1`, closeSwapUsdt `0x11a02a63…56f9`, Usdc `0x9a9f6034…f8e8`,
  Dai `0x735b3fbc…c3d9`, closeSwapLens `0x066cbd24…`, poolsService `0x912ae5d9…f337`, governance
  `0xb64f7130…0470`, LM lens `0x769d54d2…`, pwToken lens `0x5a4fc8f9…`, flow `0xd3486d81…`, stake
  `0x3790383f…`, stEth/weEth/usdm sentinels).
- `AssetServices[asset]` (base = `keccak(abi.encode(asset,uint256(1000012)))`, 3 words each):
  **12/12 SAME** — stETH `(0xcd96ba89…ebbc, 0x0ccccdc5…b361, 0xa07f30cb…2734)`, weETH
  `(0x6966defb…a318, 0, 0)`, USDC/USDT all zero (legacy routes to the immutable services).
- `getAmmGovernancePoolConfiguration(asset)` selector `0x6e8b13c4`, 9 words × 4 assets:
  **36/36 SAME** — every asset keeps its (decimals, storage, treasury, AM), poolsTreasury
  `0x558c8eb9…b7e0`, charlieTreasury `0x75dc1059…299f`, both managers `0xb7be8279…3459`.
- **Executed-code identity** for the 19 distinct wired targets (bytes + `keccak256(eth_getCode)`),
  e.g. `ammPoolsService` 21,056 B `0x113a480e…80c8`, `stETH.pools` 21,339 B `0x0a748602…ec25`,
  `weETH.pools` 23,380 B `0x2eaf026c…da66`, `stETH.openSwap` 16,766 B `0x1b421f41…3c35`,
  `stETH.closeSwap` 24,521 B `0x341ad2d5…9399`, `ammOpenSwapService` 12,655 B `0x5cd537be…4554`,
  `ammGovernanceService` 12,531 B `0x25704316…2a74`. Full table in `wiring-watch-pin.txt`.

INFERRED: with the 9 proxy slots pinned (M-118) and the wiring pinned (M-125), every byte path the
in-scope router can execute is accounted for at this pin: no service re-point, no lens swap, no
treasury/AM swap, no code change at any wired address.

---

## Trigger scoreboard (S28 §5 / S32 §4)

| re-open trigger | measured | fired? |
|---|---|---|
| (i) an impl slot changes | 9/9 + 8/8 SAME; router code hash recorded | NO |
| (ii) a bucket writer loses `onlyRouter` | 6 writers, EOA → `0x83849d95` `IPOR_008` | NO |
| (iii) an `openSwap*` selector unpaused | 24/24 still paused, 0/76 mismatches | NO |
| (iv) `maxWithdraw < convertToAssets` | gap 0 wei stETH and weETH | NO |
| (v) non-dust router residue | ETH 0 / stETH 1 wei / weETH 0 / WETH 0 / eETH 1 wei | NO |
| (vi) **new**: router wiring re-pointed | 18+12+36 pointers SAME, 19 code hashes recorded | NO |

## Verdict

No new surface, no payable candidate; **S28 stands**. The engagement remains at
`post_window_readonly` with execution paused; renewal is operator-held
(`findings/RENEWAL-REQUEST.md`) and the agent does not issue, edit or extend a grant.

Standing recipe is now **four** read-only probes (all `eth_call` only):

```bash
python3 findings/harness/freeze-margin-mechanism-probe.py   # M-118/M-121
python3 findings/harness/upgrade-watch-pin.py               # M-119/M-120/M-123
python3 findings/harness/full-pause-census.py               # M-122
python3 findings/harness/wiring-watch-pin.py                # M-125 (new)
```
