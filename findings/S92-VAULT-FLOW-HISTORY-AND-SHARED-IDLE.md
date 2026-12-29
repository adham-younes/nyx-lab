# S92 — the exit window is a SHARED, third-party-drained buffer, not a 24 h refill cycle (M-327..M-330)

Tick 2026-12-29T04:0xZ · stage `post_window_readonly` · **READ-ONLY**
(`eth_blockNumber` / `eth_getLogs` / `eth_getBlockByNumber` / `eth_getTransactionByHash` / `eth_call`
only — no transaction, no fork, no gate operation, no grant action)

- Head at the watch: **26,733,463** (`0x197eb97`); at the flow scan: 26,733,470–26,733,482.
- New harness: `findings/harness/vault-flow-history.py` (lookback-parameterised, 100-block `getLogs`
  chunks, with the S91/M-325 positive control built in).
- Raw: `findings/snapshots/vault-flow-history-s65/{smoke-6000,history-50000,wall-repin,
  ceiling-and-holders,gap-sources}.txt`.
- Standing watch (verbatim): `WATCH 0x197eb97 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0
  pause_disagree=0 emerg_not_owner=0` — 24 paused / 52 not-paused of 76, 0 DISAGREE, WIRING GREEN.

---

## M-327 (OBSERVED, CORRECTION) — 7 days of vault flow: 2.44 events / 24 h, but only **2** substantial
cycles, and net stETH is **negative**

Command: `python3 findings/harness/vault-flow-history.py 50000` (window `[26,683,472 … 26,733,472]`,
49,806 blocks = 167.21 h; 14,030 stETH `Transfer` logs scanned, **17** involve the vault; 0 chunk failures;
positive control — the known 26,729,954 / 26,730,004 pair — **FOUND**).

| # | block | dir | amount (stETH) | counterparty | note |
|---|---|---|---|---|---|
| 1 | 26,683,633 | in | 0.000000070344825961 | `0x5e365408…1bd1c4` | dust |
| 2 | 26,691,525 | in | 0.001684394687390490 | `0xc1032101…8f419ef2` | |
| 3 | 26,698,193 | in | 0.003082211070950113 | `0x67725119…dfd89c00` | |
| 4 | 26,698,616 | in | 0.004142160099626366 | `0x67725119…` | |
| 5 | 26,698,879 | out | 0.002528717624282991 | wstETH `0x7f39c581…5e2ca0` | wrap |
| 6 | 26,699,997 | in | 0.004000000000000000 | `0x67725119…` | |
| 7 | 26,700,222 | out | 0.004958565151837826 | wstETH | wrap |
| 8 | 26,705,737 | in | 0.002531494919948486 | `0x67725119…` | |
| 9 | 26,707,361 | out | 0.001994553075157282 | wstETH | wrap |
| 10 | 26,712,097 | in | **0.105071960702107184** | `0x399502b8…c063585` | **large** |
| 11 | 26,712,226 | in | 0.000000052947047810 | `0x5e365408…` | dust |
| 12 | 26,712,226 | out | **0.104224349011109441** | wstETH | **large wrap** |
| 13 | 26,714,560 | out | 0.000821082514533063 | wstETH | wrap |
| 14 | 26,720,706 | in | 0.000001610765552266 | `0xb66ccb1f…8ea2c7f` | dust |
| 15 | 26,729,954 | in | **1.005178214101420497** | `0xf9039d4f…13bbbe4` | **large** (S88) |
| 16 | 26,730,004 | out | **1.003678851179417242** | wstETH | **large wrap** (S88) |
| 17 | 26,733,439 | out | **0.015284522422841016** | `0xc1032101…8f419ef2` | **NEW — not wstETH, see M-328** |

Totals over the window: **in 1.125692169638869089** stETH / **out 1.133490640979178954** stETH →
**net −0.007798471340309688 stETH over 167.21 h**.

- **OBSERVED:** aggregate event rate = **2.44 vault-transfer events / 24 h** (S88/M-313 assumed 2.00;
  predicted 13.8 events for this span, observed 17 → +0.8σ, **not** a refutation of the rate).
