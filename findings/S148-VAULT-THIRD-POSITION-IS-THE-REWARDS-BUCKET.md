# S148 — the vault's "third position" is the RewardsClaimManager balance, and the identity closes to 0 wei

Tick s121, 2027-01-01T04:21Z start (sandbox clock), head at start **26,755,123** (`0x1983fb3`).
Read-only (`eth_call`, `eth_getLogs`, `eth_getCode`, `eth_getStorageAt`, `eth_blockNumber`) plus Sourcify v2
sources. **No transaction was sent.** Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired
2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md`).

Labels: **OBSERVED** = raw output reproduced by the printed command; **INFERRED** = derived from observed
numbers with the derivation shown; **HYPOTHESIS** = not established; **UNKNOWN** = not measured.

**Result in one line.** The residual S146 §4 recorded and S147 §4 hypothesised as "a Morpho position the
vault's own `totalAssetsInMarket` bookkeeping does not cover" is **not a position at all**: it is
`IRewardsClaimManager.balanceOf()` **minus the unrealized management fee**. S147's HYPOTHESIS is
**FALSIFIED**, and the vault's asset identity now closes with **residual 0 wei at two independent pins**.

---

## 0. Alarm set (run first) — green

`bash findings/harness/standing-watch.sh s121` → `findings/snapshots/watch-s121-20270101T0421Z/`

```
WATCH 0x1983fb6 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422545081293685921 LP=30.376408247833488462 coverage=1.035283x
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x
USDC  supply=70196.480104 float=2750.208094 AM=90596.211715 LP=92637.780328 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.625245 LP=17057.262305 surplus=898.585890 coverage=1.052681x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

- **OBSERVED** — all five sub-probes `rc=0`; printed pin `0x1983fb6` = **26,755,126**; six SOAP terms `0`,
  `impl_drift=0`, `wiring_drift=0`, pause **24/52 of 76** with **0 DISAGREE**, `emerg_not_owner=0`; both legacy
  `surplus` invariants byte-identical to s65..s120 (`708.639481` / `898.585890`); `float` bit-identical
  (`0.025633425915716737`, no stETH rebase since 26,750,230); `WIRING GREEN`.
- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` →
  `PARAM 0x1983fb6 | keys=75 drift=0 new=0`; `withdrawManager.getWithdrawFee` = `9271774321361920`
  (**12th** identical read).
- **OBSERVED** — `python3 findings/harness/fee-event-series.py` →
  `FEE-SERIES 26754998 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=NONE | window=[26754934, 26754998] | events=0`.
  **0** fee-update events over **65** blocks ⇒ the withdraw fee has held **≥ 2,183 blocks** since 26,752,987
  (a COUNT, rule 146).
- **OBSERVED** — `pycryptodome` **and** `requests` were **both absent again** at container start (**5th**
  consecutive tick, s117..s121) and were installed before the alarm set (`Crypto` 4.8.1).

---

## 1. The static fact that made this measurable — the identity in the deployed source

S146 §4 decomposed as `totalAssets − idle − totalAssetsInMarket(14)`. The verified `PlasmaVault.sol`
(Sourcify v2) implements a **four-term** identity, so that decomposition has a missing term and a sign error.

- **OBSERVED** — `PlasmaVault.sol:366` `totalAssets()`:

  ```solidity
  function totalAssets() public view virtual override returns (uint256) {
      uint256 grossTotalAssets = _getGrossTotalAssets();
      uint256 unrealizedManagementFee = _getUnrealizedManagementFee(grossTotalAssets);
      if (unrealizedManagementFee >= grossTotalAssets) { return 0; }
      else { return grossTotalAssets - unrealizedManagementFee; }
  }
  ```

  ⇒ `totalAssets` is **NET of the unrealized management fee**.

- **OBSERVED** — `PlasmaVault.sol:704` `_getGrossTotalAssets()`:

  ```solidity
  if (rewardsClaimManagerAddress != address(0)) {
      return IERC20(asset()).balanceOf(address(this))
           + PlasmaVaultLib.getTotalAssetsInAllMarkets()
           + IRewardsClaimManager(rewardsClaimManagerAddress).balanceOf();
  }
  return IERC20(asset()).balanceOf(address(this)) + PlasmaVaultLib.getTotalAssetsInAllMarkets();
  ```

  ⇒ there is a **third gross term the three-term decomposition never included**.

- **OBSERVED** — `PlasmaVaultLib.sol:45` `getTotalAssetsInAllMarkets()` returns
  `PlasmaVaultStorageLib.getTotalAssets().value` — **one storage word**, and `addToTotalAssetsInAllMarkets`
  (`PlasmaVaultLib.sol:75`) adds the **sum** of the per-market deltas once per `updateMarketsBalances`. It is
  therefore a **running accumulator**, *not* a sum over whatever ids a reader chooses to sample. Storage
  slots, verbatim from `PlasmaVaultStorageLib.sol`:
  `PLASMA_VAULT_TOTAL_ASSETS_IN_ALL_MARKETS = 0x24e02552e88772b8e8fd15f3e6699ba530635ffc6b52322da922b0b497a77300`,
  `PLASMA_VAULT_TOTAL_ASSETS_IN_MARKET = 0x656f5ca8c676f20b936e991a840e1130bdd664385322f33b6642ec86729ee600`,
  `REWARDS_CLAIM_MANAGER_ADDRESS = 0x08c469289c3f85d9b575f3ae9be6831541ff770a06ea135aa343a4de7c962d00`.

- **INFERRED** — the S146 residual must equal `(accumulator − taim(14)) + rcm.balanceOf() − fee`, and every
  one of those terms is readable. This is the falsifiable prediction §2 tests.

---

## 2. The measurement — new instrument, two pins, residual 0

New committed instrument `findings/harness/vault-third-position.py` (read-only; sections A–E: the five terms
and the gross identity → market ids from `MarketBalancesUpdated` history → `totalAssetsInMarket(id)` for every
enumerated id vs the accumulator → raw storage `value[m]` independent of the ABI → verdict).

```
SNAP=findings/snapshots/s121-20270101T0422Z
RPC=https://eth.drpc.org SCAN_FROM=26740000 NYX_OUT=$SNAP/third-position-at-s146-pin.txt \
  python3 findings/harness/vault-third-position.py 26754840
RPC=https://eth.drpc.org SCAN_FROM=26400000 NYX_OUT=$SNAP/third-position-at-head.txt \
  python3 findings/harness/vault-third-position.py
