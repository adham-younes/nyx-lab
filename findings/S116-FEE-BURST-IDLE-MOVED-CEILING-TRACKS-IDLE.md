# S116 — the fee stepped FOUR times in 1,190 blocks, `idle` moved for the first time, and the ceiling followed `idle` (rule 91 confirmed with `idle` as the free variable)

tick s89 · 2026-12-31T00:0xZ (sandbox clock) · read-only chain access (`eth_call` / `eth_getStorageAt` /
`eth_getLogs` / `eth_getBlockByNumber` only). No transaction, no fork, no gate op.
Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; renewal operator-held,
`findings/RENEWAL-REQUEST.md`).
RPC `https://eth.drpc.org` · structure pin head `0x1981ec6` (26,746,566) · measurement pin **26,746,566**
(`blockNumber−1`, rule 90).

**This tick broke the s65..s88 baseline in two independent places** (fee and `idle`), which is why it is a
measurement tick and not a watch tick: the S115/M-410 claim "the ceiling is a function of `idle`, not NAV"
had only ever been tested at pins where `idle` was **bit-identical**. It is now tested at a changed `idle`.

## 0. Per-tick alarm set (OBSERVED)

```
$ env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s89
WATCH 0x1981ec6 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 float=0.025631646988380073 AM=31.420328630728515452 LP=30.374190018340981320 coverage=1.035286x rate=1.163768311393866891
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90586.941093 LP=92628.509706 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.073015 LP=17056.710075 surplus=898.585890 coverage=1.052682x

$ RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
   withdrawManager.getWithdrawFee: 10831954427582520 -> 11011733042269290
PARAM 0x1981ec7 | keys=75 drift=1 new=0
```

Structure watch is green (six terms 0, 24/52 of 76, 0 DISAGREE, wiring green). The parameter watch fired on
exactly one key — `withdrawManager.getWithdrawFee` — which is the subject of §1. Coverage moved by
1.035293x → 1.035286x (AM grew with accrual); the USDC/USDT surpluses are unchanged to the wei
(708.639481 / 898.585890), so IPOR's own assets-vs-liabilities identity is untouched by anything below.

Raw: `findings/snapshots/watch-s89-20261231T0002Z/`, `findings/snapshots/s89-20261231T0002Z/param.raw`.

## 1. M-412 (OBSERVED, block-dated) — FOUR `updateWithdrawFee` steps in 1,190 blocks

Command (four bisections, each the first change inside its interval; contiguous intervals ⇒ the set is
complete, see caveat):

```
RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py --bisect 26739935 26746566
RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py --bisect 26745246 26746566
RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py --bisect 26745849 26746566
RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py --bisect 26746140 26746566
```

| # | block | fee (wad) | % | tx | sender | selector | arg |
|---|---|---|---|---|---|---|---|
| 0 | 26,739,885 (s76, prior plateau) | 10,831,954,427,582,520 | 1.083195 | `0x56ac89fb…b2c5ec` | `0x6d3be3f8…e6e6` | `0xdaf635de` | same |
| 1 | **26,745,246** | 11,424,147,653,813,550 | 1.142415 | `0x02efc1e7d4e7e46c82f94d838eefe7a535fdd9159a6a73e9de701925c6ecc854` | `0x6d3be3f8…e6e6` | `0xdaf635de` | `0x289633a6c4652e` |
| 2 | **26,745,849** | 11,072,828,175,384,140 | 1.107283 | `0x01f7647ee0494f64094a0575409afc1211b227ade5c5a5c7605b73663c6e4ed9` | `0x6d3be3f8…e6e6` | `0xdaf635de` | `0x2756adb60d7e4c` |
| 3 | **26,746,140** | 11,431,726,081,318,150 | 1.143173 | `0x715460b4c9f8591722d5ee558921663458fe8abd6ab963c21f6f8801df14e14a` | `0x6d3be3f8…e6e6` | `0xdaf635de` | `0x289d18243f1d06` |
| 4 | **26,746,436** | 11,011,733,042,269,290 | 1.101173 | `0x79760ffab9d67a1f51b15e67d118c43094dc71dbdeeae1ac479a3933f6e1888e` | `0x6d3be3f8…e6e6` | `0xdaf635de` | `0x271f1ce4588c6a` |

