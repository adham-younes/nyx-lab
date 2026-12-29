# S84 — The head-era numerator, measured: soap == 0 on all four pools, the legacy decomposition is wei-exact, and the standing watch's pause line was not a measurement

Tick **s57**, 2026-12-29T01:04Z–01:20Z (sandbox clock). Stage `post_window_readonly` (grant
`G-5c3e21e6a836` expired 2026-12-25T04:45Z; renewal is operator-held — `findings/RENEWAL-REQUEST.md`).
Chain access: `eth_call` / `eth_getBlockByNumber` / `eth_getCode` / `eth_getStorageAt` only.
**No transaction, no fork, no gate operation, no wrapper.** RPC `https://eth.drpc.org`, pins
**26,732,577 / 26,732,584 / 26,732,585** (drpc `eth_blockNumber` = `0x197e81b` at tick start).

Unit of work (`s57`): close the two items the brief carried after s56 —
(a) the standing watch reported `router.paused()` → `IPOR_012` and, separately, read a 1-wei
`GLPB·1e18//supply` vs lens-rate difference as *"soap ≈ 0, book empty"*. Both are **inferences**.
This tick replaces both with measurements, on all four in-scope pools.

Harness (new): `findings/harness/head-soap-four-pool.py` (imports the wei-exact ABDK/SoapIndicator
port from `legacy-numerator-soap.py`, S81/M-284).
Raw: `findings/snapshots/head-soap-s57-20261229T0104Z/{soap4.txt,soap4.json,pause-census.txt,reach-probe.txt,watch.txt}`.

```bash
NYX_RPC=https://eth.drpc.org NYX_OUT=findings/snapshots/head-soap-s57-20261229T0104Z/soap4.json \
  python3 findings/harness/head-soap-four-pool.py latest 2
RPC=https://eth.drpc.org python3 findings/harness/full-pause-census.py latest
NYX_RPC=https://eth.drpc.org python3 findings/harness/upgrade-watch-pin.py latest
```

> **VERDICT — no payable candidate; S28 verdict unchanged.** The head-era book is empty on all four
> pools and `soap == 0` **exactly** (not "≈ 0"), measured from the storage indicators and the oracle's
> accrued IBT price with no lens involved; the ported rate equals the lens rate to the wei on all four
> pools at two consecutive pins, including the two legacy pools, whose numerator decomposes wei-exactly
> as `storedLP + (AM convertToAssets(shares) − storedVault)`. The standing-watch line
> `router.paused() → IPOR_012` is a **non-measurement** (the bare selector is not routed); the
> authoritative pause reading at head is **24/24 `openSwap*` paused**, by two independent methods.

---

## 1. M-301 (OBSERVED) — `soap == 0` on all four pools at head, computed without the lens

Method: `soap = soapPayFixed + soapReceiveFixed` from `storage.getSoapIndicators()` (`0xcab41820`,
2 × 5 words) and `oracle.calculateAccruedIbtPrice(asset, block.timestamp)`, ported byte-exactly
(`SoapIndicatorLogic` + `InterestRates` + ABDK quad, S81). `N = GLPB − soap`; `rate = floor(N·1e18/supply)`.

| pool | book `getBalance()` | `si_pf` | `si_rf` | soap | N_port | rate_port | rate_lens | dRate |
|---|---|---|---|---|---|---|---|---|
| stETH @26,732,584 | `(0,0,0,0)` | `(0,0,0,0,1775814983)` | `(0,0,0,0,1775473595)` | **0** | 30,359,431,554,683,175,229 | 1,163,202,849,983,391,694 | 1,163,202,849,983,391,694 | **0 MATCH** |
| weETH @26,732,584 | `(0,0,0,0)` | `(0,0,0,0,0)` | `(0,0,0,0,0)` | **0** | 486,320,372,188,819,783 | 1,108,586,957,762,390,199 | 1,108,586,957,762,390,199 | **0 MATCH** |
| USDC @26,732,584 | `(0,0,0,0)` | `(0,0,0,0,1768917131)` | `(0,0,0,0,1770884543)` | **0** | — (see §2) | — | 1,319,396,418,561,518,093 | — |
| USDT @26,732,584 | `(0,0,0,0)` | `(0,0,0,0,1767732971)` | `(0,0,0,0,1770997643)` | **0** | — (see §2) | — | 1,328,337,163,870,550,807 | — |

Same result at 26,732,585 (stETH `dRate` 0, weETH `dRate` 0; see `soap4.txt`). Note the `si_raw` words
4 and 9 are **timestamps** (2026-04-10 / 2026-04-06 on the sandbox clock), not amounts: the indicator
is zero, so `soap_pf = soap_rf = 0` and `N = GLPB` identically.