```

### 2.1 At S146's own pin (26,754,840) — reproduces S146's number, then explains it

- **OBSERVED** —

  ```
  asset()                            0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48
  totalAssets()                      167,631,624,320
  getUnrealizedManagementFee()       931,929
  asset.balanceOf(vault)   [idle]    11,269,791,595
  SLOT allMarkets          [acc]     153,979,844,268
  SLOT rewardsClaimManager           0x7a79b55893a8799ee0184ca18fffc84699749aea
  rewardsClaimManager.balanceOf()    2,382,920,386
  GROSS derived  (totalAssets+fee)   167,632,556,249
  GROSS terms    (idle+acc+rcmBal)   167,632,556,249
  GROSS residual                     +0   IDENTITY HOLDS
  totalAssetsInMarket(14)            153,979,844,268
  S146 residual (TA-idle-taim14)     2,381,988,457  (S146 quoted 2,381,988,457 at 26,754,840)
  ... = (acc-taim14) + rcmBal - fee  2,381,988,457   -> SAME
  ```

- **INFERRED** — S146's `2,381,988,457` is reproduced **exactly**, and it decomposes with **no residual** as
  `2,382,920,386 (rcm.balanceOf) − 931,929 (unrealized fee) + 0 (accumulator − taim(14))`. There is **no
  unnamed position and no uncovered market** at this pin.

### 2.2 At fresh head (26,755,027) — the same identity, and the residual moves by exactly −Δfee

- **OBSERVED** —

  ```
  totalAssets()                      167,631,921,280
  getUnrealizedManagementFee()       1,053,128
  asset.balanceOf(vault)   [idle]    11,269,791,595
  SLOT allMarkets          [acc]     153,980,262,427
  rewardsClaimManager.balanceOf()    2,382,920,386
  GROSS derived  (totalAssets+fee)   167,632,974,408
  GROSS terms    (idle+acc+rcmBal)   167,632,974,408
  GROSS residual                     +0   IDENTITY HOLDS
  S146 residual (TA-idle-taim14)     2,381,867,258
  ... = (acc-taim14) + rcmBal - fee  2,381,867,258   -> SAME
  ```

- **INFERRED** — `2,381,988,457 − 2,381,867,258 = 121,199`, and `1,053,128 − 931,929 = 121,199`. The residual
  moved **by exactly the change in the unrealized management fee** across 187 blocks, with `rcm.balanceOf()`
  and `idle` **bit-identical** between the two pins. That is a second, independent confirmation that the
  residual is the fee-netted rewards bucket and not a market position (a market position would not track the
  fee to the wei).

### 2.3 The market-id enumeration (from history, not from probing 0..20)

- **OBSERVED** — deploy block by **code-presence bisect** (never a guess): `20,855,940`.
  `MarketBalancesUpdated(uint256[],int256)` topic0 = `0xf1adf92ee604e0c353dfd4481bacd575b0419a97b473374d7822e0c3cdfb2954`.
- **OBSERVED** — era scan `[26,400,000, 26,755,027]`, 190 events, **3 distinct market ids ever used**:

  ```
  id=1      events=82     sum_delta=-12,492,484,397  first=26400321 last=26733846  taim@head=0
  id=11     events=60     sum_delta=-90,004,034,727  first=26400321 last=26551569  taim@head=0
  id=14     events=185    sum_delta=-78,467,272,124  first=26400321 last=26754990  taim@head=153,980,262,427
  ```

  `SUM over enumerated ids 153,980,262,427` vs `SLOT allMarkets 153,980,262,427` ⇒ `accumulator − sum = +0`,
  **`ACC == SUM`**, with **1 nonzero id of 3**. Raw storage `value[m]` (independent of any getter) **MATCHes**
  `totalAssetsInMarket(m)` on 3/3 ids (`id=1` `0x8b5ff61022fa2dec..`=0, `id=11` `0x56a498273f2c6a0e..`=0,
  `id=14` `0xa6ea597336f49a07..`=153,980,262,427).
- **INFERRED** — in the era measured, the accumulator is **exactly** the sum over `{1, 11, 14}`, and only
  market 14 still carries value; ids 1 and 11 were fully drained (`sum_delta` negative, `taim` 0). So the
  accumulator contains **no term from any id outside the enumerated set**.
- **NOT MEASURED (recorded, never flat)** — the span `[20,855,940, 26,400,000)` was **not** scanned this tick
  (a ~1,110-chunk scan, over budget). It cannot hide a *live* position at head, because §2.3's
  `ACC == SUM` equality holds at head over the enumerated set; it could only hide an id that was touched
  **and fully drained before 26,400,000**, which is inert at head. Recorded as UNMEASURED.

---

## 3. Verdict

- **OBSERVED** — `THIRD-POSITION GROSS_IDENTITY_HOLDS | ACC_MINUS_PER_MARKET=0` at **both** pins, with
  `S146_RESIDUAL` reproduced exactly at both.
- **INFERRED** — the vault's third position is `IRewardsClaimManager(0x7a79b55893a8799ee0184ca18fffc84699749aea).balanceOf()`
  = **2,382,920,386 wei USDC (2,382.920386 USDC)**, a **rewards bucket the vault already counts as its own
  assets**. It is **not** a Morpho position, **not** an uncovered market, and **not** an unbooked asset.
- **S147 §4 HYPOTHESIS: FALSIFIED.** The Morpho candidate was plausible and wrong; the residual was fully
  explained by two terms the three-term decomposition omitted.
- **OBSERVED** — the only vault entry point that can move that balance is
  `claimRewards(FuseAction[])` at `PlasmaVault.sol:356`, declared **`external override nonReentrant
  restricted`** ⇒ `CLAIM_REWARDS_ROLE = 600` (`Roles.sol:45`), and `IRewardsClaimManager.transfer` is on the
  manager, not the vault.
- **NOT PAYABLE; S28 stands.** `0x43Ee…7cA2` (PlasmaVault) and `0x7a79…9aea` (RewardsClaimManager) are both
  **not** among the 12 in-scope addresses (`state/engage/S1-SCOPE-MAP.md`), and the path that could touch the
  bucket is role-gated to the protocol. No in-scope contract's behaviour changes as a result of this finding.

---

## 4. Method rules added (extends the set to 167)

- **(166) A residual is a claim about the identity you chose, not about the contract — write the identity
  from the deployed source before decomposing.** S146 subtracted three terms from a four-term identity whose
  first term was already net of a fourth; the leftover was then narrated as "a position the ABI does not
  name". Reading the two functions that define `totalAssets` (`PlasmaVault.sol:366` and `:704`) cost two
  greps and would have closed the question two ticks earlier. Corollary: when a residual resists naming,
  the cheapest next step is the **definition of the quantity you subtracted from**, not more probes.
- **(167) An accumulator is not a sum of what you sampled.** `getTotalAssetsInAllMarkets()` is one storage
  word maintained by deltas; comparing it to `Σ taim(ids)` tests *your enumeration*, not the contract, and a
  mismatch indicts the enumeration first. Print the equality as a verdict (`ACC == SUM`) and, when it holds,
  say explicitly that it bounds ids outside the set to those already drained.

---

## 5. Next tick (s122) — in order

(a) per-tick alarm set (`bash findings/harness/standing-watch.sh s122`; `RPC=https://eth.drpc.org python3
findings/harness/param-watch.py`; `python3 findings/harness/fee-event-series.py`, quote the **count**);
`import Crypto, requests` first (both absent at s117..s121 start).
(b) **THE VAULT SURFACE IS NOW CLOSED**: `totalAssets`, `totalAssetsInMarket`, the accumulator and the
rewards bucket all reconcile to 0 wei at two pins; the only value-moving entry point is `execute` /
`claimRewards`, both `restricted` (roles 600 / authority-gated). Do **not** re-open S148/M-533..M-536.
(c) fee history below 26,400,000 remains the only UNMEASURED fee window; de-duplicate
`[26,600,000,26,701,765]` against `[26,700,000,26,754,323]` before quoting a total (rule 146).
(d) stETH drift on measured wall clock (`steth-mw-drift-slots.py <pin> <head-1>`, quote every `GAPS` line;
`+11.2 wei × elapsed slots` is the calibration, a step is a residual that does not scale that way).
(e) per-lane row at `blockNumber-1` (per-lane lines only, the `# TABLE` row mis-renders); USDC mode via
`usdc-instant-liquidity-mode.py`, bisect only on a **new** edge (rule 147).
(f) authority probe next due **s123** (3-tick cadence from s120); crawler ONLY on a membership change (rule 84).
(g) second clock not re-run at s115..s121 — recorded as **not re-measured, never flat**.
(h) **NO OPEN HYPOTHESIS, NO OPEN UNKNOWN AND NO OPEN STRUCTURAL CLASS remain.** A new class must be **NAMED**
first, must **SPAN** functions, and must enumerate every route out of the property (rule 126).
