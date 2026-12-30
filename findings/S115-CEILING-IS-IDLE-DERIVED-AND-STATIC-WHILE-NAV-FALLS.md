# S115 — the instant-withdraw ceiling is IDLE-DERIVED and BIT-STATIC while NAV falls (three pins)

tick s88 · 2026-12-30T06:0xZ (sandbox clock) · read-only chain access (eth_call / eth_getStorageAt only)
RPC: `https://eth.drpc.org` · pins **26,740,100 / 26,741,102 / 26,741,204** · fee(global) identical at all
three pins: `10,831,954,427,582,520` (1.083195 %)

## 0. Green alarm set at this tick (OBSERVED)

```
WATCH 0x19809d1 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 float=0.025630026264454309 AM=31.413643762631615821 LP=30.367503529520155941 coverage=1.035293x rate=1.163512122708688219
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90581.984716 LP=92623.553329 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17203.290995 LP=17055.928055 surplus=898.585890 coverage=1.052685x
PARAM 0x19809d1 | keys=75 drift=0 new=0
fee at 26,741,200 = 10,831,954,427,582,520  (SIXTH identical read; plateau since the s76 step at 26,739,885)
fee-edge  f* = 928,329,124,503,723,864 wad (92.832912 %); live fee 1.083195 % => 91.749717 pp below (no alarm)
```
Coverage byte-identical to s65..s87 (stETH 1.035293x, weETH 1.000000x, USDC surplus 708.639481 / USDT
898.585890). Raw: `findings/snapshots/watch-s88-20261230T0602Z/`.

## 1. M-410 (OBSERVED, wei-exact) — the ceiling tracks `idle`, not NAV; NAV falls monotonically

Command (three runs, same harness, one explicit pin each):
```
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26740100
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26741102
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26741204
```
`X_obs` = largest non-reverting `eth_call from=<treasury> to=<AM vault> withdraw(X, treasury, treasury)`;
`mw` = `maxWithdraw(treasury)`; `idle` = the vault's idle asset balance. All values raw wei.

| lane | pin | idle | mw (NAV) | X_obs | residual vs `ceil(idle/(1-fee))` |
|---|---|---|---|---|---|
| stETH | 26,740,100 | 2,251,443,348,425,784,830 | 31,413,683,496,122,901,371 | 2,276,097,937,558,129,049 | **0** |
| stETH | 26,741,102 | 2,251,443,348,425,784,830 | 31,413,647,348,686,785,997 | 2,276,097,937,558,129,049 | **0** |
| stETH | 26,741,204 | 2,251,443,348,425,784,830 | 31,413,643,547,468,305,611 | 2,276,097,937,558,129,049 | **0** |
| USDC | 26,740,100 | 11,267,987,135 | 90,582,366,754 | 11,267,988,620 | −123,389,403 |
| USDC | 26,741,102 | 11,267,987,135 | 90,582,019,196 | 11,267,988,620 | −123,389,403 |
| USDC | 26,741,204 | 11,267,987,135 | 90,581,982,648 | 11,267,988,620 | −123,389,403 |
| USDT | 26,740,100 | 11,111,648,450 | 17,203,363,536 | 17,203,363,536 (= mw) | +5,969,970,362 |
| USDT | 26,741,102 | 11,111,648,450 | 17,203,297,542 | 17,203,297,542 (= mw) | +5,969,970,202 |
| USDT | 26,741,204 | 11,111,648,450 | 17,203,290,602 | 17,203,290,602 (= mw) | +5,969,963,262 |
| weETH | all three | 0 | 0 | 0 | 0 (no shares / no idle) |

Exact integer relations (OBSERVED, computed with `fractions`, no float — rule 86/87):

- stETH `X_obs` == `ceil(idle·1e18/(1e18−fee))` == `2,276,097,937,558,129,049` at **all three pins**
  (pins 3, 4 and 5 of the S94/M-339 identity; `X_obs − idle = 24,654,589,132,344,219`).
- USDC `X_obs − idle` == **1,485 raw units** at all three pins (0.001485 USDC sourced synchronously from
  markets; `mw − X_obs = 79,314.378 / 79,314.030 / 79,313.994 USDC`).
- USDT `X_obs == mw` at all three pins (`X_obs − idle` = 6,091,715,086 → 6,091,649,092 → 6,091,642,152).
- `idle` is **bit-identical** on all four lanes across the 1,104-block window (no vault inflow/outflow).
- `mw` **falls** monotonically: stETH −39,948,654,595,760 wei (−0.00003995 stETH), USDC −384,106 wei
  (0.384106 USDC), USDT −72,934 wei (0.072934 USDT) over the same window.

