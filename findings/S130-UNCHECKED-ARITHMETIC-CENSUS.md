# S130 — C-103 UNCHECKED-ARITHMETIC: no value subtraction anywhere in the in-scope code escapes Solidity's checked arithmetic (M-461..M-463)

tick s103 · 2026-12-31T04:4xZ (sandbox clock) · post-window **READ-ONLY** · head 26,747,956 ·
no transaction, no fork, no gate call · local sources + eth_call only

raw
- `findings/snapshots/s103-20261231T0441Z/unchecked-census.txt` — the whole census (per-file
  headers, every block, every value-touching body)
- `findings/snapshots/s103-20261231T0441Z/src/` — Sourcify v2 sources fetched this tick
  (`router_impl` 43 files, `ipUSDC`, `ipUSDT`, `ipstETH`, `ipweETH`), `match` on all five
- `findings/snapshots/s103-20261231T0441Z/{prereg-check,freeze-check,param-watch,fee-update-watch,fee-edge-threshold,fee-edge-four-pool}.txt`
- `findings/snapshots/watch-s103-20261231T0441Z/watch.txt`

harness new: `findings/harness/unchecked-arithmetic-census.py`

## 0. Why this measurement existed

S127 closed the *mention* surface (0 never-named state-changing functions) and S128/S129 closed
the swap-ledger structure, so a new class can no longer come from an unexamined function — it has
to be a **property that spans functions**. The corpus has reviewed guards (S12/M-021 write-surface
census), rounding (S96/M-392), decimals (M-063) and bounds (S94/S108/S110), but never the one
mechanism that lets a balance subtraction underflow on Solidity ≥ 0.8: an explicit
`unchecked { }` block, or raw assembly arithmetic.

Class named here: **C-103 (unchecked arithmetic on a value quantity)** — the claim is falsifiable
in one direction only, and that is the point: *if any in-scope value path performs subtraction
outside checked arithmetic, its guard must be named; if none does, the class is closed and can
only be re-opened by a new implementation.*

## 1. OBSERVED (M-461) — 57 unchecked blocks in 52 unique source files, 11 value-touching, all 11 are OpenZeppelin ERC20 with the canonical preceding `require`

```bash
python3 findings/harness/unchecked-arithmetic-census.py \
  findings/snapshots/20261225T0021Z/src/0x91c35e8e/lib/ipor-protocol/contracts/amm/AmmStorage.sol \
  findings/snapshots/20261225T0021Z/src/0x866d6c95/lib/ipor-protocol/contracts/amm/AmmTreasury.sol \
  findings/snapshots/20261225T0021Z/src/0x4f4f1613/AmmStorageBaseV1.sol \
  findings/snapshots/s71-20261230T0002Z/src/AmmTreasuryBaseV2.sol \
  findings/snapshots/20261225T0350Z/src/AmmPoolsService.sol \
  findings/snapshots/20261225T0505Z/src/AmmPoolsServiceStEth.sol \
  $(find findings/snapshots/s103-20261231T0441Z/src -name '*.sol')
```

Method: brace-matched `unchecked {` extraction with comments and string literals blanked
(offset-preserving), enclosing function resolved by the nearest preceding `function|modifier|
constructor`, value-touching = a value identifier (`balance|share|amount|liquidity|fee|notional|
collateral|supply|asset|wad…`) **and** an arithmetic operator in the same block. Files are deduped
by SHA-256 of content, so the USDC/USDT `AmmStorage` pair (sha `49d64274b119`), the USDC/USDT
`AmmTreasury` pair (sha `210b60212ea0`) and the ipUSDC/ipUSDT pair (sha `08080be9348f`) are each
counted once.

```
# SUMMARY unchecked_blocks=57 value_touching=11 files=52
```

In-scope deployed code, per contract:

| source (sha256[:12]) | unchecked | assembly |
|---|---|---|
| AmmStorage `49d64274b119` (USDC = USDT) | 2 | 0 |
| AmmTreasury `210b60212ea0` (USDC = USDT) | **0** | 0 |
| AmmStorageBaseV1 `0549b825690c` (stETH/weETH family) | 33 | 10 |
| AmmTreasuryBaseV2 `8ad57745e319` | **0** | 0 |
| AmmPoolsService `adfa31c6eb2c` | **0** | 0 |
| AmmPoolsServiceStEth `a32d2b93d48d` | **0** | 0 |
| router impl `0xcc735caf…` (43 files) | 5 | 15 |
| ipUSDC = ipUSDT `08080be9348f` | 5 | 1 |
| ipstETH `031ab058fa3c` | 6 | 1 |
| ipweETH `532c83e4ca60` | 6 | 1 |

The 11 value-touching blocks — every one is OpenZeppelin `ERC20Upgradeable`, and every one is
preceded by the `require` that makes the subtraction safe (line numbers are the file's own):

| file | line | function | body | guard immediately above |
|---|---|---|---|---|
| IpToken.sol (ipstETH) | 1086 | `_transfer` | `_balances[from] = fromBalance - amount; _balances[to] += amount;` | 1100 `require(fromBalance >= amount, …)` |
| IpToken.sol | 1113 | `_mint` | `_balances[account] += amount;` | 1127 `_totalSupply += amount;` (checked) |
| IpToken.sol | 1140 | `_burn` | `_balances[account] = accountBalance - amount; _totalSupply -= amount;` | 1154 `require(accountBalance >= amount, …)` |
| IpToken.sol | 1184 | `_spendAllowance` | `_approve(owner, spender, currentAllowance - amount)` | 1198 `require(currentAllowance >= amount, …)` |
| IpToken.sol (ipweETH) | 1101/1128/1155/1199 | same four | same | same |
| IpTokenUsdt.sol (ipUSDC = ipUSDT) | 1007 | `_transfer` | `fromBalance - amount` | 1006 `require(fromBalance >= amount, …)` |
| IpTokenUsdt.sol | 1056 | `_burn` | `accountBalance - amount` | 1055 `require(accountBalance >= amount, …)` |
| IpTokenUsdt.sol | 1107 | `_spendAllowance` | `currentAllowance - amount` | 1106 `require(currentAllowance >= amount, …)` |

`_mint` is the one block without a `>=` require in front of it, and it does not need one: it only
**adds** to `_balances[account]`, and the only overflow-relevant add (`_totalSupply += amount`) is
outside the block and therefore checked (comment in the source says exactly this).

## 2. OBSERVED (M-462) — the protocol-authored blocks are loop counters and a float library; no assembly arithmetic touches a balance

- **AmmStorage (2)**: `getSwapIds` line 236 `++i`, `_getPositions` line 477 `++i` — array indices.
- **AmmStorageBaseV1 (33)**: 31 are `ABDKMathQuad` internals (`add`, `sub`, `mul`, `div`, `sqrt`,
  `log_2`, `pow_2`, `fromInt/toInt/fromUInt/toUInt/…`, `mostSignificantBit`), which are quad-float
  bit manipulations with their own `require`s, plus the same two loop counters (lines 5329, 5484).
  The BaseV1 storage keeps **no** liquidity bucket at all (S12/M-021: no
  `addLiquidity`/`subtractLiquidity`), so the stored-bucket underflow class has no object here.
- **Router (5)**: `PauseManager` 36/56 `i++`, `AccessControl` 85/97 `++i`,
  `IporProtocolRouterAbstract` 46 `++i` in the batch loop (`for (i; i != length; )` — terminates
  exactly because `i` starts at 0 and steps by 1).
- **Assembly census** (the other way to escape checked arithmetic): `StorageLibBaseV1` 12 blocks
  (all `r.slot := slot` accessors), `AmmStorageBaseV1` 10 (ABDK `switch`, revert bubbling,
  StorageSlot accessors), `IporProtocolRouterEthereum` 1, `Address`/`AddressUpgradeable` 1 each,
  ipTokens 1 each. **No assembly block performs `add`/`sub` on a balance, share, amount or
  bucket.**

## 3. INFERRED / HYPOTHESIS

- INFERRED: the LP claim (`AmmStorage._balances.liquidityPool`) and every treasury-side bucket are
  written only under checked arithmetic, and (S12/M-021, M-107) only through `onlyRouter` writers,
  so the two ways to move a bucket below zero — an unchecked subtraction and an unguarded writer —
  are both absent.
- INFERRED (scope caveat, stated so the claim is not over-read): this census covers the **code of
  the 12 in-scope contracts** (8 proxies resolved to their implementations + 4 ipTokens). The
  service contracts (`AmmPoolsService`, `AmmPoolsServiceStEth` here; the swap/close-swap services
  are not among the 12) were already covered by S12/S23/S106 and are included where cached.
- HYPOTHESIS (falsifier for a future tick): if an in-scope implementation slot changes, re-running
  `unchecked-arithmetic-census.py` on the new Sourcify sources either still reports
  `value_touching = 11` with the same eleven OZ rows, or it names a protocol-authored unchecked
  value block — the latter is a finding, not a watch item.

**VERDICT: `NO_UNCHECKED_VALUE_ARITHMETIC` — 0 protocol-authored unchecked value blocks across the
in-scope code; class C-103 CLOSED. NOT PAYABLE; S28 stands.**

## 4. Alarm set + armed falsifiers (executed, rule 102 satisfied on every sub-script)

- `WATCH 0x198242e | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0
  emerg_not_owner=0`, `WIRING GREEN`, six sub-scripts `rc=0`, pause `rc=0` on the **first** try
  (76 rows / 76 AGREE / 24 paused / 52 not-paused). Coverage stETH 1.035286x, weETH 1.000000x,
  USDC 1.007650x, USDT 1.052683x; surplus 708.639481 USDC / 898.585890 USDT — byte-identical to
  s99..s102.
- `PARAM 0x1982434 | keys=75 drift=0 new=0`.
- fee `11,011,733,042,269,290` (**15th** identical read); `idle` bit-identical
  `2,225,970,955,420,390,693`.
- `f* = 929,154,957,393,769,922` wad (**92.915496 %**) vs live **1.101173 %** = **91.814322 pp**
  below — the move vs s102 (…965,481,135,081) is entirely the `mw` term
  `31,420,278,307,866,242,852`, not the fee or `idle`.
- per-lane at pin 26,747,955 (per-lane lines, not the `# TABLE` row — rule 86): stETH
  liquidity-bound `X_obs` 2,250,755,676,068,630,790 **residual 0**, next fails
  `BALANCE_EXCEEDED`, implied fee = global+1 wei; USDC **mw-payable** `X_obs = mw =
  90,586,457,302` (idle 11,268,535,883); USDT **mw-payable** 17,203,981,154 (idle 11,111,648,450);
  weETH 0/0/0 (`mw=0`). Failure **modes** identical to s99..s102 ⇒ no alarm (rule 94).
- `steth-rebase-prereg.py check` → **FLAT_CONSISTENT** (16th flat read): shares
  `1,775,983,051,750,197,739`, `idle`, rate `1.253373985312944416`, fee all bit-identical to the
  frozen `pre_pin` 26,746,657, identity residual **0**, **0 `TokenRebased`** in
  (26,746,657, 26,747,955]; prereg **not** re-recorded (rule 98); due block 26,750,233 is
  2,278 blocks away.
- `freeze-margin-rebase-step.py check` → **FLAT_CONSISTENT**: buckets bit-identical
  (buckets `1,071,770,259,375,914,196`), `identity_resid 0`.
- Wall clock at this tick ≈ **04:55Z**; the rebase event is due **12:21:47Z..12:23:11Z** — the flat
  reads are the tripwire working, not news (rule 108).
- **Second clock MEASURED (rc=0 on completion, `second-clock.txt`)**: 30 `TokenRebased` events,
  `d_report_ts` set `[86400]`, `report_ts` time-of-day `12:00:11Z` on 30/30, latency band
  `[1296, 1380]` s, next oracle block window `[26,750,253, 26,750,261]` — **inside** the frozen
  DUE_WINDOW `[26,750,228, 26,750,277]` (overlap YES), 2,271..2,320 blocks from head 26,747,957.
  Identical to s101/s102; no alarm (rule 102: it was bounded with `timeout 420` and it finished).
- Authority probe **not due** (s104).