- **OBSERVED:** but the *composition* kills the "one wrap/unwrap cycle per day" reading: **13 of 17
  events are < 0.005 stETH** (dust), the median inter-event gap is **2,334 blocks ≈ 7.78 h**, and only
  **2** substantial cycles exist in 7 days — 0.105 stETH (26,712,097/226) and 1.005 stETH
  (26,729,954/30,004), **~6.7 days apart**.
- **INFERRED (correction to M-313):** 24 h is the **event** cadence, not the **refill** cadence. On a
  7-day base the buffer is **recycled, not replenished** — the same ~1.13 stETH moves in and back out to
  wstETH, and the net is *slightly negative*. S26/M-086 ("idle is not systematically refilled") now has a
  167-hour base instead of a 120-block sample.
- **INFERRED (consequence for the S28 §4 griefing HYPOTHESIS):** the window, once consumed, stays
  consumed for **days** (not hours) — the measured timescale gets longer, payability does not change
  (third-party strategy is the only refiller; impact is liveness).

---

## M-328 (OBSERVED) — the buffer is SHARED: a third party's `redeem()` took 0.01528 stETH out of IPOR's
exit capacity, byte-exactly, in one transaction

Event 17 decoded (`eth_getTransactionByHash 0xdc0095f5…6faf`, block 26,733,439):

- `to` = **`0x5ff137d4b0fdcd49dca30c7cf57e578a026d2789`** (ERC-4337 EntryPoint v0.6), `from` = bundler
  `0x7b5cb95e…897b9a`, inner call `executeBatch` (`0x34fcd5be`) → **the vault**
  `0xb8a451107a9f87fde481d4d686247d6e43ed715e`, calldata selector **`0xba087652` = `redeem(uint256,address,address)`**,
  shares `1,399,710,098,572,849,779`, receiver = owner = **`0xc10321017d442a3e44daf833104e0aad8f419ef2`**.
- **OBSERVED:** vault stETH balance **2,252,404,742,230,677,845** (26,733,419) →
  **2,237,120,219,807,836,829** (26,733,459): Δ = `15,284,522,422,841,016` wei = **exactly** the redeemed
  0.015284522422841016 stETH (identity holds to the wei).
- **OBSERVED:** `0xc1032…` share balance after the call = **0** (position fully exited);
  vault `totalSupply` 178,978.865020208401656653 shares vs **treasury 2,844.611436591447877984 shares
  = 1.589 %** of the vault.
- **OBSERVED (non-pro-rata access):** at 26,733,479 the treasury holds **1.589 %** of shares but its
  `maxWithdraw` is `2,261,824,454,870,887,824` = **101.1 %** of the vault's *entire* idle stETH
  (`2,237,120,219,807,836,829`). The vault's withdraw bound is **account-agnostic and capped by total
  idle**, not by the caller's pro-rata claim on idle.
- **INFERRED:** the idle buffer is a **first-come-first-served shared resource** across all vault
  shareholders. Any shareholder's exit removes capacity from IPOR's LP exit 1:1, and IPOR's own exit
  headroom (7.5 % of LP) is *not* a property of IPOR's position — it is a fraction of a pool 98.4 %
  owned by others.
- **INFERRED (griefing shape, still NOT PAYABLE):** a holder of ~205 vault shares (≈2.26 stETH of NAV)
  could redeem and take essentially the whole window at a cost of gas (+ any vault fee), since redeeming
  returns their own fair value. Root cause and actor are the third-party Fusion vault; impact is
  liveness on IPOR LPs. S28's NOT PAYABLE verdict is unchanged — what is new is that the mechanism is
  **third-party-triggerable at gas cost**, measured rather than hypothesised.

---

## M-329 (OBSERVED) — wall re-pinned with the converged bracket at the post-redeem idle

`python3 findings/harness/vault-exit-wall-probe.py` @ 26,733,479 (`steps=80`, S91/M-323 fix in force):

