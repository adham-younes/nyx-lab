# S42 — DEPLOYMENT DATED TO 2022-08-15, AND THE LEGACY SOLVENCY HISTORY CLOSED FROM BLOCK ONE

Tick 2026-12-26T04:40Z. Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z).
Unit of work: **s16_legacy_deploy_solvency** (queued by S41 §6.1) — walk the legacy measurement back to the
deployment so the pre-v2 history is closed end-to-end instead of from block 17.1 M.
Read-only: `eth_call` / `eth_getCode` / `eth_getStorageAt` / `eth_getBlockByNumber` on archive state (drpc).
**No transaction, no fork, no gate operation, no wrapper.**

| file | produced by |
|---|---|
| `findings/snapshots/20261226T0435Z/deploy-scan.txt` | `legacy-am-valuation.py --deploy-scan 15000000 16000000` |
| `findings/snapshots/20261226T0435Z/generation-scan-full.txt` | `legacy-am-valuation.py --generation-scan 15346642 17100000 12` |
| `findings/snapshots/20261226T0435Z/ladder-low.txt` | `legacy-am-valuation.py 15346642 15350000 15400000 15500000 15600000 15700000` |
| `findings/snapshots/20261226T0435Z/ladder.txt` | same harness, pins 15.8 M … 17.0 M |
| `findings/snapshots/20261226T0435Z/ladder-17100000.txt` | same harness, pin 17.1 M (re-run after an RPC 429) |
| `findings/snapshots/20261226T0435Z/ladder-a.txt` | first ladder run, before the strict `call()` of §5 — identical values |
| `findings/snapshots/20261226T0435Z/am-first-deposit.txt` | inline bisect, `totalBalance(treasury) > 0` window 15.90 M–16.00 M |

> **VERDICT — OBSERVED:** the two legacy pools were deployed on **2022-08-15** (blocks 15,346,522–15,346,642),
> not 2023-04-05 as S1 recorded. From the deployment block to 17.1 M the surplus
> `float + AM_value − rate·ipTokenSupply/1e18` is **never negative**: it is exactly 0 while both pools are
> empty (deploy … 15.35 M), then positive at every measurable pin, minimum `9,129.785654` USDC @18.0 M
> (S41, unchanged) and `9,382.834626` USDT @15.4 M. Reaching those pins required the **fourth** AssetManagement
> generation (`0xb6923eaa`, `getVersion()=1`) and exposed **16** EIP-1967 implementation changes in the pre-v2
> era alone. No payable candidate; **S28 stands.**

---

## 1. M-149 — OBSERVED (correction of S1): deployment is 2022-08-15, blocks 15,346,522–15,346,642

`--deploy-scan` bisects the first block carrying code for each in-scope legacy address (requires no code at the
low bound, code at the high bound, `eth_getCode` at each midpoint):

```
USDC.treasury 0x1370…7Dc9  first_code_block=15346642 ts=1660575067 2022-08-15T14:51:07Z   (680 B proxy)
USDC.storage  0xB3d1…4ba5  first_code_block=15346575 ts=1660574226 2022-08-15T14:37:06Z   (680 B proxy)
USDC.ipToken  0x7c0e…1a88  first_code_block=15346526 ts=1660573649 2022-08-15T14:27:29Z   (4412 B)
USDC.am       0x7aa7…f260  first_code_block=15346626 ts=1660574878 2022-08-15T14:47:58Z   (680 B proxy)
USDT.treasury 0x28BC…b687  first_code_block=15346639 ts=1660575016 2022-08-15T14:50:16Z   (680 B proxy)
USDT.storage  0x364f…B1CE  first_code_block=15346571 ts=1660574156 2022-08-15T14:35:56Z   (680 B proxy)
USDT.ipToken  0x9Bd2…edC6  first_code_block=15346522 ts=1660573596 2022-08-15T14:26:36Z   (4412 B)
USDT.am       0x8e67…d6b5  first_code_block=15346620 ts=1660574801 2022-08-15T14:46:41Z   (680 B proxy)
```