**INFERRED.** (a) The NAV decline is continuous fee accrual inside the AM vault (monotone, sub-linear per
block: 36,147,436,115,374 then 3,801,218,480,386 wei per segment — the segment lengths differ, so this is
not evidence of a step). (b) The stETH/USDC ceilings are **functions of `idle` alone**, so they are
invariant to NAV: a depositor cannot raise the instant ceiling by waiting for NAV to grow, and an attacker
cannot lower it by waiting either — the ceiling moves only when `idle` moves or the fee changes (M-376).
(c) USDT is the exception: its ceiling *is* NAV (the vault pays the whole share value by sourcing from
markets synchronously), which is why the fee model understates it (M-405, rule 88).

**Payability: unchanged — NOT PAYABLE.** This is a liveness/description measurement of the third-party
Fusion vaults behind the in-scope treasury getters; IPOR's own accounting stays wei-exact (S98/M-355..359).
**S28 stands.**

## 2. M-411 (OBSERVED) — authority probe at s88: role 902 membership UNCHANGED; the s87 UNKNOWN is closed

Command: `RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py` (pin 26,741,200).
The s87 tick deliberately skipped this probe, leaving role 902 membership UNKNOWN *as of s87*; it is now
measured and identical to S111/S112:

```
mgr 0xad88f84c152f9a65f71472235f9e8f3f63abee79  code 8,872 B, EIP-1967 impl/admin/beacon all empty
E. authority() -> 0xa3281cd6a4b7e4d324ba06be334861e867fa7238          (identical to s86)
F. role 902 admin role = 100; getRoleGrantDelay(100)=0, getRoleAdmin(100)=1, getRoleGuardian(100)=2
   hasRole(902, setter EOA 0x6d3be3f8…e6e6) -> [1, 0]               (sole member)
   hasRole(902, {manager EOA, router, poolsTreasury, stETH AmmTreasury, stETH AM vault, 0x…DeaDBeef, 0x0}) -> [0, 0]
G. 9 of 28 PUSH4 constants role-gated; 0xdaf635de updateWithdrawFee -> role 902, 0xdf7843ae -> 200, 0x103cd6c8 -> 901
C. updateWithdrawFee(fee+1) and (fee): OK from the setter EOA only; every other caller reverts 0x068ca9d8
```
No membership drift, no delay change, no setter change ⇒ the role-graph crawler was **not** run (rule 84).

## 3. Method notes (extends the set)

- (**90**) **an `eth_call` archive head is behind the `eth_blockNumber` head, and it moves** — at this tick
  `eth_call` at explicit pins 26,741,600 / 26,742,000 / 26,742,150 / 26,742,200 returned
  `header not found` (-32000) from **both** drpc and mevblocker while 26,741,204 succeeded and
  `eth_blockNumber` reported 26,742,222. Take the pin as `blockNumber − 1` (the harness default) or step
  back until the pin answers; do not conclude "no archive" from a head-adjacent pin (extends rules 82/85).
- (**91**) **a ceiling that is a function of `idle` is invariant to NAV timing** — before arguing that a
  withdrawal ceiling can be timed, test whether `X_obs` moves with `mw` or with `idle`; here it is `idle`
  (stETH/USDC) and only USDT is NAV-linked (M-410).

## 4. Queued (s89)

(a) structure + parameter + fee + fee-edge watches each tick (re-bisect only on a fee move);
(b) per-lane row `fee-edge-four-pool.py` at `blockNumber−1` — alarm is a CHANGE in a lane's failure mode
    or in `X_obs − idle` (rule 90: pass the pin explicitly, head-adjacent pins may 404);
(c) authority probe every few ticks (last: s88, unchanged); role-graph crawler ONLY on a membership change;
(d) freeze class stays CLOSED (S32 + S113) — do not re-measure the margin before ~50k blocks;
(e) any new class must be NAMED first. Do NOT re-open: S115/M-410..M-411, S114/M-405, S113/M-403..M-404,
    S112/M-400..M-402 (+ s85 addendum M-406..M-409), S111/M-398..M-399, S110/M-396..M-397,
    S109/M-393..M-395, S108/M-391..M-392, S107/M-387..M-390, S106/M-383..M-386, S105/M-379..M-381,
    S104, S103, S102, S101, S100, S99, S98, S97, S96, S95, S94, S87, S85, S83, S82, S32/M-103..M-107,
    M-303, S28.