Every step: `status=0x1`, one log, `topic0=0x9a1f74aeeb037eb3d45b22a56376dadd6ba6ded25ec3727e520415f6c76768a9`
= `WithdrawFeeUpdated(uint256)`, `data` = the new fee exactly as listed. Sender is the **same sole role-902
EOA** as M-376/M-398 (`0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6`, 0 bytes of code — hot key). Block
timestamps 1,798,659,455 / 1,798,666,751 / 1,798,670,255 / 1,798,673,843 ⇒ the four steps span
**7,388 s ≈ 2.05 h**.

**INFERRED.** (a) The s76..s88 "plateau" (10,831,954,427,582,520 held 26,739,885 → 26,745,246, 6,361
blocks ≈ 21 h) is over: the fee is now a *tuned* parameter, not a constant, and it moved **four times in
two hours**. (b) The direction is oscillating, not monotone (up 5.47 %, down 3.08 %, up 3.24 %, down
3.67 %), which is the signature of a human/keeper reacting to something (likely vault flow), not of an
automatic decay — the value is piecewise constant between steps (M-376). (c) The 3-day-fee-change count
goes 3 (s76) → 7 (now), so any figure of the form "the ceiling is X % of supply" must carry the pin *and*
the fee.

**Caveat (OBSERVED limitation of the method).** Bisection finds the *first* block whose fee differs from
the interval's low pin. A step-and-return *inside* an interval would be invisible. Each interval here ended
at exactly the value observed at the next step's block and the intervals are contiguous, so the four steps
are consistent and no fifth step is observable between 26,739,935 and 26,746,566 by this method — that is
"no observed change", not "no change".

Raw: `findings/snapshots/s89-20261231T0002Z/fee-bisect{,2,3,4}.raw`.

## 2. M-413 (OBSERVED, block-dated) — `idle` moved for the first time in the measured window, and it was the operator

Prior to this tick `idle` on the stETH AM vault had been **bit-identical**
(2,251,443,348,425,784,830) at every pin since s65 (M-410 table). It is now **2,225,970,955,420,390,693**
(−25,472,393,005,394,137 wei = −0.025472393005394137 stETH).

```
RPC=https://eth.drpc.org python3 findings/harness/steth-vault-idle-flow.py --from 26739935 --to 26746566 --events
# vault inflows  : n=1 sum=44223585748352 (0.000044223585748352 stETH)
# vault outflows : n=1 sum=25658987420756388 (0.025658987420756389 stETH)
# net flow       : -25614763835008036 (-0.025614763835008037 stETH)
# idle delta     : -25472393005394137 | explained by net flow: False
```

| block | dir | stETH | counterparty | tx |
|---|---|---|---|---|
| 26,744,303 | in | 0.000044223585748352 | `0x7f39c581f595b53c5cb19bd0b3f8da6c935e2ca0` (wstETH) | `0x46d13e502bd29b2f8e79e735d493fd0708cce698cb24b1d9118b897eac10404a` |
| 26,744,468 | out | 0.025658987420756389 | `0xf9039d4f49686f34936b6937d13bbbe413f910c4` (`name()="Solid ETH"`, `symbol()="soETH"`, 7,706 B) | `0xeab569a38c802bb9436026464fdb6331e04e94e65af70030de5b92770c00f24c` |

Attribution of both legs (OBSERVED, `eth_getTransactionByHash`/`Receipt`):

- inflow: tx **from the ops EOA `0x6d3be3f8…e6e6` to the vault** `0xb8a45110…715e`, selector
  `0xbaae8abf` = `execute((address,bytes)[])` = vault role 200 (M-407), 62 logs, status 1.
- outflow: tx from EOA `0x6f3334ec6355ed6f70100cd1cd6736505cd0f9b5` (0 B of code) to
  `0x586d0bce566abcd4081818c32c216510985211c6` (8,551 B, no `name()`/`symbol()`), selector `0x244b0f6a`,
  9 logs, status 1.

**INFERRED.** The vault's `idle` is being **reallocated between markets by the operator** (`execute`), not
by a depositor: the outflow leaves for a "Solid ETH" (soETH) market token, i.e. a fuse allocation, while
`maxWithdraw` (NAV) is essentially unchanged (31,413,643,547,468,305,611 at 26,741,204 → 31,420,328,487,256,349,314
at 26,746,566, *up*). **UNKNOWN** this tick: what `0x586d0bce…` is (no metadata) and whether the
`0x6f3334ec…` caller is the market adapter or a third party; resolving it is not needed for the payability
question and is queued, not guessed.

