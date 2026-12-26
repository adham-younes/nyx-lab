# S40 — LEGACY AM VALUATION, 2/2: THE SURPLUS PRE-DATES THE MIGRATION (S39 HYPOTHESIS REFUTED)

Tick 2026-12-26T03:55Z. Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z).
Unit of work: **s13_surplus_provenance 2/2** + **s14_legacy_am_valuation** (queued by S39 §6.1).
Read-only: `eth_call` / `eth_getCode` / `eth_getStorageAt` on archive state (drpc) and Sourcify metadata.
**No transaction, no fork, no gate operation, no wrapper.**

| file | produced by |
|---|---|
| `findings/snapshots/20261226T0355Z/legacy-am-valuation.txt` | `findings/harness/legacy-am-valuation.py` (**new**, full ladder) |
| `findings/snapshots/20261226T0355Z/legacy-am-valuation-early.txt` | same harness, pins 17.1M/17.5M/18M/18.25M |
| `findings/snapshots/20261226T0355Z/src/AssetManagementUsdc.sol` | Sourcify v2 `?fields=sources`, impl `0xd9f0c6ff…2a7b` (matchId 2703332) |

> **VERDICT — OBSERVED:** the legacy surplus is a **stock that pre-dates the 2024-10-03 migration**, by a
> wide margin. At the last pre-migration block the surplus was `7,088.759224` USDC / `2,241.779485` USDT
> wei and one block later, after the position had been withdrawn into the treasury float, it was
> `7,088.755746` / `2,241.777829` — a delta of **−3,478 / −1,656 wei** (rounding). The migration moved
> the position at book value and created no value. **S39 §2's HYPOTHESIS ("the +7,088.755747 step is
> realised unbooked vault yield at migration") is REFUTED.** The same pass **corrects M-139**: the old AM
> was never unreadable — S39 probed it with the successor's ABI. No payable candidate; **S28 stands.**

---

## 1. M-140 — OBSERVED (correction of M-139): the old AM was probed with the wrong ABI

S39 concluded "every economic view of the old vault reverts with empty returndata". The old AM is **not**
the successor's contract type. From Sourcify (`/server/v2/contract/1/0xd9f0c6ff…2a7b?fields=sources,abi`,
`runtimeMatch: match`, matchId `2703332`, verifiedAt 2024-08-08) the implementation is
**`AssetManagementUsdc`** (flattened `contract AssetManagementUsdc is AssetManagement`, `getVersion = 2_000`).

Its economic surface, per the verified source, is:

```solidity
function totalBalance() external view returns (uint256) { return _calculateTotalBalance(_getStrategiesData()); }
function _getStrategiesData() { strategies[0].strategy = strategyAave;     strategies[0].balance = IStrategy(strategyAave).balanceOf();
                                strategies[1].strategy = strategyCompound; strategies[1].balance = IStrategy(strategyCompound).balanceOf(); }
function _calculateTotalBalance(...) { sum(strategy balances) + convertToWad(asset.balanceOf(this), _getDecimals()); }
```

There is **no** `maxWithdraw`, `convertToAssets`, `balanceOf(address)`, `totalSupply`, `decimals` or
`getConfiguration` in that ABI. Those belong to the **successor** `AmmPoolsAssetManagement`
(`0x43Ee0243…7cA2`, the pointer in force since 20,884,395). Calling them on the old contract reverts with
**empty returndata**, which S39 read as "unreadable". The S37 METHOD rule (b) predicted exactly this and
was not applied.

OBSERVED proof (selector presence inside the implementation runtime, `PUSH4 <selector>` at block 20,884,394):

```
impl 0xd9f0c6ff3f1fef05f483ee0255640c4f200d2a7b   totalBalance() -> True    maxWithdraw(address) -> False   strategyAave() -> True
```

OBSERVED answers at block 20,884,394 (USDC) — this is the whole "unreadable" contract answering:

| view | value |
|---|---|
| `asset()` | `0xA0b86991…eB48` (USDC) ✓ |
| `ammTreasury()` | `0x13700035…7Dc9` = the in-scope USDC treasury ✓ |
| `strategyAave()` | `0x77fcae921e3df22810c5a1ac1d33f2586bba028f` (680 B proxy) |
| `strategyCompound()` | `0xe5257cf3bd0efd397227981fe7bbd55c7582f526` (680 B proxy) |
| `totalBalance()` | **`1,164,119.290215123200220856`** (wad) |
| `paused()` / `getVersion()` | `false` / `2000` |

**Also corrected:** S39's "the old vaults hold 0 underlying and 0 aUSDC/aUSDT" checked the **Aave** leg
only. At 20,884,394 the position was 100 % in the **Compound** strategy
(`strategyCompound.balanceOf() = 1,164,119.290215`, `strategyAave.balanceOf() = 0.000000`), so the aToken
check could never have found it. The "fully unwound, no stranding" conclusion still holds, but for a
different reason and with the right evidence (see §2).