All eight land inside **25 minutes** (`14:26:36Z – 14:51:07Z`), in a 120-block window. `eth_getCode` is 0 B for
every one of them at 15,000,000, so the bound is tight in both directions.

**S1 said 2023-04-05.** That date is ~7.7 months late and is now superseded: everything S1/S2 pinned as
"the legacy build" is the *2023-02-22/2023-04-13* generation of a protocol that had been live since August 2022.

## 2. M-150 — OBSERVED: 16 EIP-1967 implementation changes in the pre-v2 era alone

`--generation-scan` walks **every** change of the EIP-1967 impl slot in a window (bisect to the block, then
continue from it). Window 15,346,642 → 17,100,000, six proxies:

| contract | impls (in order) | change blocks |
|---|---|---|
| USDC treasury | `0x72f8561b` → `0x6a259c31` → `0x8fcd17e8` → `0x473285a1` → `0xdb75be5a` → `0x371f6eb5` | 15,897,580 (2022-11-04) · 16,441,368 (2023-01-19) · 16,542,953 (2023-02-02) · 16,599,559 (2023-02-10) · 16,686,552 (2023-02-22) |
| USDT treasury | `0x72f8561b` → `0x0d552219` → `0x8fcd17e8` → `0xf739f3c3` → `0x80def4b6` → `0x473285a1` → `0xccadc4e6` → `0xb92635dd` | 15,897,561 · 16,441,360 · 16,541,297 · 16,542,141 · 16,542,956 · 16,805,476 (2023-03-11) · 17,038,213 (2023-04-13) |
| USDC storage | `0x644149b8` → `0x5f4829b1` | 16,542,936 (2023-02-02) |
| USDT storage | `0x644149b8` → `0x5f4829b1` | 16,542,138 (2023-02-02) |
| USDC AM | `0xb6923eaa` → `0xb512e32e` | 15,897,536 (2022-11-04) |
| USDT AM | `0xb6923eaa` → `0xb512e32e` | 15,897,520 (2022-11-04) |

Reading of this, INFERRED where it goes beyond the slot values:

* **The two pools ran different treasury implementations** for most of the v1 era (`0x6a259c31` vs
  `0x0d552219`), converged on a shared `0x8fcd17e8` (2023-01-19) and `0x473285a1` (2023-02-02), then diverged
  again — USDC ended the v1 era on `0x371f6eb5` (the impl M-145 recorded), USDT on `0xb92635dd`. Every earlier
  note that spoke of "the legacy treasury impl" as a single object was under-specified.
* **2022-11-04 is a coordinated upgrade:** AM (USDT 15:23:11Z, USDC 15:26:23Z) then treasuries (USDT 15:31:23Z,
  USDC 15:35:11Z) — four slots inside 12 minutes, and the same block range in which the AM first becomes
  economically used (§4).
* **2023-02-02 is a second cluster** (USDT treasury ×3 plus both storages, 13:04Z–18:38Z).
* AssetManagement generations now number **four**, not three: `0xb6923eaa` (`getVersion()=1`) → `0xb512e32e`
  (`getVersion()=2`) → `0xd9f0c6ff` (M-143) → `0x43Ee0243` (M-136).
* Trigger (ix) from S40 — *a treasury/AM/strategy pointer whose generation differs on re-read* — is therefore
  not an occasional event: it fired **16 times** before the v1→v2 upgrade, plus the two already dated
  (18,333,744 and 20,884,395). A present-state pin cannot see any of them; only re-reading at a historical
  block can.

## 3. M-151 — OBSERVED: the solvency ladder, deployment → 17.1 M

Each pin valued through the ABI of the generation in force: `<18,333,744` = `Stanley.totalBalance(treasury)` +
`Joseph.calculateExchangeRate()`; `≥18,333,744` = `AssetManagementUsdc.totalBalance()` + the v2 router lens
(S41). Surplus in wei (`float + AM − claim`), USDC / USDT:

| block | UTC | AM impl | USDC float | USDC AM | USDC surplus | USDT surplus |
|---|---|---|---|---|---|---|
| 15,346,642 | 2022-08-15 (deploy end) | `0xb6923eaa` | 0 | 0 | `null` (supply 0, no Joseph) | `null` |
| 15,350,000 | 2022-08-16 | `0xb6923eaa` | 0 | 0 | **0** | **0** |
| 15,400,000 | 2022-08-23 | `0xb6923eaa` | 181,320.908729 | 0 | **12,435,936,557** | **9,382,834,626** |
| 15,500,000 | 2022-09-09 | `0xb6923eaa` | 292,206.565711 | 0 | **15,685,902,428** | **13,197,240,691** |
| 15,600,000 | 2022-09-24 | `0xb6923eaa` | 395,322.004480 | 0 | **40,545,353,808** | **29,162,120,927** |
| 15,700,000 | 2022-10-10 | `0xb6923eaa` | 582,015.813375 | 0 | **44,133,686,100** | **29,667,956,297** |
| 15,800,000 | 2022-10-22 | `0xb6923eaa` | 605,932.905997 | 0 | **43,463,084,689** | **27,028,233,248** |
| 15,900,000 | 2022-11-04 | `0xb512e32e` | 689,323.508241 | 0 | **71,870,705,318** | **30,712,574,040** |
| 16,000,000 | 2022-11-18 | `0xb512e32e` | 513,229.820467 | 174,689.727866 | **58,795,998,057** | **69,124,328,367** |
| 16,250,000 | 2022-12-23 | `0xb512e32e` | 220,054.30 | 605,004.09 | **100,585,565,671** | **85,209,244,237** |
| 16,500,000 | 2023-01-27 | `0xb512e32e` | 801,831.27 | 2,405,494.78 | **69,642,011,840** | **75,041,166,689** |
| 16,750,000 | 2023-03-03 | `0xb512e32e` | 813,069.41 | 14,816,150.12 | **368,621,847,693** | **52,109,743,288** |
| 16,900,000 | 2023-03-24 | `0xb512e32e` | 658,316.02 | 10,805,825.09 | **99,593,413,718** | **20,108,303,656** |
| 17,000,000 | 2023-04-07 | `0xb512e32e` | 577,542.18 | 10,320,377.73 | **61,808,512,485** | **19,806,803,863** |
| 17,100,000 | 2023-04-22 | `0xb512e32e` | 557,383.33 | 10,590,633.95 | **59,779,999,768** | **30,375,477,629** |

