# S119 — the armed tripwire reads FLAT to the head pin, and the pause census needed a second RPC (a failed sub-script's zero is not a zero)

tick s92 · 2026-12-31T01:0xZ (sandbox clock; order by file position) · read-only chain access
(`eth_call` / `eth_getStorageAt` / `eth_getLogs` / `eth_blockNumber` only). No transaction, no fork, no gate op.
Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; renewal operator-held,
`findings/RENEWAL-REQUEST.md`; the operator command is in `docs/RENEWAL.md`).
Pins: structure `0x1981ff8` (26,746,872) · params `0x1981fff` (26,746,879) · fee 26,746,878 ·
lanes/authority 26,746,877 (`blockNumber−1`, rule 90) · prereg check pin 26,746,864 · weETH storage
26,746,800 and 26,746,877.

**The tick in one line:** the frozen falsifier (S118/M-420) is still inside its epoch and returned
`FLAT_CONSISTENT` with **3,355 blocks** to the due block (**≈11.27 h** at the measured 12.0907 s/block,
i.e. ≈**2026-12-31T12:26Z**), the alarm set is green on every term that actually executed, and the one
dimension that did *not* execute — the 76-row pause census — is reported as **UNMEASURED first, then
re-measured green on a second RPC** (§1). No new payable surface. **Verdict unchanged: NOT PAYABLE, S28
stands.**

## 0. Per-tick alarm set (OBSERVED, with one term that had to be re-measured)

```
$ env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s92
impl    rc=0
wiring  rc=0
pause   rc=1                       <-- HTTP 408 from drpc: the census did NOT run
soap    rc=0
emerg   rc=0
WATCH 0x1981ff8 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025631646988380073 AM=31.420317547503681358 LP=30.374178935116147234 coverage=1.035286x rate=1.163767886746959692
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90586.834542 LP=92628.403155 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.052783 LP=17056.689843 surplus=898.585890 coverage=1.052682x
WIRING GREEN - every pointer matches the S2/S20 baseline
```

OBSERVED: `pause_disagree=0` in that line is the **failed-default of a crashed sub-script**, not a
measurement. `findings/snapshots/watch-s92-20261231T0104Z/pause.txt` ends in
`urllib.error.HTTPError: HTTP Error 408: Request Timeout` from `full-pause-census.py`; a retry on
`https://rpc.mevblocker.io` failed `HTTP Error 504: Gateway Timeout`. Third attempt on drpc succeeded:

```
$ RPC=https://eth.drpc.org python3 findings/harness/full-pause-census.py     # rc=0
# block=latest rpc=https://eth.drpc.org router=0x16d104009964e694761C0bf09d7Be49B7E3C26fd impl=0xcc735caf5354415308dbd826e9734a70b69461d6 pauseSlot=1000005
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
```

OBSERVED: **76 rows, 76 `AGREE`, 0 `DISAGREE`, 24 paused / 52 not-paused** — bit-for-bit the same
partition as S23 / s91, two agree-sources (storage slot 1000005 and `paused(bytes4)`) on every row. So the
term is green, but it is green *because of the retry*, and the first line of this tick must say so.

Rest of the set (all executed, all unchanged):

```
$ RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
PARAM 0x1981fff | keys=75 drift=0 new=0                        (no PARAMDRIFT line)

$ RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py
       pin                fee         fee%                     idle              maxWithdraw                    bound
  26739817  10410065415962150     1.041007      2251443348425784830     31413693716380136372      2275127575314467793
  26739885  10831954427582520     1.083195      2251443348425784830     31413691242002068951      2276097937558129049
  26739935  10831954427582520     1.083195      2251443348425784830     31413689448974483863      2276097937558129049
  26746878  11011733042269290     1.101173      2225970955420390693     31420317260559349084      2250755676068630790
```

OBSERVED: fee `11,011,733,042,269,290` (1.101173 %) — **fifth identical read** since 26,746,436; `idle`
bit-identical `2,225,970,955,420,390,693` to s91's read and to the frozen prereg pre-state; bound
`2,250,755,676,068,630,790` identical. ⇒ **no re-bisect** (brief item (b) condition: re-bisect only on a
fee move).