**Residual (OBSERVED, 142,370,829,613,899 wei = +0.000142370829613899 stETH, i.e. +0.006325 % of `idle`
over 6,631 blocks ≈ 22 h).** Transfers do not explain it. **INFERRED:** Lido's daily rebase — stETH is a
rebasing token, so `balanceOf(vault)` grows without a `Transfer` event; +0.006325 %/day ≈ 2.3 %/yr, in
range for stETH's APR. **Falsifiable prediction (queued, cheap):** over the next ~7,200 blocks with no
vault-involving transfer, `idle` should read **higher** by ~0.0063 %, and the ceiling `X_obs` with it. If
`idle` is instead flat, the residual is a mis-accounted fuse credit and must be chased.

## 3. M-414 (OBSERVED, wei-exact) — the ceiling identity holds at the NEW `idle` and the NEW fee; rule 91 confirmed with `idle` as the free variable

```
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26746566
```

stETH lane, pin 26,746,566:

| term | value (wei) |
|---|---|
| `idle` | 2,225,970,955,420,390,693 |
| fee(global) | 11,011,733,042,269,290 |
| `mw` = `nav(convertToAssets)` | 31,420,328,487,256,349,314 (NAV == mw) |
| model `ceil(idle·1e18/(1e18−fee))` | **2,250,755,676,068,630,790** |
| `X_obs` (largest non-reverting `withdraw` from the treasury) | **2,250,755,676,068,630,790** |
| residual | **0** |
| `X_obs + 1` | reverts `BALANCE_EXCEEDED` |
| implied fee from `X_obs` | 11,011,733,042,269,291 (= global fee + 1 wei) |
| `X_obs − idle` | 24,784,720,648,240,097 |

This is the **sixth** confirmation of the S94/M-339 identity and the **first** at a pin where `idle` itself
had moved. S115/M-410 could only show "the ceiling does not track NAV while `idle` is constant"; this shows
the positive direction: **`idle` moved −25,472,393,005,394,137 wei and the ceiling moved
−25,341,419,454,766,424 wei (−25,341,419,454,766,424 = 2,276,097,937,558,129,049 − 2,250,755,676,068,630,790),
i.e. in the same direction and at the 1/(1−fee) scale, while NAV went UP.** The model term is
`Δidle/(1−fee)` = 25,472,393,005,394,137/0.988988… = 25,755,996,564,2xx,xxx wei *before* the fee steps
intervened — the exact decomposition across the four fee steps is not separable without a bisection per fee
epoch, so it is carried as OBSERVED endpoint values, not as a fitted ratio.

**Payability: unchanged — NOT PAYABLE.** A ceiling that moves with an operator-managed `idle` and an
operator-set fee is a liveness surface, and no party can withdraw above fair value (the fee term only ever
*reduces* the payout). **S28 stands.**

## 4. M-415 (OBSERVED, block-dated) — the USDC lane flipped from wall-CLOSED to wall-OPEN, and it was another operator `execute`

