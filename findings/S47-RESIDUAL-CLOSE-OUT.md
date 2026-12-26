# S47 — RESIDUAL CLOSE-OUT: the 25-token `resid` is the open-swap liquidation deposits

Tick 2026-12-26T06:03Z–06:5xZ. Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired
2026-12-25T04:45Z). Unit of work **s21_residual_closeout**: close the one HYPOTHESIS that S44/M-160
parked ("what composes the 25-token `resid`?") and re-read the S28 open list as a whole.

Chain access: `eth_call` / `eth_getStorageAt` on **archive** state, plus Sourcify v2 metadata
(storage layout + source of the runtime-matched impls). **No fork, no transaction, no gate
operation, no wrapper.** RPC `https://eth.drpc.org` (archive; free plan: **batch ≤ 3**, 429 under
load — see §6).

Raw: `findings/snapshots/resid-20261226T0605Z/{fee-attrib-16750000.txt, fee-attrib-multi.txt,
outstanding-notional.txt, openswap-census-16750000-v2.txt, census-cache.json}`.

> **VERDICT — OBSERVED:** `resid = R − iporPublicationFee − treasury` is **exactly the sum of the
> liquidation deposits of the currently ACTIVE swaps** (`_LIQUIDATION_DEPOSIT_AMOUNT = 25` token-units
> per swap). Measured at block 16,750,000: USDC **526 ACTIVE × 25 = 13,150.000000** vs `resid`
> **13,149.999999556949612663**; USDT **37 ACTIVE × 25 = 925.000000** vs `resid`
> **924.999992783112471781**. The "25.000000-token lattice" of S44/M-160 is the deposit quantum, and
> the residual at head is *not* on that lattice because **no swap is open at head**. Nothing here is
> extractable; **S28 / "no payable candidate" stands.**

---

## 1. M-168 — OBSERVED: the six `_balances` words are named from source, not by position

S44 §7 left the word naming as "by position, not a verified source mapping". Sourcify v2 returns the
**storage layout** for the runtime-matched impl in force at the pin (`0x5f4829b1…c1d2`,
`MiltonStorage.sol`, `runtimeMatch: match`):

```
storageLayout: 254 0 _balances  t_struct(Balances)
  Balances: (uint128) totalCollateralPayFixed | totalCollateralReceiveFixed   -> slot 254 (offset 0 | 16)
            (uint128) liquidityPool           | vault                        -> slot 255 (offset 0 | 16)
            (uint128) iporPublicationFee      | treasury                     -> slot 256 (offset 0 | 16)
  MiltonStorage.getExtendedBalance() returns (cPF, cRF, LP, vault, iporPublicationFee, treasury)  [same order]
```

Raw reads at block **16,750,000** (`eth_getStorageAt`, slots 254/255/256) reproduce
`getExtendedBalance()` **to the wei** in both pools:

| pool | slot 254 lo / hi | 255 lo / hi | 256 lo / hi |
|---|---|---|---|
| USDC | `267,681,623,762,376,237,623,760` / `79,542,207,920,792,079,207,921` | `15,255,428,716,995,468,131,851,891` / `14,813,513,692,223,000,000,000,000` | `6,710,000,000,000,000,000,000` / `4,070,557,650,806,601,703,765` |
| USDT | `15,776,277,227,722,772,277,228` / `16,366,237,623,762,376,237,624` | `13,529,475,293,079,118,565,479,381` / `12,892,393,112,193,000,000,000,000` | `810,000,000,000,000,000,000` / `18,175,500,840,613,173,533,986` |

**OBSERVED:** identity holds word-for-word. S44's positional naming is now a **source-verified**
mapping; the caveat in S44 §7 is closed.

Wiring read from the same layout (OBSERVED, block 16,750,000): `MiltonStorage._milton` (slot 252) =
`0x1370…7Dc9`, `_joseph` (253) = `0xc52569b5…3277`; `Milton._miltonStorage` (306) = `0xB3d1…4ba5`,
`_asset` (302) = USDC, `_stanley` (304) = `0x7aa7b0b7…f260`. So the two in-scope legacy proxies are a
cross-linked **Milton (v8) / MiltonStorage** pair — consistent with S1's selector-based family labels.

## 2. M-169 — OBSERVED: the deployed constants (source-matched, both builds)

From the Sourcify source of the runtime-matched impls
(`MiltonUsdc.sol` @ `0x371f6eb5…9d29`, `MiltonUsdt.sol` @ `0x473285a1…97b0`):

| constant | value | consequence |
|---|---|---|
| `_IPOR_PUBLICATION_FEE` | `10 * 1e18` | the "live 10-token publication fee" S44 read on the treasury proxy at every pin is **this constant** (`_getIporPublicationFee()` returns it), **not** an accumulator. It carries no bucket state. Independent confirmation of M-159. |
| `_OPENING_FEE_RATE` | `1e16` | 1 % opening fee. |
| `_OPENING_FEE_FOR_TREASURY_PORTION_RATE` | `0` | in **both** builds the treasury bucket accrues **nothing** from opening fees; its only credit is `incomeFeeValue` on close (`_balances.treasury +` at source line ~5476). |
| `_LIQUIDATION_DEPOSIT_AMOUNT` | `25` | **25 token-units per swap**, returned as `liquidationDepositAmount * 1e18` (wad). |
| `_getMaxLpUtilizationPerLegRate()` | `25 * 1e15` | **trap:** the number 25 appears twice in one file at two different scales (`25e15` = 2.5 % utilization, `25e18` = the deposit). Only the latter is the `resid` quantum. |

