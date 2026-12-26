# S39 — SURPLUS PROVENANCE, 1/2: THE LEGACY POOLS WERE MIGRATED IN ONE BLOCK (20,884,395)

Tick 2026-12-26T03:35Z. Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z).
Unit of work: **s13_surplus_provenance** — the item queued by S38 §"VERDICT + QUEUED NEXT".
This tick is read-only: `eth_call` / `eth_getStorageAt` / `eth_getCode` / `eth_getBlockByNumber` /
`eth_getLogs`-free (no log scan was needed) against public mainnet RPCs. **No transaction, no fork,
no gate operation, no wrapper.**

RPC: `https://eth.drpc.org` (archive state, per M-132) unless stated. Head at the last probe: 26,711,833.
Raw output (committed): `findings/snapshots/20261226T0330Z/`

| file | produced by |
|---|---|
| `surplus-ladder.txt` | `findings/harness/surplus-provenance.py` (new this tick) |
| `legacy-am-migration.txt` | `findings/harness/legacy-am-migration-probe.py` (new this tick) |
| `bucket-scale-correction.txt` | inline probe (command quoted in §3) |
| `upgrade-watch-pin.txt` | `findings/harness/upgrade-watch-pin.py` (standing probe, fresh pin) |

> **VERDICT — OBSERVED:** the surplus question is answered for the *present* pin and a new upgrade
> event was found. Both legacy pools (`USDC`, `USDT`) were **upgraded in the same block, 20,884,395
> (2024-10-03T10:28:59Z)**: the `AmmStorage` implementation slot changed **and** the treasury's
> `assetManagement` pointer was re-pointed to a different vault. The standing surplus is **flow-
> dependent, always pool-favorable, bounded, and stable to the wei since block 25,000,000**
> (708,639,482 / 898,585,891 wei) — it is not a caller-reproducible accrual and not extractable by a
> single caller. No payable candidate; **S28 stands.** The tick's durable products are the migration
> record (M-136), a new historical-capability limit (M-139) and one 386-block view anomaly that is
> proven not to have moved the exchange rate (M-138).

---

## 1. M-136 — OBSERVED: one-block migration of both legacy pools

Bisection (`legacy-am-migration-probe.py`, predicate `treasury.getConfiguration().assetManagement`,
20,000,000 → 21,000,000):

```
USDC: first block with AM=0x43ee0243…7ca2 -> 20,884,395  (prev 0x7aa7b0b7…f260)
USDT: first block with AM=0xabab980f…8e3e -> 20,884,395  (prev 0x8e679c1d…d6b5)
```

Same block for both pools, and the storage implementation slot moved in the same block:

| pool | `AmmStorage` impl @20,884,394 | impl @20,884,395 (= head) | treasury `assetManagement` @394 → @395 |
|---|---|---|---|
| USDC | `0x229e0b9443b1f31d5cd0df69d50b9171667411fe` | `0x91c35e8edc103468692d2394b48b0b3d228f6ab1` | `0x7aa7b0b738c2570c2f9f892cb7ca5bb89b9bf260` → `0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2` |
| USDT | `0x98123c13af94bf49b5338d780551c45295de36da` | `0x622827f76a106aa9f4399d8e2f5ff9822a593f2e` | `0x8e679c1d67af0cd4b314896856f09ece9e64d6b5` → `0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e` |

**OBSERVED** at both pins: `treasury.getConfiguration()` = `[asset, 6, storage, assetManagement, router]`
with `storage` and `router` unchanged — only the vault pointer moved; the treasury float moved with it
(USDC float `56,863.147455` → `1,220,982.441301`, i.e. the old vault position was withdrawn into the
treasury in the same block; USDT float `29,445.459067` → `1,013,156.242646`).

**Why this matters for the standing watch:** the "9/9 EIP-1967 slots SAME" scoreboard is a *present-day*
reading. OBSERVED: at least one in-scope upgradeable contract (`AmmStorage` USDC/USDT) has changed
implementation at least once since the S1 pin, and the treasury's executed vault has changed without any
proxy slot moving (the same blind spot recorded as M-125 for the router). **The watch cannot date a
change; only a re-read at a new pin detects one.**

