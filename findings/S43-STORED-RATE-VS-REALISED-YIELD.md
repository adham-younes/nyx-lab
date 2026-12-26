# S43 — STORED RATE vs REALISED YIELD: the surplus decomposed, and M-142's mechanism refuted

Tick 2026-12-26T04:45Z. Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z).
Unit of work: **s17_stored_rate_vs_realised_yield** (queued by S42 §7) — turn S40/M-142's *narrative*
("yield lands in assets ahead of the claim and accumulates as an unowned surplus") into a measured number,
or refute it.
Read-only: `eth_call` / `eth_getCode` / `eth_getStorageAt` on archive state (drpc).
**No transaction, no fork, no gate operation, no wrapper.**

| file | produced by |
|---|---|
| `findings/snapshots/20261226T0445Z/decompose-v1.txt` | `legacy-am-valuation.py --decompose 15400000 15600000 15900000 16000000 16250000 16750000 17000000 17100000` |
| `findings/snapshots/20261226T0445Z/decompose-v2.txt` | same harness, pins 18.5 M, 19 M, 20 M, 20,884,394, 21 M, 23 M, 26 M |
| `findings/snapshots/20261226T0445Z/decompose-smoke.txt` | first two-pin run (17.1 M / 26 M) that exposed the identity errors of §2 |

Exact command shape (RPC defaults to drpc; `RPC=` overrides):

```bash
python3 findings/harness/legacy-am-valuation.py --decompose <pin> [<pin> ...]
```

> **VERDICT — OBSERVED:** in the v1 era the pool's *accrued* vault word equals the AssetManagement's live
> balance **to the wei at 16/16 pin-pool pairs**, and every wei of AM change since settlement is booked into
> the liquidity-pool word (G1 == G2, 16/16). Realised strategy yield is therefore **inside** the claim, not
> ahead of it. The surplus decomposes exactly into
> `surplus = cPF + cRF + soap + R` (v1) and `surplus = float + vault − LP − I5` (v2), where `R` is a measured
> token-vs-book residual. **M-142's INFERRED mechanism is refuted in both eras.** No payable candidate;
> **S28 stands.**

---

## 1. What the two book views are (method, measured)