```
$ RPC=https://eth.drpc.org python3 findings/harness/fee-edge-threshold.py
# f* = 929155045222456687 wad = 92.915505%   live fee = 11011733042269290 wad = 1.101173%
# distance f* - fee = 918143312180187397 wad = 91.814331 pp
# VERDICT: fee 1.1012% is 91.81 pp BELOW the 92.9155% crossing; liquidity (idle) binds at the live fee.
```

OBSERVED/INFERRED: the distance moved `91.814332 → 91.814331` pp since s91 while `idle` is
bit-identical; that is `f* = 1 − idle/mw` tracking a **rising `maxWithdraw`** (31,420,317,260,559,349,084
now vs 31,420,322,964,273,906,18-ish at s91's pin — the vault NAV rises, `idle` does not), i.e. arithmetic
on the mw term, not a fee or idle change. No alarm (alarm requires live fee ≥ f*).

```
$ RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26746877     # per-lane lines
stETH  idle 2225970955420390693  model ceil(idle/(1-fee)) 2250755676068630790  X_obs 2250755676068630790  residual 0   [liquidity-bound]
weETH  idle 0  mw 0  nav 0  model 0  X_obs 0  residual 0                                                    [mw=0 (no shares / no idle)]
USDC   idle 11268535883  mw 90586832128  X_obs 90586832128  residual 79192828518                             [mw-payable]
USDT   idle 11111648450  mw 17204052325  X_obs 17204052325  residual 5968682987                              [mw-payable]
```

OBSERVED: **failure MODES identical to s90/s91 on all four lanes** (stETH liquidity-bound residual 0; USDC
mw-payable; USDT mw-payable; weETH 0/0/0) ⇒ rule 94 read: **no alarm**, no re-bisect. Noted but not an
alarm: USDC `idle` `11,268,535,883` and USDT `idle` `11,111,648,450` are both static, while the mw term
behind the USDC lane keeps rising (90,586,832,128 at this pin vs 90,586,874,886 recorded at s91 — a
4×10⁴ wei spread on a 9×10¹⁰ value, consistent with the S115 finding that the ceiling is idle-derived and
the mw term is the vault's own NAV mark).

## 1. The armed falsifier (S118/M-420): FLAT_CONSISTENT, 3,355 blocks out (OBSERVED)

```
$ RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check
# prereg pin 26746657 (0x509921cb7ba7451a573253f6b323e3764ddf72f6266925a0deb01d24c59714bf)  check pin 26746864
  shares  pre 1775983051750197739  now 1775983051750197739  SAME
  idle    pre 2225970955420390693  now 2225970955420390693  delta +0
  rate    pre 1.253373985312944416  now 1.253373985312944416  delta +0.000000000000000000e+00 (+0.000000000%)
  identity residual now 0 (0 = balance == shares*pooled//shares)
  fee     pre 11011733042269290  now 11011733042269290  SAME
  X_obs   model pre 2250755676068630790  now 2250755676068630790  delta 0
  TokenRebased in (26746657, 26746864]: 0
VERDICT FLAT_CONSISTENT - no rebase in window, idle unchanged; due block ~26750233 (head 26746864, 3369 blocks away). Re-run at the due block.
# rc=0
```

OBSERVED: shares, idle, rate, fee and the model ceiling are **bit-identical** to the frozen pre-state;
identity residual **0**; **zero `TokenRebased`** in the window. The frozen file
`findings/harness/steth-rebase-prereg.json` was **not touched** (rule 98).

OBSERVED (arithmetic, exact integers): head at the fee pin is **26,746,878**, so remaining blocks to
`due_block 26,750,233` = **3,355**; measured block time `86,400 s / 7,146 blocks = 12.09068 s` ⇒
**40,564 s ≈ 11.27 h** ⇒ due ≈ **2026-12-31T12:26Z** (sandbox clock). This is stated so later ticks can
*schedule* the check instead of re-reading a legally-flat number (rule 97: a flat balance is bounded by
the rebase period, so a flat read is evidence only up to the due block).

OBSERVED: the flat epoch now spans **26,744,468 → 26,746,877 = 2,409 blocks**, still well under the
measured 7,146-block period ⇒ consistent with `idle = shares × rate`, no unnamed writer.

## 2. Authority probe (due this tick, last run s90): unchanged, crawler not run

```
$ RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py 26746877
A. code size = 8872 bytes; EIP1967 impl/admin/beacon = 0x0 (empty)
C. setter EOA 0x6d3b…e6e6  fee+1: OK | fee: OK        (all seven other callers: REVERT 0x068ca9d8 = IPOR_402 family)
E. authority() -> 0xa3281cd6a4b7e4d324ba06be334861e867fa7238  (AccessManager, code 18539 bytes)
   getTargetFunctionRole(mgr, updateWithdrawFee) -> 902 ; isTargetClosed(mgr) -> 0 ; getTargetAdminDelay -> 0
   getRoleGrantDelay(902) -> 0 ; getRoleAdmin(902) -> 100 ; getRoleGuardian(902) -> 2
   canCall/hasRole: setter EOA -> [1,0]/[1,0] ; every other probed address -> [0,0]
G. 9 of 28 PUSH4 constants are role-gated (roles 3, 5, 100, 200, 901, 902)
```

OBSERVED: **identical** to S111/S112/s90 — role 902 with `admin=100`, `guardian=2`, `grantDelay=0`, one
immediate member (the setter EOA), zero members among manager EOA / router / poolsTreasury / stETH
AmmTreasury / stETH AM vault / control EOA / zero address, and no EIP-1967 proxy shape on the manager
(authority comes from `authority()` via OZ v5 `AccessManaged`, as S111 found). ⇒ **no membership change ⇒
crawler NOT run** (rule 84).

## 3. weETH bucket-word invariant watch at two new pins (LOW surface (c))

```
$ RPC=https://eth.drpc.org PINS=26746800,26746877 python3 findings/harness/weeth-bucket-word-watch.py
# rpc=https://eth.drpc.org weETH storage=0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5 slots 190..220
PIN 26746800 (0x1981fb0) nonzero -> NONE (all 31 words zero)
PIN 26746877 (0x1981ffd) nonzero -> NONE (all 31 words zero)
```

OBSERVED: **62/62 zero** at two pins (26,746,800 and 26,746,877), extending M-404's window to a fourth and
fifth pin (s87: 31/31 zero at 26,700,000 / 26,720,000 / 26,741,000). Since the deployed weETH lane exposes
no swap selector, the bucket words are the invariant that *would* break if a bucket writer appeared; they
have not. INFERRED: the 100 %-of-float weETH freeze margin is unchanged.

## 4. Verdict

**NOT PAYABLE. S28 stands.** Nothing this tick creates a value-extraction path: the only live prediction is
inside its epoch (§1), the fee is flat and 91.81 pp below its crossing (§0), the four lane failure modes are
unchanged (§0), the with-draw-fee authority has one immediate member and did not move (§2), and the weETH
bucket invariant is still all-zero (§3).

Next tick (s93), in order: (a) re-run `steth-rebase-prereg.py check` — one command, expect
`FLAT_CONSISTENT` until ≈26,750,233 (≈2026-12-31T12:26Z at 12.0907 s/block); the CONFIRMED branch is armed
(M-421) and the pre-state is frozen, **do not re-record it**; (b) the per-tick set, with the pause census
**retried on a second RPC whenever its sub-script returns rc=1** (rule 102); (c) authority probe not due
until a membership or setter change is suspected; (d) freeze class stays CLOSED (S32 + S113); (e) a new
class must be NAMED first.

Raw: `findings/snapshots/s92-20261231T0103Z/` (`prereg-check.log`, `param.log`, `fee.log`, `fee-edge.log`,
`lane-row.log`, `authority.log`, `weeth-bucket.log`) and `findings/snapshots/watch-s92-20261231T0104Z/`
(`watch.log`, `pause.txt` = the failed-first run, `pause-retry.txt`, `pause-retry2.txt` = the successful
re-measurement, plus `impl.txt`, `wiring.txt`, `soap4.txt`, `emergency.txt`, `SUMMARY.txt`).