**Consequences (OBSERVED / INFERRED):**
- OBSERVED: the head-era book is **empty on all four pools** (`collatPF = collatRF = 0`), and `soap`
  is **exactly zero** — the s56 inference ("1-wei rate difference ⇒ soap ≈ 0") is now a direct
  measurement. The head-era exit gap is therefore exactly 0, not "≈ 0".
- OBSERVED: this is the port's **first validation on weETH** (`dRate = 0` at two pins). The port had
  only ever been validated on stETH (S81/M-285). `ibt_price` for weETH is `1e18` exactly at both pins —
  the oracle reports a flat price for that asset, which is why the weETH rate only moves with the AM leg.
- INFERRED: with `soap = 0` and an empty book there is no settlement term for an attacker to move in
  either direction; the head-era rate is `GLPB/supply` and nothing else.

## 2. M-302 (OBSERVED) — the legacy numerator decomposes wei-exactly, with no soap term

The USDC/USDT treasuries are the legacy build and have **no `getLiquidityPoolBalance()`** (S6/M-010 —
empty revert, re-confirmed here: `glpb = None` on both). Hypothesis under test: the legacy lens
numerator is `N = storedLP + (AM_value − storedVault)`, i.e. cash-equivalent LP plus the AM mark delta.

| pool @26,732,584 | storedLP | storedVault | AM `convertToAssets(shares)` (6 dec) | AM value (wad) | AM delta | N_legacy | N_lens | dN | rate_port | rate_lens | dRate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| USDC | 91,357.971575726717683080 | 89,316.402963 | 90,575.415832 | 90,575.415832e18 | +1,259.012869 | 92,616.984444726717683080 | 92,616.984444726717680700 | +2,380 | 1,319,396,418,561,518,093 | 1,319,396,418,561,518,093 | **0** |
| USDT | 16,872.119761555879086551 | 17,019.482702 | 17,202.730165 | 17,202.730165e18 | +183.247463 | 17,055.367224555879086551 | 17,055.367224555879083881 | +2,670 | 1,328,337,163,870,550,807 | 1,328,337,163,870,550,807 | **0** |

Second pin (26,732,585) also `dRate = 0` for both pools (dN −22,670 / +5,715).

**Controls that make this a measurement, not a coincidence:**
- the AM vault is **denominated in the pool asset** (6 decimals): `totalAssets` 167,521.465787 USDC vs
  `totalSupply` 14,868,023.171826 shares — comparing the raw return against the wad books is a
  ×1e12 error, which is exactly what the first run produced (dRate −1.29e18). Scaling to wad is what
  makes `dRate` land on **0**; the unscaled run is kept in the same snapshot file as the negative control.
- `|dN| ≤ supply/1e18` is the rate-flooring bound (the lens floors `N·1e18/supply`). Observed |dN|:
  2,380 and 22,670 (USDC, bound 70,196), 2,670 and 5,715 (USDT, bound 12,839), 4 and 12 (stETH, bound 26),
  0 (weETH, bound 0) — every pool inside its own bound at every pin.
- both pools answer at **two consecutive blocks** with the same decomposition, so the match is not a
  single-pin artefact.

**INFERRED (and why it is not payable):** the legacy numerator has no `soap` term and no hidden third
term — the legacy rate is fully explained by `storedLP` plus the AM mark. The AM mark is quantised to
one asset wei (1e12 wad for a 6-decimal vault), so the legacy rate has a dead-band smaller than
`1e12/supply` ≈ 1.4e-8 relative; realising it would require a full-supply round trip for at most
0.000001 USDC, against a 5,000 ppm redeem fee. **No payable candidate.**

## 3. M-303 (OBSERVED, CORRECTION) — `router.paused()` is not a pause measurement

The standing watch (S83/M-300 and every tick before it) prints
`router.paused() = REVERT (execution reverted: IPOR_012) [selector not routed]`.
`IPOR_012` is `ROUTER_INVALID_SIGNATURE`: the **bare** `paused()` selector is not registered on this
router — the deployed function is `paused(bytes4)`. So that line measures *routing*, not pause state,
and "openSwap* blocked" cannot be inferred from it.

Authoritative pause reading at head, S31 method (`full-pause-census.py`, two independent reads —
storage `RouterFunctionPaused` slot 1000005 **and** `eth_call paused(bytes4)`):