* **Every measurable pin is ≥ 0, and 0 occurs only while both pools are empty.** No under-collateralised pin
  anywhere in 15,346,642 → head (this joins S41's 12 pins to cover 15.35 M → head).
* **New global minima:** USDC `9,129.785654` @18.0 M (S41, unchanged); USDT `9,382.834626` @15.4 M — i.e. the
  *earliest* measured pin, not a late-era one.
* The early-era surplus is **1.0 %–7.4 % of the claim** (12,435.94 / 168,884.97 = 7.36 % at 15.4 M; 368,621.85
  / 15,260,597.68 = 2.42 % at 16.75 M) and decays toward ~0.5 % by 17.1 M. Same direction as S40/M-142's
  2024-era ladder: the pool's real assets run ahead of the stored claim. Pool-favourable, not caller-extractable.
* Cross-generation agreement holds at the top of the ladder: the 17.1 M row reproduces S41/M-146
  (`59,779,999,768` / `30,375,477,629`) **to the wei** in an independent run (§5).

## 4. M-152 — OBSERVED: the AM vault existed from deployment but was economically unused for ~84 days

`Stanley.totalBalance(treasury)` returns **32 bytes of zero** (a real zero, length-checked — not the empty
return of M-147) at 15.35 M … 15.9 M for both pools; `milton.getAccruedBalance().vault` is 0 there too. The
first block with a non-zero position, bisected on that getter:

```
USDC first_nonzero_block=15918516 ts=1667828555 2022-11-07T13:42:35Z value=34,383.327202
USDT first_nonzero_block=15918492 ts=1667828267 2022-11-07T13:37:47Z value=26,775.931779
```

So the AssetManagement proxy was deployed on 2022-08-15 but received its first funds on **2022-11-07**, three
days after the 2022-11-04 coordinated upgrade (§2). Until then the entire pool balance sat in the treasury float
(`storage.getBalance()[3] = 0` at every pin ≤ 15.9 M), which is why the pre-16 M surplus equals `float − claim`
exactly.

## 5. M-153 — OBSERVED (method, M-147 enforced in code): empty returndata now aborts instead of becoming zero

M-147 was a *rule*; this tick made it a *property of the harness*. `call()` now raises `empty returndata` when a
JSON-RPC returns `0x`, so no quantity can be silently coerced to 0:

```python
raw = rpc("eth_call", [{"to": to, "data": "0x" + data}, hex(block)])
if not raw or raw in ("0x", "0x0"):
    raise RuntimeError("empty returndata")  # M-147: never coerce this to 0
```

Two consequences measured in this tick:

1. At the deployment block the v1 rate source (Joseph) has no code, so the run now reports
   `LP claim = n/a` / `surplus = null` — previously that path produced `rate = 0` and a phantom surplus.
2. Re-running the whole ladder under the strict harness changed **no** value at any overlapping pin
   (15.4 M … 17.1 M identical to the pre-strict run; 17.1 M identical to S41). The early-era AM zeros are
   therefore measured zeros, not empty returns.

Harness additions this tick (same file, `findings/harness/legacy-am-valuation.py`):
`--deploy-scan LO HI` (first block with code per in-scope address), `--generation-scan LO HI [MAX]` (every
EIP-1967 impl change, walked), per-pin `ts`, and the strict `call()` above.

## 6. What this does NOT prove

* **Solvency ≠ extractability.** A positive surplus is pool-favourable; nothing here pays a caller. M-137's
  "not extractable by the caller who creates it" is unaffected.
* **The pre-16 M AM valuation is a zero position, not a skipped valuation** — proven by the 32-byte zero plus
  `vault = 0` in the pool's own books — but the *reason* the protocol did not use the vault until 2022-11-07 is
  not established (deployment order, or a deliberate ramp).
* The 16 implementation changes are dated from the EIP-1967 slot only; **what** each impl changed is not
  reviewed here. Only `0x371f6eb5`/`0xb92635dd` (v1 pool, M-145), `0xb512e32e` (S41) and `0xd9f0c6ff` (S40) have
  been read.
* Joseph/Stanley/Milton/MiltonStorage/strategies remain **outside the 11 in-scope addresses**; they are read
  only as the in-scope contracts' own dependencies. No finding is claimed on them.

## 7. Verdict and queue

* **s16_legacy_deploy_solvency DONE.** Legacy history closed end-to-end: no under-collateralised pin from the
  deployment block to head.
* **M-149** corrects S1's deployment date by ~7.7 months; **M-150** shows the pre-v2 fleet was upgraded 16 times
  and that the two stable pools did not share an implementation for most of that era; **M-152** dates the AM's
  first use.
* **No new surface, no payable candidate; S28 stands.** Execution remains paused (post-window).

Queued next, in order:

1. the five standing read-only probes at a fresh pin (`freeze-margin-mechanism-probe.py`,
   `upgrade-watch-pin.py`, `full-pause-census.py`, `wiring-watch-pin.py`, `stake-flow-privilege-probe.py`);
2. `s17_stored_rate_vs_realised_yield` — the same harness rows already contain, per pin, the stored rate and the
   realised asset change; decompose the surplus trend into "fee accrued into the stored rate" vs "yield realised
   into assets" and test the S40/M-142 INFERRED mechanism as a number rather than a narrative;
3. static review re-opens only on a scoreboard trigger — (i)–(viii) as before, plus (ix) *a treasury/AM/strategy
   pointer whose generation differs on re-read*, now observed to have fired **18 times** in the fleet's life.

Renewal remains operator-held (`findings/RENEWAL-REQUEST.md`); executed work stays read-only.