S115 pinned USDC at 26,740,100 / 26,741,102 / 26,741,204 as **wall-closed** (`X_obs = idle + 1,485`,
`withdraw(mw)` reverting `ERC20: transfer amount exceeds balance`). At 26,746,566 the same probe reads
**`X_obs = mw = 90,586,939,714` — "mw-payable"**: the wall is open. Per the queued alarm ("a CHANGE in a
lane's failure mode is the alarm"), this is a firing.

```
RPC=https://eth.drpc.org python3 findings/harness/usdc-wall-flip-bisect.py 26741102 26746566
lo 26741102: idle=11267987135 maxWithdraw=90582019196 pay=False  ... transfer amount exceeds balance
hi 26746566: idle=11268535883 maxWithdraw=90586939714 pay=True
FLIP: last block with pay=False = 26742180; first block with pay=True = 26742181
      idle move across the flip = 19550 wei
```

Cause, dated to the block (OBSERVED): block 26,742,181 contains tx
`0x1d9576624e314fe011518dbf4a5be73c23c73823ccf1440b20afae55290b7176`, **from `0x6d3be3f8…e6e6` to the
USDC AM vault `0x43ee0243…7ca2`, selector `0xbaae8abf` = `execute((address,bytes)[])` (vault role 200,
M-407), 5 logs**, and block 26,742,180 contains no vault transaction at all. The vault's `idle` moved only
19,550 wei (0.01955 USDC) across the flip.

**INFERRED.** The USDC instant-withdraw wall is an **operator-controlled market position**, moved by
`execute` from the same hot key — the same attribution as M-362 (first flip, block 26,739,308). It is now
dated twice: closed at 26,739,308 → open … closed again by 26,741,102 → open at 26,742,181. The
`wall-closed` window this time was 1,079 blocks (26,741,102 → 26,742,180, ≈ 3.6 h). **UNKNOWN:** the
specific fuse/market inside the `execute` batch (the calldata is 1,482 bytes of batched calls and was not
decoded this tick).

**Payability: unchanged — NOT PAYABLE.** The wall's open/closed state is third-party market liquidity
behind the in-scope treasury getter; it moves in the *user's* favour when it opens. **S28 stands.**

USDT lane (OBSERVED, unchanged mode): `X_obs = mw = 17,204,072,753`, `idle = 11,111,648,450`, residual vs
model +5,968,703,415 (markets pay the whole NAV synchronously, M-405/M-410). weETH lane: `idle = mw = 0`.

**Harness display defect (OBSERVED, not a chain fact).** The `# TABLE` block of `fee-edge-four-pool.py`
prints the USDC/USDT `X_obs` column with the `residual` field concatenated
(`9058693971479192936104` = `90586939714` ‖ `79192936104`; `172040727535968703415` = `17204072753` ‖
`5968703415`). The per-lane lines above are authoritative; the table row must not be quoted (rule 86
family — a number assembled from two fields is not the value).

## 5. Method notes (extends the set)

- (**92**) **"bit-identical `idle`" is an epoch, not a property** — for a rebasing asset (stETH) `idle`
  drifts daily even with zero transfers (here +0.006325 %/22 h, INFERRED rebase). Any identity that is
  stated as a function of `idle` must state *which* `idle`, and a flat `idle` across a long window is
  itself evidence worth noting (it means no rebase boundary and no reallocation).
- (**93**) **a mutable parameter that has been flat for 20 h can move four times in the next two** — the
  "plateau" is never evidence of a constant; the per-tick read is the only protection, and every step must
  be dated and attributed (M-412), because the ceiling is a function of it.
- (**94**) **an alarm defined as "a CHANGE in a lane's failure mode" needs the failure mode read, not the
  number** — the USDC lane read a *larger* `X_obs` at this tick for the opposite reason than at s88
  (`mw-payable` now vs `idle+1,485` then); comparing amounts alone would have hidden the flip (M-415).

## 6. Queued (s90)

(a) structure + parameter + fee + fee-edge watches every tick; **re-bisect the stETH bound only if the fee
moves again** (it is now moving frequently — expect to);
(b) the §2 rebase prediction: read `idle` after ~7,200 blocks with no vault transfer and check +0.0063 %;
(c) resolve `0x586d0bce…` (code, no metadata) and the `0x6f3334ec…` caller of the idle outflow — LOW,
does not gate payability;
(d) the per-lane row at `blockNumber−1`; alarm only on a *failure-mode* change or on `X_obs − idle` drift
(rule 94), and quote the per-lane lines, never the `# TABLE` row (harness defect above);
(e) authority probe next tick (last run s88, unchanged); role-graph crawler ONLY on a membership change;
(f) the freeze class stays CLOSED (S32 + S113); any new class must be NAMED first.
Do NOT re-open: S115/M-410..M-411, S114/M-405, S113/M-403..M-404, S112/M-400..M-402 (+ s85 addendum
M-406..M-409), S111/M-398..M-399, S110/M-396..M-397, S109/M-393..M-395, S108/M-391..M-392,
S107/M-387..M-390, S106/M-383..M-386, S105/M-379..M-381, S104, S103, S102, S101, S100, S99, S98, S97, S96,
S95, S94, S87, S85, S83, S82, S32/M-103..M-107, M-303, S28.