| quantity | value |
|---|---|
| vault idle stETH | `2,237,120,219,807,836,829` |
| largest OK `withdraw` from treasury | `2,261,824,454,870,887,824` (first reverting `…825` → width 1 wei, converged) |
| `bound − idle` | `24,704,235,063,050,995` |
| ipstETH supply / rate | `26,099,860,015,917,816,652` / `1,163,201,711,034,878,`… (treasury LP 30.3594018282864) |
| **max single redeem** | **`1,944,481,712,340,834,284` ipstETH** |
| **% of supply** | **7.4502 %** (s64: 7.5011 %) |

- **OBSERVED:** the ceiling fell **−0.0509 percentage points** (7.5011 % → 7.4502 %) between s64 and this
  pin, and the entire move is attributable to the third-party redeem of 0.01528 stETH (M-328), not to any
  IPOR-side action. **INFERRED:** IPOR's max single LP exit is a linear function of a buffer that third
  parties drain; it is not a stable protocol parameter.
- weETH leg unchanged: `totalAssets 0`, `totalSupply 0`, treasury shares 0, `withdraw(1)` → `0x24a01144`.
  No weETH wall. Async exit still absent (`requestRedeem` / `redeemFromRequest` → empty revert;
  `*AssetManagementInternal` → `IPOR_008`).

### M-329b (OBSERVED, NEW CONSTRAINT on the M-319 gap) — the bound now EXCEEDS the vault's own stETH balance

- **OBSERVED:** `withdraw(2,261,824,454,870,887,824)` **succeeds** in `eth_call`, yet
  `stETH.balanceOf(vault)` = `2,237,120,219,807,836,829` (exact, from the byte-exact transfer identity of
  M-328; the `2.237120219807836818` printed by the balance scan is a float display artefact) — the
  accepted bound is **0.0247 stETH larger than the tokens the vault holds**. A path that pays more stETH
  than it holds must obtain the difference somewhere, so the gap is **not** a bookkeeping artefact.
- **OBSERVED (candidates excluded, same block):** gap `24,704,235,063,050,995` ≠ stETH balance of
  `authority()` `0xa3281cd6…fa7238` (**0**), ≠ treasury (0.025628…), ≠ wstETH held by the vault
  (0.0000605), ≠ `getUnrealizedManagementFee()` (`90,227,935,757,229`, factor **274**).
- **HYPOTHESIS:** the shortfall is fronted by a vault-internal buffer/fee contract (the recurring
  counterparties `0x67725119…`, `0x399502b8…`, `0xf9039d4f…` are the shape of one). **M-319 identity
  stays UNKNOWN**; it is now constrained to "a real liquid stETH source, ≥ 0.0247 stETH, held outside the
  vault address", which is not decidable without the verified Fusion source. Non-payable either way.

---

## M-330 (OBSERVED) — M-317's timing prediction is the wrong model, not merely un-decided

- M-317 predicted the next wrap/unwrap **pair** at `26,737,154 / 26,737,204` on a 7,200-block cadence.
  Head at this pin is 26,733,482 → the prediction is **3,672 blocks (12.2 h) away** and cannot yet be
  tested by waiting.
- **OBSERVED:** the history says "pair" is the wrong unit: 9 in / 8 out over 7 days, of which **13 are
  dust** and only 2 are cycles; the median gap is 2,334 blocks. **INFERRED:** the next vault transfer is
  more likely by ≈26,735,800 (±1 gap) than at 26,737,154, and it is more likely to be a sub-0.005 stETH
  wrap than a 1 stETH cycle. M-317 stays OPEN with a corrected prediction; it is not a decision the
  engagement needs (the refill question is already answered by M-327).

---

## Verdict

**No payable candidate. S28 verdict unchanged.** What this tick changed: the exit wall is now
characterised as a **shared, non-pro-rata, third-party-drained buffer** (M-328/M-330) whose capacity moves
with events outside IPOR (7.5011 % → 7.4502 % in one third-party redeem), rather than as a "7.5 % protocol
parameter refilled daily" (M-313, corrected by M-327). Every measured number is from a converged bracket
and a controlled event window; nothing is claimed beyond OBSERVED/INFERRED.
