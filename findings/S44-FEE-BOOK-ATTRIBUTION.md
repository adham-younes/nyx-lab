# S44 — FEE-BOOK ATTRIBUTION: `R` was mostly the pool's own fee books, not unbooked yield

Tick 2026-12-26T05:20Z. Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z).
Unit of work: **s18_fee_book_attribution** — close the one HYPOTHESIS S43 left open ("what is `R`?"),
without event logs (unobtainable: S40/M-144 + S42 §5).
Read-only: `eth_call` / `eth_getCode` / `eth_getStorageAt` on archive state (drpc).
**No transaction, no fork, no gate operation, no wrapper.**

| file | produced by |
|---|---|
| `findings/snapshots/fee-attrib-20261226T0504Z/fee-attrib-v1.txt` | `legacy-am-valuation.py --fee-attrib 15400000 15600000 15900000 16000000 16250000 16750000 17000000 17100000` |
| `findings/snapshots/fee-attrib-20261226T0504Z/fee-attrib-v2.txt` | same harness, pins 18.5 M, 19 M, 20 M, 20,884,394, 21 M, 23 M, 26 M |

```bash
python3 findings/harness/legacy-am-valuation.py --fee-attrib <pin> [<pin> ...]   # RPC= overrides drpc
```

> **VERDICT — OBSERVED:** the settled books carry **two protocol buckets beyond the four balance words**:
> `storage.getExtendedBalance()` = `[cPF, cRF, LP, vault, iporPublicationFee, treasury]`. On every v1 pin
> `R == pubFee + treasury + resid` (16/16); the fee books explain **45 %–100 %** of `R`; `resid` is a
> **25.000000-token quantum** exact to < 8 asset wei at 16/16. At head **99.293 % (USDC) / 99.663 % (USDT)
> of the standing surplus is the pool's own two fee books**; what remains is `5.015318` USDC / `3.025005`
> USDT — exactly the S2/M-011 delta. Nothing here pays a caller; **S28 stands.**

---

## 1. Method: the buckets were already on chain (no logs needed)

S43 §6 left `R` = "unbooked swap fee / unsettled interest / donations" and called it unresolvable without
`eth_getLogs`. Too pessimistic: IPOR v1 tracks the protocol's own fee revenue in the **same storage
contract** as the balance, behind a getter S43 never called.

* `iporPublicationFee` — accumulated publication fee (flat fee per swap published).
* `treasury` bucket — the protocol's share of swap opening/closing fees.

Selector presence checked with `PUSH4` against the **impl in force at the pin** (never the 680 B proxy),
M-147/M-153 discipline:

| generation | storage impl | `getExtendedBalance()` | treasury impl | `getIporPublicationFee()` |
|---|---|---|---|---|
| v1 @15.4 M–16.25 M | `0x644149b8…1069` | **present** | `0x371f6eb5…9d29` / `0x473285a1…97b0` | **present** |
| v1 @16.75 M–17.1 M | `0x5f4829b1…c1d2` | **present** | `0x371f6eb5…9d29` (USDC), `0xb92635dd…8b21` (USDT) | **present** |
| v2 @18.5 M–26 M | `0x229e0b94…11fe` / `0x91c35e8e…6ab1` | **present** | `0x866d6c95…eb49` / `0xabcb3ad4…a82b` | **ABSENT** |

`getIporPublicationFee()` returning `0x` on every v2-era treasury impl is recorded as **UNKNOWN**, never
zero (M-147). `getExtendedBalance()` returned 6 words on every generation read.

## 2. M-158 — OBSERVED: `R = pubFee + treasury + resid`, 16/16 v1 pin-pool pairs

`R = float + accrued.vault − (accrued.cPF + accrued.cRF + accrued.LP)` (S43 §4). Token units, 6 dec:

| pin | UTC | pool | surplus | R | pubFee | treasury | fee books | resid | fee books / R |
|---|---|---|---|---|---|---|---|---|---|
| 15,400,000 | 2022-08-24 | USDC | 12,435.936558 | 296.512155 | 170.000000 | 1.512155 | 171.512155 | 125.000000 | 57.84 % |
| 15,400,000 | 2022-08-24 | USDT | 9,382.834626 | 232.281098 | 130.000000 | 2.281097 | 132.281097 | 100.000001 | 56.95 % |
| 15,600,000 | 2022-09-24 | USDC | 40,545.353808 | 981.892184 | 550.000000 | 106.892187 | 656.892187 | 324.999997 | 66.90 % |
| 15,600,000 | 2022-09-24 | USDT | 29,162.120927 | 831.590347 | 390.000000 | 216.590347 | 606.590347 | 225.000001 | 72.94 % |
| 15,900,000 | 2022-11-04 | USDC | 71,870.705319 | 2,364.428926 | 1,150.000000 | 689.428925 | 1,839.428925 | 525.000001 | 77.80 % |
| 15,900,000 | 2022-11-04 | USDT | 30,712.574041 | 1,847.570440 | 630.000000 | 917.570441 | 1,547.570441 | 299.999999 | 83.76 % |
| 16,000,000 | 2022-11-18 | USDC | 58,795.998058 | 2,697.706966 | 1,350.000000 | 872.706963 | 2,222.706963 | 475.000003 | 82.39 % |
| 16,000,000 | 2022-11-18 | USDT | 69,124.328368 | 5,668.948509 | 1,100.000000 | 4,143.948511 | 5,243.948511 | 424.999999 | 92.50 % |
| 16,250,000 | 2022-12-23 | USDC | 100,585.565671 | 7,333.176568 | 3,140.000000 | 2,268.176568 | 5,408.176568 | 1,924.999999 | 73.75 % |
| 16,250,000 | 2022-12-23 | USDT | 85,209.244237 | 12,045.484141 | 1,860.000000 | 9,410.484140 | 11,270.484140 | 775.000001 | 93.57 % |
| 16,750,000 | 2023-03-03 | USDC | 368,621.847693 | 23,930.557650 | 6,710.000000 | 4,070.557651 | 10,780.557651 | **13,150.000000** | 45.05 % |
| 16,750,000 | 2023-03-03 | USDT | 52,109.743289 | 19,910.500833 | 810.000000 | 18,175.500841 | 18,985.500841 | 924.999993 | 95.35 % |
| 17,000,000 | 2023-04-07 | USDC | 61,808.512485 | 13,350.867167 | 7,080.000000 | 5,745.867174 | 12,825.867174 | 524.999993 | 96.07 % |
| 17,000,000 | 2023-04-07 | USDT | 19,806.803864 | 19,806.803864 | 820.000000 | 18,986.803869 | 19,806.803869 | **−0.000005** | **100.00 %** |
| 17,100,000 | 2023-04-22 | USDC | 59,779.999768 | 13,586.106542 | 7,230.000000 | 5,981.106547 | 13,211.106547 | 374.999995 | 97.24 % |
| 17,100,000 | 2023-04-22 | USDT | 30,375.477629 | 19,991.864654 | 880.000000 | 18,986.864659 | 19,866.864659 | 124.999995 | 99.37 % |

* **OBSERVED:** identity holds 16/16 with no free parameter — every term is a stored word or a measured
  balance.
* **17.0 M USDT** is now the cleanest pin: `R` *is* `pubFee + treasury` to **−4.85e-6 tokens**; S43's
  "100 % of the surplus is `R`" becomes "100 % is two named protocol books".
* `R` is **not** monotone (23,930 → 13,350 USDC between 16.75 M and 17.0 M) because it is a sum of two
  accumulators that get **drained** when fees are swept, not a monotonically accruing yield term. That also
  explains the sign/scale changes S43 §5 recorded.

## 3. M-159 — OBSERVED: `pubFee` counts publications at exactly 10 tokens each