## 3. M-170 — OBSERVED: `resid` is non-zero exactly when swaps are open

`getTotalOutstandingNotional()` (`0x5842f994`, present on the v1 storage impl) vs the reproduced
`resid` (`legacy-am-valuation.py --fee-attrib`, `RPC=https://eth.drpc.org`):

| pin | pool | notional PF + RF (tokens) | `resid` (tokens) | `resid / 25` |
|---|---|---|---|---|
| 15,900,000 | USDC | 66,716,284.38 | 525.000000606 | 21 |
| 15,900,000 | USDT | 28,550,277.23 | 299.999999336 | 12 |
| 16,250,000 | USDC | 80,799,159.87 | 1,924.999999368 | 77 |
| 16,250,000 | USDT | 71,775,712.32 | 775.000001414 | 31 |
| 16,750,000 | USDC | 124,337,514.71 | 13,149.999999557 | 526 |
| 16,750,000 | USDT | 3,107,745.05 | 924.999992783 | 37 |
| 17,000,000 | USDC | 25,136,115.82 | 524.999993293 | 21 |
| 17,000,000 | USDT | **0.000000** | **−0.000004855** | **0** |

**OBSERVED (8/8):** `resid > 0` at every pin that has outstanding notional; `resid = 0` (to 4.9e-6
tokens) at the only pin whose books are empty. `resid / 25` is an integer at every row — the count of
open-swap deposits. The implied average notional per deposit (84 k … 3.2 M) is in IPOR v1's traded
range, no free parameter.

## 4. M-171 — OBSERVED (decisive): `resid == Σ liquidation deposit of ACTIVE swaps`

New harness `findings/harness/openswap-deposit-census.py <pin>`: reads `_lastSwapId`
(slot 251, `uint32` at offset 20), then `getSwapPayFixed(id)` / `getSwapReceiveFixed(id)` for every id
1…lastSwapId and **keeps the row only when its `id` field equals the id asked for** (each getter
returns a zero struct for the other container — the bug that produced a wrong first pass, see §6).

```bash
python3 findings/harness/openswap-deposit-census.py 16750000
# 16750000 USDC: lastSwapId=1187 swaps_with_row=1187 | state=0 n=661 deposit=16525.000000 | state=1 n=526 deposit=13150.000000
# 16750000 USDT: lastSwapId=350  swaps_with_row=350  | state=0 n=313 deposit=7825.000000  | state=1 n=37  deposit=925.000000
```

| pool | ACTIVE (state=1) | Σ deposit of ACTIVE | `resid` (S44, reproduced this tick) | Δ |
|---|---|---|---|---|
| USDC | **526** | **13,150.000000** | **13,149.999999556949612663** | 4.43e-7 tokens (3.4e-11 rel.) |
| USDT | **37** | **925.000000** | **924.999992783112471781** | 7.22e-6 tokens (7.8e-9 rel.) |

**OBSERVED:** the identity is exact to the same tolerance S44 measured (≤ 7.3 asset wei), in both
pools, with a count that was measured independently from the balance sheet.

**INFERRED (mechanism, source-read):** at open, the payer transfers `collateral + liquidationDeposit +
fees`; the deposit is stored **per swap** (`IporSwap.liquidationDepositAmount`, `uint32`) and is *not*
folded into `totalCollateralPayFixed/ReceiveFixed` or `liquidityPool`; it is refunded on close. So the
deposit is cash the pool holds with **no book entry**, which is exactly what the `R` identity measures:

```
R = float + AM_value − (cPF + cRF + LP)
  = iporPublicationFee + treasury                 (named fee books, S44/M-158)
  + 25 × (# ACTIVE swaps)                          (liquidation deposits, M-171)
  + M-011 delta                                    (5.015318 USDC / 3.025005 USDT at head, S44/M-161)
```

**Corollary (OBSERVED consistency):** at head (26,712,5xx) `resid` is `5.015318` / `3.025005` tokens —
**not** a multiple of 25 — because the swap books are empty (`getBalancesForOpenSwap() = 0`,
S23/M-071; every `openSwap*` selector paused, S23/M-070). The 25-lattice of S44/M-160 was a property
of that era's open-swap population, not of a fee schedule. The arithmetic closes: the lattice term is
0 at head, and what remains is the already-known S2/M-011 delta.

**Out-of-sample check at block 17,000,000** (prediction registered before running: USDC 21 ACTIVE,
USDT 0 ACTIVE, from `resid/25` = 21 / 0):