**INFERRED:** the 11,442 B impl is the *aggregated* contract; the two strategies are themselves 680 B
ERC-1967 proxies, i.e. the legacy AM value chain has three upgradeable layers
(AM proxy → AM impl → strategy proxy → strategy impl).

---

## 2. M-141 — OBSERVED: the migration is value-neutral; the surplus pre-exists it

Identity (M-090/M-137), same unit throughout (wad, then floored to 6-dec wei):

```
surplus = asset.balanceOf(treasury) + AM_value − rate·ipToken.totalSupply()/1e18
AM_value = maxWithdraw(treasury)          when the AM is the successor type  (≥ 20,884,395)
         = totalBalance()                 when the AM is the legacy type     (≤ 20,884,394)
```

| block | pool | AM type | float | AM value | LP claim | **surplus (wei)** |
|---|---|---|---|---|---|---|
| 20,884,394 | USDC | legacy `0x7aa7…f260` | 56,863.147455 | 1,164,119.290215 | 1,213,893.678445 | **7,088,759,224** |
| 20,884,395 | USDC | successor `0x43Ee…7cA2` | 1,220,982.441301 | 0.999999 | 1,213,894.685554 | **7,088,755,746** |
| 20,884,394 | USDT | legacy `0x8e67…d6b5` | 29,445.459067 | 983,710.245793 | 1,010,913.925375 | **2,241,779,485** |
| 20,884,395 | USDT | successor `0xAbAb…8E3e` | 1,013,156.242646 | 0.999999 | 1,010,915.464816 | **2,241,777,829** |

Deltas across the migration: **USDC −3,478 wei, USDT −1,656 wei** (0.0035 / 0.0017 of one asset unit).
The float gained exactly what the legacy AM had reported (`1,164,119.290215` wad booked →
`+1,164,119.293846` float, the 0.003631 difference being realised Compound yield inside the withdrawal
itself), the successor AM came up holding `0.999999` (the 1-unit treasuryBucket seed), and the LP claim
moved only by the per-block rate accrual.

**OBSERVED conclusion:** the migration re-pointed the vault pointer and transferred the position at book
value. **It created none of the surplus.** S39 §2's hypothesis (migration realised unbooked yield) is
refuted; the surplus existed at the previous block and, per §3, for at least 17 months before it.

---

## 3. M-142 — OBSERVED: extended ladder — the surplus is a 2024-era 1 % over-collateralisation, decaying to dust

`legacy-am-valuation.txt`, surplus in wei (`= /1e6` for asset units). Pins below 20,884,395 use the legacy
`totalBalance()`; pins at/above use `maxWithdraw(treasury)`.

| block | date (approx) | USDC surplus | USDT surplus | USDC pool claim |
|---|---|---|---|---|
| 18,000,000 | 2023-08 | **(AM impl `0xb512e32e…` — neither view exists, see §4)** | same | — |
| 18,500,000 | 2023-10 | **40,906,150,619** | 20,941,139,385 | 3,798,746.37 |
| 19,000,000 | 2024-01 | **19,151,962,157** | 24,852,433,913 | 2,382,292.23 |
| 20,000,000 | 2024-08 | **27,771,462,958** | 21,704,492,508 | 1,507,538.91 |
| 20,500,000 | 2024-09 | **21,220,672,440** | 25,118,975,823 | 1,332,934.39 |
| 20,800,000 | 2024-09 | **11,435,910,504** | 1,873,697,662 | 1,321,043.85 |
| 20,884,394 | 2024-10-03 | **7,088,759,224** | 2,241,779,485 | 1,213,893.68 |
| 20,884,395 | 2024-10-03 | **7,088,755,746** | 2,241,777,829 | 1,213,894.69 |
| 21,000,000 | 2024-10-19 | 7,047,398,931 | 3,478,505,077 | — |
| 23,000,000 | 2025-07-26 | 1,403,598,311 | 2,014,233,649 | — |
| 25,000,000 | 2026-05-01 | 708,639,482 | 898,585,891 | — |
| 26,000,000 | 2026-09-17 | 708,639,481 | 898,585,890 | — |
| head (26,711,9xx) | 2026-12-26 | 708,639,482 | 898,585,891 | 92,596.72 |

Consistency check: every pin ≥ 21,000,000 reproduces S39/M-137 to **±1 wei** (my `lp_claim` floors once,
M-137 floors twice) — the two harnesses agree.

**OBSERVED:** at every pin where the legacy AM exposes an economic view (≥ 18.5 M) the surplus is
**positive** — the pools were *over*-collateralised, by 1.0–1.5 % of the pool in 2024 (USDC 40,906 of
3.84 M at 18.5 M) and by 0.0008 % today. **No under-collateralised pin was measured.** The pre-migration
"-1,157,029.530991 deficit" printed by S39's run was the artefact of valuing the legacy AM at 0 with the
successor's ABI; it does not exist.