**INFERRED:** both keys live in treasury/storage *storage* (not immutables): the same `getConfiguration()`
view returned the old values at block 20,884,394 and the new ones at 20,884,395, i.e. the change is a
state write, not a redeploy of the treasury proxy (both treasuries stayed a 680 B ERC-1967 proxy).

## 2. M-137 — OBSERVED: surplus trajectory (post-migration ladder), the actual provenance answer

`surplus = asset.balanceOf(treasury) + newAM.maxWithdraw(treasury) − rate·supply/1e18/1e12`
(the M-090 identity; `rate = router.getIpTokenExchangeRate(asset)`), on archive state:

| block | UTC | USDC surplus (wei) | USDT surplus (wei) | USDC supply (ipUSDC) |
|---|---|---|---|---|
| 20,884,395 | 2024-10-03 | **7,088,755,747** | **2,241,777,830** | 1,065,862.278635 |
| 21,000,000 | 2024-10-19 | 7,047,398,932 | 3,478,505,078 | 972,258.763579 |
| 22,000,000 | 2025-03-08 | 3,234,049,176 | 6,269,691,336 | 1,617,082.910164 |
| 23,000,000 | 2025-07-26 | 1,403,598,312 | 2,014,233,650 | 209,144.188737 |
| 24,000,000 | 2025-12-13 | 1,591,163,202 | 1,374,417,610 | 185,372.738150 |
| 25,000,000 | 2026-05-01 | 708,639,482 | 898,585,891 | 153,353.424175 |
| 26,000,000 | 2026-09-17 | 708,639,482 | 898,585,891 | 70,285.196108 |
| 26,500,000 | 2026-11-26 | 708,639,482 | 898,585,891 | 70,206.169962 |
| 26,700,000 | 2026-12-24 | 708,639,482 | 898,585,891 | 70,196.480104 |
| 26,711,833 | head | 708,639,482 | 898,585,891 | 70,196.480104 |

(`upgrade-watch-pin.txt` prints `708.639481 / 898.585890` — that is the same wei count truncated to
6 dp; the wei values above are the exact readings.)

**OBSERVED consequences:**
- the surplus **moves with LP flows** (4 distinct regimes across 4 M blocks) — it is a per-flow residual,
  not a fixed donation and not a per-block interest accrual;
- it moved from `+7,088.755747` at the migration to `708,639,482` wei at block 25,000,000 and has been
  **bit-identical for the last 1,711,833 blocks** — consistent with a flat LP book (no
  provide/redeem in the legacy pools since 2026-05-01) and with the fact that a redemption pays at the
  stored rate and therefore leaves the residual untouched;
- on every pin measured the surplus is **pool-favorable** (assets > LP claim, coverage ≥ 1.0) and it is
  carried by the *remaining* LPs, not by the caller who caused it.

**HYPOTHESIS (not claimed, unfalsified):** the `+7,088.755747 / +2,241.777830` step exists because the
withdrawal from the old vault realised more than the book value the old integration reported (i.e.
unbooked vault yield), the same mechanism as the M-011/M-045 residue. **UNKNOWN:** the pre-migration
surplus value — the old vault cannot be valued from its own ABI (see §4). Closing that needs the
event reconstruction queued in M-008 (Transfer events on the old vault), not a view call.

## 3. M-138 — OBSERVED: a 386-block unit anomaly in `getBalance()[3]`, proven not to move the rate

At the migration block the 4th word of `AmmStorage.getBalance()` (the `treasuryBucket` counter) was
`123,200,220,856` — 1e12 smaller than the neighbouring readings — and it stayed there for 386 blocks:

```
# python3 - <<PY (see raw/bucket-scale-correction.txt for the full command)
b=20884395  bucket=123,200,220,856        (1.232e-7 if read as wad)  rate=1138885116666088313
b=20884400  bucket=123,200,220,856                                  rate=1138885132983011184
b=20884780  bucket=123,200,220,856                                  rate=1138886376340431074
b=20884781  bucket=1,159,934,269,234,000,000,000,000                rate=1138886379603861787   <- corrected
b=21000000  bucket=1,061,618,866,505,000,000,000,000                rate=1142510921367391706
```