Every observed `iporPublicationFee` is an exact multiple of 10 tokens:
`10, 20, 40, 130, 170, 260, 270, 280, 350, 380, 390, 410, 440, 460, 510, 550, 630, 710, 810, 820, 880,
1,100, 1,150, 1,350, 1,860, 3,140, 6,710, 7,080, 7,230` (= 1…723 publications). Independent on-chain
confirmation of the M-006 constant (publication fee = 10 asset units), read from the accumulator rather
than the parameter getter. The 10-token quantum is also what makes the word-4 naming safe.

## 4. M-160 — OBSERVED: `resid` is a 25.000000-token quantum (max deviation 7.2 asset wei)

`resid = R − pubFee − treasury`; distance to the nearest multiple of `25e18` wad, in asset wei (1 wei = 1e12 wad):

```
125.000000 (0.32) | 100.000001 (0.91) | 324.999997 (3.15) | 225.000001 (0.79) | 525.000001 (0.61)
299.999999 (0.66) | 475.000003 (2.85) | 424.999999 (1.40) | 1,924.999999 (0.63) | 775.000001 (1.41)
13,150.000000 (0.44) | 924.999993 (7.22) | 524.999993 (6.71) | -0.000005 (4.85) | 374.999995 (5.30)
124.999995 (5.19)
```

**OBSERVED:** 16/16 residuals sit on a **25-token lattice** to better than 7.3 asset wei (relative error
< 3e-7); 15/16 are ≥ 0 and the 16th is `−4.9e-6` (zero within the same tolerance). The quantum is invariant
across both pools, both storage implementations and four orders of magnitude of `R`.

**INFERRED:** the source is credited in **whole 25-token steps** — a fee/rounding schedule, not a donation
(a donation has no lattice) and not interest (interest accrues continuously). No v1 getter read here names a
25-token fee, so the step size is unattributed.
**HYPOTHESIS (untested):** (a) the *live* treasury/developer bucket exceeds the settled copy by an amount
that settles in 25-token steps; (b) a strategy-side (Compound/Aave) valuation rounding that the AM's 8-dec
share price re-quantises. Decisive test needs a **live** bucket getter (absent on the generation in force:
v1 Milton exposes only `getIporPublicationFee`, `getBalance`, `getAccruedBalance`, `getVersion`) or logs
(unusable). Not a finding.

## 5. M-161 — OBSERVED: the v2 surplus is also dominated by the fee books, and the tail is M-011

| pin | UTC | pool | surplus | pubFee | treasury | fee books | surplus − fee books |
|---|---|---|---|---|---|---|---|
| 18,500,000 | 2023-11-04 | USDC | 40,906.150619 | 440.000000 | 9,408.065430 | 9,848.065430 | 31,058.085189 |
| 18,500,000 | 2023-11-04 | USDT | 20,941.139386 | 260.000000 | 19,843.215558 | 20,103.215558 | 837.923828 |
| 19,000,000 | 2024-01-13 | USDC | 19,151.962158 | 510.000000 | 9,579.449333 | 10,089.449333 | 9,062.512825 |
| 19,000,000 | 2024-01-13 | USDT | 24,852.433913 | 280.000000 | 19,880.201859 | 20,160.201859 | 4,692.232054 |
| 20,000,000 | 2024-06-01 | USDC | 27,771.462958 | 710.000000 | 10,216.323479 | 10,926.323479 | 16,845.139479 |
| 20,000,000 | 2024-06-01 | USDT | 21,704.492508 | 410.000000 | 20,588.153485 | 20,998.153485 | 706.339023 |
| 20,884,394 | 2024-10-03 | USDC | 7,088.759225 | 10.000000 | 13.905986 | 23.905986 | 7,064.853239 |
| 20,884,394 | 2024-10-03 | USDT | 2,241.779485 | 20.000000 | 20.129983 | 40.129983 | 2,201.649502 |
| 21,000,000 | 2024-10-19 | USDC | 7,047.398931 | 10.000000 | 13.905986 | 23.905986 | 7,023.492946 |
| 21,000,000 | 2024-10-19 | USDT | 3,478.505078 | 40.000000 | 40.724496 | 80.724496 | 3,397.780581 |
| 23,000,000 | 2025-07-26 | USDC | 1,403.598312 | 270.000000 | 233.920131 | 503.920131 | 899.678180 |
| 23,000,000 | 2025-07-26 | USDT | 2,014.233649 | 350.000000 | 360.562210 | 710.562210 | 1,303.671439 |
| 26,000,000 | 2026-09-17 | USDC | 708.639481 | 380.000000 | 323.624163 | 703.624163 | **5.015318** |
| 26,000,000 | 2026-09-17 | USDT | 898.585890 | 460.000000 | 435.560886 | 895.560886 | **3.025005** |