* `storage.getBalance()` = the pool's **last settled** copy: `[collateralPayFixed, collateralReceiveFixed,
  liquidityPool, vault]`, wad.
* `treasury.getAccruedBalance()` = **Milton's live view** of the same four words; its `vault` word is
  recomputed at call time from `Stanley.totalBalance(treasury)`.
* The v1 exchange rate is `Joseph.calculateExchangeRate() = (accrued.LP − soap)·1e18 / ipTokenSupply`.
  Using the *settled* LP here would understate the claim by `G1` (measured `9,277,354,999,999,928,473` … `2,636,424,705,999,996,450,842` wad).

`getSoapIndicators()` is **ABSENT from both the v1 storage impl (`0x5f4829b1…c1d2`) and the v1 treasury impl
(`0x371f6eb5…9d29`)** — checked with `PUSH4 <selector>` against the *impl* code, not the 680 B proxy
(decisions 2026-12-26T04:05Z (b)). So SOAP is only **implied** (`soap = accrued.LP − claim`) and every soap
number below is labelled INFERRED; it reproduces S42's independent figure at 17.1 M USDC (`−1,120.483011`)
to the wei.

## 2. Two identities from the first smoke run were WRONG (recorded, then fixed)

The first cut assumed the settled books were the claim's basis and that `vault == AM` in `storage.getBalance()`.
Both are false, and the smoke run at 17.1 M / 26 M showed it as residuals of 350,661.99 and 88,607,763.48 —
i.e. the "identity" absorbed the entire AM position. Corrected: the claim's basis is the **accrued** view
(v1) and the claim carries AM yield by construction (v2). The harness was rewritten before any number was
written down; `decompose-smoke.txt` is kept as the record of the wrong version.

## 3. M-154 — OBSERVED: AM yield is inside the claim in the v1 era (16/16)

`G1 = accrued.LP − settled.LP` (interest accrued into the stored rate since the last settlement) and
`G2 = accrued.vault − settled.vault` (AM value change since the same settlement):

| pin | pool | G1 (wad) | G2 (wad) | G1−G2 | AM − accrued.vault |
|---|---|---|---|---|---|
| 15.4 M – 15.9 M | both | 0 | 0 | 0 | 0 |
| 16,000,000 | USDC | 9,277,354,999,999,928,473 | same | **0** | **0** |
| 16,000,000 | USDT | 32,048,351,999,999,995,225 | same | **0** | **0** |
| 16,250,000 | USDC | 80,504,166,999,999,864,747 | same | **0** | **0** |
| 16,250,000 | USDT | 111,584,238,999,999,825,227 | same | **0** | **0** |
| 16,750,000 | USDC | 2,636,424,705,999,996,450,842 | same | **0** | **0** |
| 16,750,000 | USDT | 621,974,293,999,999,629,805 | same | **0** | **0** |
| 17,000,000 | USDC | 646,610,814,170,703,993,422 | same | **0** | **0** |
| 17,000,000 | USDT | 476,382,323,175,808,604,134 | same | **0** | **0** |
| 17,100,000 | USDC | 350,661,986,460,132,915,038 | same | **0** | **0** |
| 17,100,000 | USDT | 340,043,405,272,869,406,216 | same | **0** | **0** |

**OBSERVED:** `accrued.vault == AM.totalBalance(treasury)` at **16/16** pairs (delta 0 wad), and
`G1 == G2` at **16/16**. **INFERRED:** every wei the AssetManagement gains or loses since the last settlement
is added to (or removed from) the liquidity-pool word, hence enters `rate` and the LP claim. There is no
"unbooked AM yield ahead of the claim" in this generation.

## 4. M-155 — OBSERVED: v1 surplus is `cPF + cRF + soap + R`, and `R` is a token-vs-book residual

`R = float + accrued.vault − (accrued.cPF + accrued.cRF + accrued.LP)`. Because `G1 == G2`, this is also
`float − (settled.cPF + settled.cRF + settled.LP − settled.vault)` — the treasury's token balance minus the
pool's settled books. Asset units (6 dec):

| block | UTC | pool | surplus | cPF+cRF | implied soap | R | R/claim |
|---|---|---|---|---|---|---|---|
| 15,400,000 | 2022-08-24 | USDC | 12,435.936558 | 12,145.861386 | -6.436983 | 296.512155 | 0.176% |
| 15,400,000 | 2022-08-24 | USDT | 9,382.834626 | 9,191.346535 | -40.793006 | 232.281098 | 0.218% |
| 15,600,000 | 2022-09-24 | USDC | 40,545.353808 | 39,626.663366 | -63.201742 | 981.892184 | 0.277% |
| 15,600,000 | 2022-09-24 | USDT | 29,162.120927 | 28,681.118812 | -350.588232 | 831.590347 | 0.261% |
| 15,900,000 | 2022-11-04 | USDC | 71,870.705319 | 69,487.990099 | 18.286294 | 2,364.428926 | 0.383% |
| 15,900,000 | 2022-11-04 | USDT | 30,712.574041 | 29,057.277228 | -192.273627 | 1,847.570440 | 0.366% |
| 16,000,000 | 2022-11-18 | USDC | 58,795.998058 | 57,029.306931 | -931.015838 | 2,697.706966 | 0.429% |
| 16,000,000 | 2022-11-18 | USDT | 69,124.328368 | 60,555.336634 | 2,900.043225 | 5,668.948509 | 1.159% |
| 16,250,000 | 2022-12-23 | USDC | 100,585.565671 | 93,119.762376 | 132.626727 | 7,333.176568 | 1.012% |
| 16,250,000 | 2022-12-23 | USDT | 85,209.244237 | 74,305.960396 | -1,142.200300 | 12,045.484141 | 2.621% |
| 16,750,000 | 2023-03-03 | USDC | 368,621.847693 | 347,223.831683 | -2,532.541640 | 23,930.557650 | 0.157% |
| 16,750,000 | 2023-03-03 | USDT | 52,109.743289 | 32,142.514851 | 56.727604 | 19,910.500833 | 0.147% |
| 17,000,000 | 2023-04-07 | USDC | 61,808.512485 | 50,477.594059 | -2,019.948742 | 13,350.867167 | 0.123% |
| 17,000,000 | 2023-04-07 | USDT | 19,806.803864 | 0.000000 | -0.000000 | 19,806.803864 | 0.190% |
| 17,100,000 | 2023-04-22 | USDC | 59,779.999768 | 47,314.376238 | -1,120.483011 | 13,586.106542 | 0.123% |
| 17,100,000 | 2023-04-22 | USDT | 30,375.477629 | 10,445.534653 | -61.921678 | 19,991.864654 | 0.229% |

The identity is asserted in the generating script (`surplus == cPF + cRF + soap + R`) and holds at **16/16**.

* `R` is **positive at 16/16** pins, from `232.281098` (15.4 M USDT) to `23,930.557650` (16.75 M USDC) —
  **0.12 %–2.62 %** of the claim. It is not a one-off donation: it moves up and down with the pool
  (13,350.87 → 13,586.11 USDC between 17.0 M and 17.1 M; 23,930.56 → 13,350.87 between 16.75 M and 17.0 M).
* At **17.0 M USDT** the collateral buckets and SOAP are both zero (`cPF=cRF=0`, `soap=−4.57e-13`) and the
  surplus is `19,806.803864` — i.e. **100 % of the surplus there is `R`**. That pin is the cleanest single
  demonstration that the surplus is the residual, not yield.
* The collateral term dominates early (`cPF+cRF` = 97–99 % of the surplus at 15.4 M–16.25 M) and the residual
  dominates late (`R` = 54 % at 16.75 M USDC, 100 % at 17.0 M USDT).

## 5. M-156 — OBSERVED: v2 surplus is `float + vault − LP − I5`; the rate carries AM yield there too

For `>= 18,333,744` the v2 books report `cPF = cRF = soap = 0`, and the claim comes from the router lens.
Measured, asset units:

| block | UTC | pool | surplus | claim−LP | AM−vault | I5 | float+vault−LP |
|---|---|---|---|---|---|---|---|
| 18,500,000 | 2023-11-04 | USDC | 40,906.150619 | 6,586.716712 | 5,022.783724 | 1,563.932988 | 42,470.083607 |
| 18,500,000 | 2023-11-04 | USDT | 20,941.139386 | 6,720.537030 | 6,670.658790 | 49.878240 | 20,991.017626 |
| 19,000,000 | 2024-01-13 | USDC | 19,151.962158 | 2,495.808394 | 2,683.321223 | -187.512828 | 18,964.449329 |
| 19,000,000 | 2024-01-13 | USDT | 24,852.433913 | -1,846.622062 | 420.609996 | -2,267.232058 | 22,585.201855 |
| 20,000,000 | 2024-06-01 | USDC | 27,771.462958 | 1,753.895043 | 830.805868 | 923.089175 | 28,694.552133 |
| 20,000,000 | 2024-06-01 | USDT | 21,704.492508 | 340.041579 | 310.937153 | 29.104425 | 21,733.596933 |
| 20,884,394 | 2024-10-03 | USDC | 7,088.759225 | 791.975924 | 150.397646 | 641.578278 | 7,730.337502 |
| 20,884,394 | 2024-10-03 | USDT | 2,241.779485 | 2,534.502241 | 2,286.169982 | 248.332260 | 2,490.111745 |
| 21,000,000 | 2024-10-19 | USDC | 7,047.398931 | 1,061.511825 | 378.573254 | 682.938571 | 7,730.337502 |
| 21,000,000 | 2024-10-19 | USDT | 3,478.505078 | 3,070.572673 | 2,728.183006 | 342.389667 | 3,820.894744 |
| 23,000,000 | 2025-07-26 | USDC | 1,403.598312 | 438.297242 | 418.047959 | 20.249283 | 1,423.847595 |
| 23,000,000 | 2025-07-26 | USDT | 2,014.233649 | 3,426.287302 | 3,424.465649 | 1.821653 | 2,016.055302 |
| 26,000,000 | 2026-09-17 | USDC | 708.639481 | 470.088803 | 470.088803 | **-0.000000** | 708.639481 |
| 26,000,000 | 2026-09-17 | USDT | 898.585890 | 73.354622 | 73.354622 | **-0.000000** | 898.585890 |

`I5 = (claim − LP) − (AM − vault)` is the part of the AM's value change the rate has **not** absorbed.
At 26 M it is `−4,750` / `−379` **wad** — below one AM unit (the AM is 8-dec, `1e10` wad), i.e. the rate
absorbs the AM value change exactly, up to decimals conversion. Earlier it is a lag term of
`−2,267.23 … +1,563.93` (≤ 9.7 % of the surplus at 20,884,394 USDC, 0 at 26 M). It never behaves like an
accumulating unowned surplus: it changes sign and decays.

## 6. M-157 — CORRECTION of S40/M-142: the "yield lands ahead of the claim" mechanism is refuted

S40/M-142 recorded (INFERRED): *"the stored exchange rate accrues per block from the pool's own fee terms and
does not step up when the AM's strategy balance earns in Compound/Aave. Realised strategy yield therefore
lands in assets ahead of claim and accumulates as an unowned surplus until redemption/rate-update absorbs it."*

Measured against that sentence:

1. **v1:** the claim's basis is `accrued.LP`, and `accrued.vault == AM.totalBalance()` to the wei at 16/16
   pins while `G1 == G2` at 16/16. The rate therefore *does* step with the AM's realised balance. Refuted.
2. **v2:** `claim − LP` equals `AM − vault` to within one AM unit at 26 M and to within a decaying lag term
   elsewhere. Refuted.
3. What is actually left over is `R` (v1) / `float + vault − LP` (v2): the treasury's token balance minus the
   pool's own settled books. That is a **bookkeeping residual**, not yield.
4. `R` cannot be the vault fee either: M-034's `2.99e9 wei/s` is `≈ 0.094` tokens per year, five orders of
   magnitude below `R` (13,586–19,992 tokens at 17.1 M).

**HYPOTHESIS (unresolved):** `R` is unbooked swap fee / unsettled interest / donations landing in the
treasury without a matching book entry. It cannot be resolved without event logs, and `eth_getLogs` is
unusable on every free endpoint measured (S38/M-133 obsoleted by S40/M-144; re-confirmed S42 §5). It stays a
hypothesis, not a finding.

## 7. What this does NOT prove

* **Solvency ≠ extractability.** `R` is pool-favourable: a redeemer is paid at the stored rate and leaves the
  residual behind (M-137). Nothing here pays a caller.
* No under-collateralised pin was measured; S41/S42's ladder is unchanged (this tick's 17.1 M rows reproduce
  them to the wei).
* `R`'s composition is **UNKNOWN**; only its size, sign and stability are measured.
* Joseph/Stanley/Milton/MiltonStorage remain outside the 11 in-scope addresses; they are read only as the
  in-scope contracts' own dependencies.

## 8. Verdict and queue

* **s17_stored_rate_vs_realised_yield DONE.** The surplus is now a closed-form number per generation:
  `cPF + cRF + soap + R` (v1) and `float + vault − LP − I5` (v2), with every term measured.
* **M-154/M-155/M-156 OBSERVED**; **M-157 corrects S40/M-142** (mechanism refuted, not the surplus itself).
* **No new surface, no payable candidate; S28 stands.** Execution remains paused (post-window).

Queued next: the five standing read-only probes at a fresh pin (`freeze-margin-mechanism-probe.py`,
`upgrade-watch-pin.py`, `full-pause-census.py`, `wiring-watch-pin.py`, `stake-flow-privilege-probe.py`).
Static review re-opens only on a scoreboard trigger (i)–(ix). Renewal remains operator-held
(`findings/RENEWAL-REQUEST.md`); executed work stays read-only.