**OBSERVED:** the exchange rate is **continuous at both boundaries** — `+944,876,477,122` wei across
20,884,394→395 (`0.000083 %`, the normal per-block accrual) and `+3,263,430,713` wei across
20,884,780→781 (`0.00000029 %`). No rebalance priced the mis-scaled bucket.
**INFERRED:** in this build the stored rate is the price carrier, and this counter is not a term of the
mint/redeem price; the anomaly was visible in a view only, for ~77 minutes, and no consumer could trade
against it. **Label:** observation, not a finding — recorded because it is exactly the shape a unit bug
would have, and the next reviewer should not have to rediscover it.

## 4. M-139 — OBSERVED (new capability limit): the pre-migration vault is unreadable from its own ABI

The old vaults are 680 B ERC-1967 proxies with a verified 11,442 B implementation
(Sourcify `runtimeMatch: match`): USDC `0x7aa7b0b7…f260` → impl `0xd9f0c6ff3f1fef05f483ee0255640c4f200d2a7b`,
USDT `0x8e679c1d…d6b5` → impl `0x6416e385f08421f524e2c7335444e56e897f7ddd`.
At the last pre-migration block (20,884,394) **every** economic view of the old vault returns an empty
revert, including `getBalance()`, `balanceOf(address)`, `maxWithdraw(address)`, `convertToAssets(uint256)`,
`totalAssets()`, `totalSupply()`, `decimals()`, `getConfiguration()`; only `asset()` answers (correct token).

**OBSERVED:** the old vaults hold nothing now — `asset.balanceOf(old) = 0` at block 20,884,394 **and** at
head, `aUSDC`/`aUSDT (Aave v3) balanceOf(old) = 0` at both pins. **INFERRED:** fully unwound at the
migration; no stranded position, no sweepable residue, so this cannot become a liveness finding either.

**Capability limit (binding for this engagement):** any claim pinned **before 20,884,395** about the
legacy pools' solvency must be built from token balances plus logs, never from the vault's views —
`eth_call` returning `0x` from the old vault means **the call reverted with no data** (a different fact
from M-134's "no code", decided here by `eth_getCode` = 680 B). This is a narrow, real limit on
historical reconstruction; it does not affect any pin since 2024-10-03.

## 5. Standing scoreboard re-read at 26,711,832 (OBSERVED, `upgrade-watch-pin.txt`)

| # | trigger | this tick |
|---|---|---|
| (i) | impl slot change | 8/8 SAME (router `0xcc735caf…61d6`, treasuries, storages, weETH storage) |
| (ii) | ipToken code change | 4/4 keccaks identical to S30 (4412/4412/5577/4027 B) |
| (iii) | writer loses `onlyRouter` | not re-run this tick (S38: `0x83849d95` + `IPOR_008`) |
| (iv) | `openSwap*` unpaused | not re-run (S38: 24/24 paused) |
| (v) | `maxWithdraw < convertToAssets` | stETH gap 0 (`31.392663139286039231` = same); weETH AM empty |
| (vi) | wiring re-point | `getConfiguration()` re-read indirectly via the migration probe: unchanged at head |
| (vii) | new routed frame choosing `from` | not re-run (S38: none) |

Four-pool pin: stETH `coverage 1.035318×`, rate `1.162708016858722495`; weETH `coverage 1.000000×`,
rate `1.108586957762390199` (== M-045/M-090); legacy surplus `708,639,482` / `898,585,891` wei;
stETH exit wall unchanged (end-to-end redeem `1.960227489471435546` ipstETH = **7.510 %** of LP).

## 6. Verdict and next

**No new surface reachable by a caller, no payable candidate. S28 stands.**
Queued next, in order:
1. `s13_surplus_provenance` 2/2 — value the old vault at 20,884,394 from logs (`Transfer` of the
   underlying into/out of `0x7aa7…f260` / `0x8e67…d6b5` in a ±10,000-block window around the
   migration, publicnode 10 k windows) → turns the §2 HYPOTHESIS into a measurement.
2. the five standing read-only probes at the next pin
   (`freeze-margin-mechanism-probe.py`, `upgrade-watch-pin.py`, `full-pause-census.py`,
   `wiring-watch-pin.py`, `stake-flow-privilege-probe.py`).
3. static review re-opens only on a scoreboard trigger; the **new** trigger (viii) from this tick:
   *any in-scope proxy whose implementation or wired target differs from the S30/S36 baselines **when
   re-read**, including historical migrations that the present-state watch cannot see.*

Renewal remains operator-held (`findings/RENEWAL-REQUEST.md`); executed work stays read-only.