In v2 `cPF/cRF` are folded inside `LP`, so "surplus − fee books" is not expected to vanish mid-era; the head
is what matters:
**OBSERVED at head:** `surplus − (pubFee + treasury)` = `5.015318194987` USDC / `3.025004778440` USDT =
S2/M-011's delta (`+5.015318194987439873` / `+3.025004778440169712`) to within the v2 `I5` term
(`−4,750` / `−379` wad, S43 §5). **The standing surplus is 99.293 % / 99.663 % protocol fee books**; the
"unowned surplus" shrinks to `5.02` / `3.03` tokens.

**Correction to S43 §7 and to the S28 summary:** "the surplus is a bookkeeping residual of 708.639481 USDC"
must be read as "708.639481 USDC, of which 703.624163 is `iporPublicationFee` + `treasury` and 5.015318 is
the S2 residual". Both are protocol-favourable and neither is extractable (redemption pays the stored rate,
M-137).

## 6. M-162 — CORRECTION of S43 §6's HYPOTHESIS

S43 §6 said: *"`R` is unbooked swap fee / unsettled interest / donations landing in the treasury without a
matching book entry."*
* **REFUTED for the dominant part.** The publication fee and the swap-fee treasury share **do** have book
  entries — `getExtendedBalance()[4]` and `[5]` — and they account for 45 %–100 % of `R` (16/16).
* **What survives** is `resid`: 0 … 13,150 tokens on a 25-token lattice (§4), 0.12 %–3.6 % of the claim. Not
  yield (M-154/M-156), not the vault fee (M-034, five orders too small), not a donation (lattice).
  Composition **UNKNOWN**, now isolated to a single quantised magnitude.

## 7. What this does NOT prove (anti-overclaim)

* No extractability: `resid` and the fee books sit in the treasury and no measured call path pays them out.
  S28's "not payable" verdict is unchanged.
* `getExtendedBalance()` words 4–6 are named **by position**, not by a verified source mapping, on the older
  impls. The 10-token quantum (M-159) makes the word-4 naming safe; word 5 ("treasury") is corroborated by
  S6's independent head read (`380.0` / `323.624163`) and by agreement with `R` at 17.0 M USDT to 4.9e-6.
* No new in-scope contract was discovered; Milton/MiltonStorage/Joseph/Stanley stay outside the 11 in-scope
  addresses and are read only as the in-scope contracts' own dependencies.

## 8. Verdict and queue

* **s18_fee_book_attribution DONE.** `R`'s dominant component is named and measured; the residual is bounded
  and quantised; the head surplus is 99.3 %/99.7 % explained.
* **M-158 … M-162 OBSERVED**; **M-162 corrects S43 §6** (numbers untouched, hypothesis narrowed).
* **No new surface, no payable candidate; S28 stands.** Execution remains paused (post-window).

Queued next: the five standing read-only probes at a fresh pin (`freeze-margin-mechanism-probe.py`,
`upgrade-watch-pin.py`, `full-pause-census.py`, `wiring-watch-pin.py`, `stake-flow-privilege-probe.py`);
then static review only on a scoreboard trigger. The 25-token lattice is parked as a HYPOTHESIS with a named
decisive test (no live bucket getter exists on the deployed generation). Renewal remains operator-held
(`findings/RENEWAL-REQUEST.md`).