```bash
python3 findings/harness/openswap-deposit-census.py 17000000
# 17000000 USDC: lastSwapId=1224 swaps_with_row=1224 | state=0 n=1203 deposit=30075.000000 | state=1 n=21 deposit=525.000000
# 17000000 USDT: lastSwapId=351  swaps_with_row=351  | state=0 n=351  deposit=8775.000000
```

| pool | ACTIVE | Σ deposit ACTIVE | `resid` | prediction |
|---|---|---|---|---|
| USDC | **21** | **525.000000** | 524.999993293107775864 | 21 ✅ |
| USDT | **0** | **0** | −0.000004854886862023 | 0 ✅ |

**OBSERVED:** the identity holds out of sample in both directions, including the empty side (USDT has
351 historical swaps and **zero** ACTIVE rows, matching `resid ≈ 0` to 4.9e-6 tokens).

## 5. Why this is NOT a finding (anti-overclaim)

* The deposit is the swap **buyer's own** refundable amount; it is returned on close. An attacker who
  opens a swap hands over 25 tokens and gets them back — no gain, no mispricing, no state advantage.
  The pool's accounting being "cash-rich by exactly the deposits" is the intended design.
* No swap can be opened at head: all `openSwap*` selectors are paused (S23/M-070) and the books are
  empty (M-071), so the term is currently 0 and cannot be grown by an unprivileged caller.
* Redemption pays the stored rate (M-137); the deposits do not flow to LPs or to any caller measured
  in S3–S46.

## 6. Method notes (binding)

* **drpc free plan rejects batches larger than 3** (`error.code 31`); a batch of 250/40 returns HTTP
  400 with that body, and sustained traffic returns **HTTP 429**. The harness backs off (2^n, 6 tries)
  at 0.25 s/request and checkpoints every 300 ids to `census-cache.json`.
* **`getSwapPayFixed(id)` / `getSwapReceiveFixed(id)` do not revert for an id that lives in the other
  container** — they return a zero struct (`id = 0`). A first pass that treated "non-empty result" as
  "present" produced 345/24 ACTIVE and 8,625/600 tokens (a *wrong* answer that still looked plausible
  because it was an exact multiple of 25). RULE: **key the row on its own `id` field**, never on
  "the call returned data".
* Archive state on drpc works for 2022–2023 pins (15.9 M–20.9 M); publicnode serves only ~head, so an
  archive-era pin on publicnode returns HTTP 403 (not a chain fact, S45 trap d).
* `_appointedOwner | _lastSwapId` share slot 251 (`uint32` at bit offset 160); read the word, shift 160.

## 7. Residual close-out (the S28 open list, one pass)

| residual (source) | verdict this tick |
|---|---|
| `resid` = 25-token lattice, composition UNKNOWN (S44/M-160, M-162) | **CLOSED** — `25 × # ACTIVE swaps` = liquidation deposits (M-171), exact in both pools |
| `getExtendedBalance()` words 4–6 named by position (S44 §7) | **CLOSED** — source layout + raw slots agree (M-168) |
| "live" publication fee = 10 tokens on the treasury proxy (S44 §1) | **CLOSED** — it is the constant `_IPOR_PUBLICATION_FEE`, not an accumulator (M-169) |
| `R` = unbooked swap fee / interest / donations (S43 §6) | **REFUTED** (already, S44/M-162) and now fully decomposed: fee books + deposits + M-011 delta |
| S2/M-011 delta `5.015318` USDC / `3.025005` USDT | **OPEN, bounded** — 0.7 % / 0.3 % of the surplus, protocol-favourable, not extractable (M-137). Unchanged. |
| Fusion vault instant-withdraw fuse config UNKNOWN (S28 §5) | **OPEN, out of scope** — third-party contract; does not affect payability |
| archive RPC needed for deep historical pins (S28 §5, M-008) | **PARTIALLY LIFTED** — drpc serves archive `eth_call`/`eth_getStorageAt` for 2022–2023 at head−0 (rate-limited, batch ≤ 3). `eth_getLogs` is still unusable. |
| freeze-input reachability (S11/M-019, S32, S45/M-165) | **CLOSED negative** — IPOR_008 / IPOR_013 gates, no unprivileged writer |
| weETH freeze input (S31/M-099) | **CLOSED negative** — buckets 0, no live `openSwap` selector |
| stETH exit wall (S25/S26/S28 §4, M-167) | **REAL, NOT PAYABLE** — out-of-scope vault, FIFO liveness only, attacker gains 0 |
| "nothing else in scope is unread" (S28 §5) | **HOLDS** — no new readable surface appeared; S46 scoreboard green 10 min before this tick |

## 8. Verdict and next

**M-168…M-171 OBSERVED.** The last unattributed term of the v1 balance sheet is named and measured;
the number it produces is an intended, refundable, non-extractable deposit. **No new surface, no
payable candidate; S28 stands.** Execution stays paused (post-window); renewal is operator-held
(`findings/RENEWAL-REQUEST.md`).

Next (cheap, in order): (a) ~~confirm the out-of-sample census at 17.0 M~~ **done, §4**;
(b) the standing five probes at a fresh pin (S46 baseline); (c) **stop** re-deriving the v1 balance
sheet — it is now fully decomposed and there is nothing left in it to measure.