| measurement | value |
|---|---|
| routeable selector constants in router impl `0xcc735caf…` | 148 (runtime 20,089 B) |
| rows compared | 133 lines / 76 selectors with a call result |
| storage vs call agreement | **76 AGREE, 0 DISAGREE** |
| `openSwap*` selectors paused | **24/24 paused = 1** (stETH, USDC, USDT, DAI × pay/receive × 28/60/90; the router routes no weETH openSwap) |
| router-level guard of the 52 unpaused selectors | 36 `nonreentrant`, **16 `owner`** |
| unpaused (`paused = 0`) set | `closeSwaps{StEth,Usdc,Usdt,Dai}`, `emergencyCloseSwaps{…}` (**owner**), `provideLiquidity{StEth,WEth,Eth,Usdc,Usdt,Dai,Usdm}`, `provideLiquidity(...)` dispatcher, `redeemFromAmmPool{…}`, `rebalanceBetweenAmmTreasuryAndAssetManagement{…}`, `stake/unstakeLpTokensToLiquidityMining`, 12 power-token selectors, `transferToTreasury`/`transferToCharlieTreasury`, liquidator/appointee setters (**owner**), `depositToAssetManagement`/`withdrawFromAssetManagement`/`withdrawAllFromAssetManagement` (**owner**), 5 `set*` governance setters (**owner**) |

Reachability probe from an unprivileged EOA `0x…dEaD` at 26,732,590 (`reach-probe.txt`), for the four
unpaused entries that move value without an obvious caller check:

| call | result |
|---|---|
| `transferToTreasury(stETH, 1)` | REVERT `IPOR_404` (same for USDC) |
| `transferToCharlieTreasury(stETH, 1)` | REVERT `IPOR_406` |
| `emergencyCloseSwapsStEth([], [], …)` | REVERT `IPOR_014` ⇒ function-level caller gate, not merely the `owner` router guard |
| `closeSwapsStEth([], [], …)` | REVERT `Address: low-level delegate call failed` (reaches the service, which rejects the empty array) — the expected shape |

Same 24/24 pause reading as S31 at 26,712,2xx, and the same unpaused set ⇒ **the pause state has not
changed** and the reachable surface is still: LP provide/redeem (USDC/USDT capped, weETH fee-correct),
closes (nothing to close — book empty, M-301), rebalance, LP staking, governance (owner-gated, M-009).
`emergencyCloseSwaps*` is unpaused but **owner-gated and targetless**: `IPOR_014` for an EOA, and all
four books are empty (M-301).

---

## 4. Standing watch at head 26,732,577 (`watch.txt`)

| item | value | vs baseline |
|---|---|---|
| 8 in-scope EIP-1967 impl slots | router `0xcc735caf…`, treasEth `0x30ae182c…`, treasWeEth `0xb1c0ccb1…`, treasUsdc `0x866d6c95…`, treasUsdt `0xabcb3ad4…`, storUsdc `0x91c35e8e…`, storUsdt `0x622827f7…`, storWeEth `0x4f4f1613…` | **8/8 SAME** |
| 4 ipToken runtime keccaks | `d0b52fed…` / `3d745ef0…` / `4c10088b…` / `882e759c…` (4412/4412/5577/4027 B) | **4/4 IDENTICAL** to 2026-12-28 baseline (`diff` clean) |
| four-pool drift | stETH LP 30.359431805641713397 cov 1.035303×; weETH 0.486320372188819783 cov 1.000000×; USDC 92,616.986858 cov 1.007651×; USDT 17,055.367683 cov 1.052686× | unchanged |
| stETH exit wall | end-to-end redeem max **1.964553594589233398 ipstETH** = 2.285174 stETH = **7.527 %** of LP; AM `maxWithdraw` 31.405573736210931410 vs idle 2.252404742230677845 (13.94×) | unchanged (third-party vault ⇒ not payable) |
| router reentrancy slot | 1 | unchanged |

---

## 5. Method notes (binding, appended to the S83 set)

19. A one-wei difference between two derived quantities is **not** evidence that a term is zero — it is
    evidence that the flooring is ≤ 1. Compute the term from its own inputs.
20. A vault/AM leg denominated in a 6-decimal asset must be scaled to wad **before** it is compared with
    a wad book; the unscaled comparison looks like a 1.29e18 discrepancy and is a unit error, not a bug.
    Keep the unscaled run as the negative control.
21. A revert string that names a *routing* error (`IPOR_012` ROUTER_INVALID_SIGNATURE) says nothing about
    the *state* being tested; a pause claim needs the storage flag or the `paused(bytes4)` getter, and
    both, if the claim is standing.

## 6. Next (s58)

1. `emergencyCloseSwaps*` is now measured as **owner/`IPOR_014`-gated** and targetless (the books are empty).
   What remains unread is the *service-side* emergency-close branch (fee/price treatment) — a
   forward-looking, non-payable note for the day a swap is open again.
2. Re-measure M-301/M-302 automatically on every tick (add `head-soap-four-pool.py` to the standing
   watch) so "soap == 0" is a per-tick observation rather than a one-off.
3. Nothing in the 11 in-scope addresses remains unmeasured at the *read* level; the remaining risk is in
   paths that need a live book (openSwap* paused) or governance (owner-gated).