**INFERRED (mechanism, not a finding):** the stored exchange rate accrues per block from the pool's own
fee terms (vault fee ≈ 2.99e9 wei/s, M-034) and does **not** step up when the AM's strategy balance earns
in Compound/Aave. Realised strategy yield therefore lands in `assets` ahead of `claim` and accumulates as
an unowned surplus until redemption/rate-update absorbs it. It is pool-favourable, so no LP can lose from
it and no caller can capture it (a redemption pays at the stored, *low* rate — the redeemer leaves value
behind, M-137). Composition observed: at 19 M / 20.5 M / 20,884,394 the whole position sat in
`strategyCompound`; at 20 M / 20.8 M it sat in `strategyAave` — the manager moves the book between
strategies, each move re-pricing at withdrawal.

---

## 4. M-143 — OBSERVED (new watch dimension, extends M-125/M-136): the treasury and the AM are upgraded too, and one OLD generation has no economic view at all

At 17,100,000 / 17,500,000 / 18,000,000 (both pools):

* `treasury.getConfiguration()` **reverts with empty data** while the treasury has **680 B** of code and
  the storage proxy (680 B) and ipToken (4,412 B) are present. `INFERRED:` the *then-current* treasury
  implementation predates the `getConfiguration()` getter — the getter was added by a treasury upgrade.
  A present-state read cannot date that change (same blind spot as M-125/M-136).
* The AM proxies resolve to a **different implementation**: `0xb512e32e56f270e9a1dbd56be6fa7baf0014114b`
  (vs `0xd9f0c6ff…` from 18.5 M onward), which contains **neither** `totalBalance()` **nor**
  `strategyAave()` — a different ABI generation, so the value of the book before 18.5 M is **not yet
  measured**. First pin where the legacy ABI works: **18,500,000**.

**Capability limit (binding):** "the legacy pools were never under-collateralised" is proven here only for
blocks **≥ 18,500,000**. Earlier pins need the `0xb512e32e…` ABI (Sourcify lookup + its own value view);
until then, pre-18.5 M solvency stays **UNKNOWN**.

---

## 5. M-144 — OBSERVED (capability regression): `eth_getLogs` is not currently usable for this reconstruction

S39 §6.1 queued "value the old vault from `Transfer` logs, publicnode 10 k windows". That path is
**blocked in the current sandbox**, measured this tick (raw below):

| endpoint | query | result |
|---|---|---|
| publicnode | `eth_getLogs` USDC, 20,884,390..20,884,400 | **HTTP 403** `-32602 "Archive requests require a personal token. Get one at: https://www.allnodes.com/publicnode"` |
| publicnode | `eth_getLogs` USDC, 26,700,000..26,704,000 (37 k behind head) | **HTTP 403**, same message |
| drpc | `eth_getLogs` USDC, 100-block window @20,884,295 | **HTTP 408** `{"code":30,"message":"Request timeout on the free plan, please upgrade to paid plan"}` |
| 1rpc | `eth_getLogs`, 50-block window | `-32000 "method not available"` |

**CORRECTION to S38/M-133:** "publicnode accepts `eth_getLogs` in 10,000-block windows" no longer holds —
the refusal is now range-independent (`archive`), so it is not a window-size question. **Consequence:** the
log-reconstruction plan has to be replaced by *state* valuation, which is what this tick did (and it is
strictly stronger: it needs 4 calls per pin instead of 72 log pages).

---

## 6. Verdict

* **S39 HYPOTHESIS refuted** — the legacy surplus is a long-standing 2024-era over-collateralisation
  (1.0–1.5 % of pool), decaying to `708,639,482` / `898,585,891` wei, **not** a migration artefact.
* **M-139 corrected** — the legacy AM is fully readable with its own ABI (`totalBalance()`,
  `strategyAave()`, `strategyCompound()`), and the pre-migration position was in **Compound**, not Aave.
* **No under-collateralised pin** at ≥ 18,500,000 ⇒ no LP-value loss to report from this class.
* Nothing here is caller-reachable or payable. **No new surface; S28 stands.**

Queued next (in order):

1. `s15_legacy_early_solvency` — fetch Sourcify metadata for the **`0xb512e32e…`** AM implementation,
   derive its own value view, and measure the 17.1 M–18.4 M pins ⇒ closes the pre-18.5 M **UNKNOWN**.
2. the five standing read-only probes at the next pin (`freeze-margin-mechanism-probe.py`,
   `upgrade-watch-pin.py`, `full-pause-census.py`, `wiring-watch-pin.py`, `stake-flow-privilege-probe.py`).
3. static review re-opens only on a scoreboard trigger — including (viii) from S39: *any in-scope proxy
   whose impl or wired target differs from the S30/S36 baselines when re-read*; M-143 adds a ninth:
   *(ix) a treasury/AM/strategy pointer whose **generation** differs on re-read* (the fleet has at least
   2 AM impls, ≥ 1 pre-`getConfiguration` treasury impl, and a 3-layer AM value chain).

Renewal remains operator-held (`findings/RENEWAL-REQUEST.md`); executed work stays read-only.
