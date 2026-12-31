# S118 — the rebase falsifier is now frozen and armed (positive path back-tested), and the actor that moved `idle` holds nothing

tick s91 · 2026-12-31T00:4xZ (sandbox clock; order by file position) · read-only chain access
(`eth_call` / `eth_getLogs` / `eth_blockNumber` / `eth_getCode` only). No transaction, no fork, no gate op.
Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; renewal operator-held,
`findings/RENEWAL-REQUEST.md`).
Pins: structure `0x1981f87` (26,746,759) · params `0x1981f88` (26,746,760) · fee/authority-free 26,746,759 ·
lanes 26,746,753 · actor identity 26,746,769 · prereg pre-pin 26,746,657, check pin 26,746,764
(`blockNumber−1`, rule 90). Head at tick start `0x1981f82` = 26,746,754.

**The one open prediction (S117/M-417 §2) is BLOCK-GATED, not testable this tick**: the next Lido
`TokenRebased` is due ≈26,750,233 and the chain advanced 97 blocks since s90. Rather than re-read the same
numbers, this tick did what the prediction needed to *be* a test: it froze the pre-state and the arithmetic
rule into JSON + a harness, and proved the harness's CONFIRMED branch on the already-dated 26,743,087 rebase
(§2). Alarm set green (§0), the only unresolved actor closed at the identity level (§3).
**Verdict unchanged: NOT PAYABLE, S28 stands.**

## 0. Per-tick alarm set (OBSERVED)

```
$ env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s91
WATCH 0x1981f87 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 float=0.025631646988380073 AM=31.420321600592374732 LP=30.374182988204840597 coverage=1.035286x
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x
USDC  supply=70196.480104 float=2750.208094 AM=90586.873507 LP=92628.442120 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.060182 LP=17056.697242 surplus=898.585890 coverage=1.052682x
```

Six structural terms 0 (pycryptodome present: `ModuleNotFoundError` count in the snapshot = 0, rule 78 not
triggered — twenty-seventh tick), `24 paused / 52 not-paused of 76` with `0 DISAGREE`, WIRING GREEN. USDC
surplus 708.639481 / USDT surplus 898.585890 — unchanged to the wei from s88..s90, so IPOR's own accounting
identity is untouched this tick.

```
$ RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
PARAM 0x1981f88 | keys=75 drift=0 new=0

$ RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py
  26746759  11011733042269290   1.101173  2225970955420390693  31420321528856291663  2250755676068630790

$ RPC=https://eth.drpc.org python3 findings/harness/fee-edge-threshold.py
# f* = 929155054846397155 wad = 92.915505%   live fee = 1.101173%   distance 91.814332 pp   (no alarm)
# VERDICT: liquidity (idle) is the binding instant-withdraw constraint at the live fee.
```

**Fee did not move** (`11,011,733,042,269,290`, flat since the 26,746,436 step) ⇒ **no re-bisect** and no new
`WithdrawFeeUpdated` attribution. `idle` bit-identical to the s90 read (`2,225,970,955,420,390,693`).

Per-lane row at 26,746,753 (per-lane lines only; the `# TABLE` row is the recorded S116 §4 display defect):

| lane | idle | mw | X_obs | residual vs model | failure mode |
|---|---|---|---|---|---|
| stETH | 2,225,970,955,420,390,693 | 31,420,321,744,064,540,869 | **2,250,755,676,068,630,790** | **0** | `ceil(idle/(1−fee))`; +1 reverts `BALANCE_EXCEEDED` |
| weETH | 0 | 0 | 0 | 0 | `mw=0` (no shares / no idle) |
| USDC | 11,268,535,883 | 90,586,874,886 | 90,586,874,886 | +79,192,871,276 | mw-payable (5th read, same as s89/s90) |
| USDT | 11,111,648,450 | 17,204,060,443 | 17,204,060,443 | +5,968,691,105 | mw-payable (unchanged) |

Rule 94 read: **no failure-mode change on any lane** ⇒ no alarm. USDC stays mw-payable (≥5,000 blocks now)
and USDT mw-payable; weETH still zero-flow. Implied fee from stETH `X_obs` = global + 1 wei
(`11,011,733,042,269,291` vs `…290`), the eighth reproduction of the half-up ceiling (rule 91).

## 1. M-420 (OBSERVED) — the §2 falsifier is frozen with its pre-state hash and is machine-checked from now on

New harness `findings/harness/steth-rebase-prereg.py` (`record` / `check`). Pre-state frozen at the s90
measurement pin, which is *before* the next rebase:

```
$ RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py record 26746657
# FROZEN findings/harness/steth-rebase-prereg.json
pre_pin=26746657 hash=0x509921cb7ba7451a573253f6b323e3764ddf72f6266925a0deb01d24c59714bf
shares=1775983051750197739 idle=2225970955420390693 fee=11011733042269290 rate=1.253373985312944416
last_rebase=26743087 due~=26750233
```

Check at the current pin (one command, this is what every subsequent tick runs):

```
$ RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check
# prereg pin 26746657 (0x509921cb…)  check pin 26746764
  shares  pre 1775983051750197739  now 1775983051750197739  SAME
  idle    pre 2225970955420390693  now 2225970955420390693  delta +0
  rate    pre 1.253373985312944416  now 1.253373985312944416  delta +0 (+0.000000000%)
  identity residual now 0 (0 = balance == shares*pooled//shares)
  fee     pre 11011733042269290  now 11011733042269290  SAME
  X_obs   model pre 2250755676068630790  now 2250755676068630790  delta 0
  TokenRebased in (26746657, 26746764]: 0
VERDICT FLAT_CONSISTENT - no rebase in window, idle unchanged; due block ~26750233
                         (head 26746764, 3469 blocks away). Re-run at the due block.
```

The harness refuses to accept a fitted answer: it computes the model step **on the frozen share count**
(`floor(s·pooled_after//shares_after) − floor(s·pooled_before//shares_before)`), and returns
`FLOW_OR_BROKEN` instead of a verdict whenever the vault share count moved or the step ≠ the model step, and
`FALSIFIED` only in the case S117 named (a `TokenRebased` exists, shares unchanged, `idle` bit-identical).
Exit 0 = confirmed/consistent, 1 = falsified or flow-contaminated, 2 = usage/pre-state error.

## 2. M-421 (OBSERVED, wei-exact) — the CONFIRMED branch was back-tested on the 26,743,087 rebase from a *different* frozen pin

A falsifier never run in its positive direction is not armed. Frozen a second pre-state at **26,743,000**
(not one of S117's pins) and checked at **26,743,100**:

```
$ PREREG_FILE=/tmp/backtest-prereg.json RPC=https://eth.drpc.org \
    python3 findings/harness/steth-rebase-prereg.py record 26743000   # shares=1796419700456140442 idle=2251443348425784830
$ PREREG_FILE=/tmp/backtest-prereg.json RPC=https://eth.drpc.org \
    python3 findings/harness/steth-rebase-prereg.py check 26743100
  shares  pre 1796419700456140442  now 1796419700456140442  SAME
  idle    pre 2251443348425784830  now 2251585719255398729  delta +142370829613899
  rate    pre 1.253294732769912434  now 1.253373985312944416  delta +7.925254303198236983e-05 (+0.006323536%)
  identity residual now 0
  TokenRebased in (26743000, 26743100]: 1
    block 26743087 tx 0x0ddc621a0ce5e62d… timeElapsed 86400 rate 1.253294732769912434 -> 1.253373985312944416
      (+0.006323536%, 2.3081%/yr)
      APR 2.3081% INSIDE the pre-registered band [2.0, 3.5]
  model step at block 26743087 on the FROZEN share count 1796419700456140442:
    2251443348425784830 -> 2251585719255398729 = +142370829613899
VERDICT CONFIRMED - idle stepped +142370829613899 == the model step to the wei (residual 0).
  X_obs moved +143929871421909 (fee unchanged)
```

Three things are now facts rather than prose: (i) S117/M-416 reproduces **independently** from a pin pair it
never used; (ii) the harness's arithmetic is the same one that will judge the ~26,750,233 rebase; (iii) the
rate step of that rebase is **2.3081 %/yr**, which sits inside the S117 band — so a future step outside
[2.0, 3.5] %/yr is a *new* observation to record, not a fitted success.

Note on the `X_obs` spread (trap, do not read as a leak): `ΔX_obs = +143,929,871,421,909` against
`Δidle = +142,370,829,613,899`. The difference `1,559,041,808,010` is exactly the `1/(1−fee)` gross-up
(`142,370,829,613,899 / 0.989168…`), i.e. the fee-scaled ceiling rising with its argument — **not** a new
token source. Comparing `ΔX_obs` to `Δidle` directly would fabricate a 1.56e12-wei "surplus".

## 3. M-422 (OBSERVED, read-only metadata) — the contract that moved `idle` at 26,744,468 holds nothing; the caller is a plain EOA

Closing the LOW UNKNOWN from S116 §2 / s90 item (d). Out-of-scope counterparties, metadata reads only
(code size, `balanceOf`, bytecode `PUSH4` census at one pin):

```
pin 26746769
0x586d0bce codelen=8551          0x6f3334ec codelen=0
soETH balanceOf(0x586d0bce) raw = 0
vault sharesOf(0x586d0bce)      = 0
vault sharesOf(EOA)             = 0
stETH balanceOf(0x586d0bce)     = 0
vault totalSupply               = 181799323715334653194940
PUSH4 hits in 0x586d0bce: ['totalSupply()', 'transfer(address,uint256)']
has 0x244b0f6a: True
```

- **OBSERVED**: `0x586d0bce…11c6` is 8,551 B of code, dispatches selector `0x244b0f6a` (the one the
  26,744,468 tx called), carries `totalSupply()` and `transfer(address,uint256)` in its dispatch table, has
  **no** `name()`/`symbol()`/`redeem`/`withdraw`/`deposit`/`approve`/`execute`/`multicall`/`swap` PUSH4 —
  consistent with S116's "no metadata". At 26,746,769 it holds **0** vault shares, **0** stETH, **0** soETH.
  The caller `0x6f3334ec…f9b5` has **0 B of code**.
- **INFERRED**: it is a *pass-through holder*, not a position holder — it must have acquired and released the
  stETH AM vault shares inside one call (or a tight sequence), which is why the vault's `idle` dropped
  25.658987420756388 stETH out to `0xf9039d4f…` ("Solid ETH") and the contract kept nothing. That matches
  S92/M-329 (a third-party `redeem()` is what moves this wall) and rules out an operator NAV move for the
  26,744,468 outflow.
- **UNKNOWN (and not needed for payability)**: the human-readable signature of `0x244b0f6a` and whether the
  contract is a known aggregator. No `name()`/`symbol()` was found, so no further non-invasive identity is
  available; a 4-byte database lookup is out of scope for this harness.

Payability impact: **none**. The outflow is a shareholder exit through a router, which is exactly the
approved behaviour of an ERC-4626 vault; it shrinks `idle` and therefore the ceiling pro-rata (M-410).

## 4. Method rules (binding, extends the set to 101)

(**98**) **A prediction written in prose can be re-fitted after the fact; freeze it** — pre-state fields,
the pre-block *hash*, the exact integer arithmetic and a fixed verdict vocabulary — and **back-test the
positive branch on a past event before the due block**. A falsifier that has never returned CONFIRMED is not
armed (M-421).
(**99**) **The step must be computed on the frozen share count.** `idle = shares×rate` gives a step per *share
count*; if the vault's shares moved between the two pins the step is flow-contaminated and the model is
untested, so the verdict must degrade to `FLOW_OR_BROKEN`, never to a pass (harness-enforced, M-420).
(**100**) **A gross-up ceiling must not be differenced against its argument.** With `X = ceil(idle/(1−fee))`,
a rebase raises `X` by more than it raises `idle`; the difference is `idle/(1−fee) − idle`, so any
`X_obs − idle` "surplus" that matches `fee·X_obs` is arithmetic, not a source of tokens (M-421).
(**101**) **"Identity" of a counterparty = code + dispatch + holdings at a named pin.** Code size alone says
nothing about whether value passed through it: a holder of 0 at the check pin is evidence of a *transient*
role, which is what separates a pass-through from a position holder (M-422).

## 5. Verdict

Alarm set green, fee flat, no lane failure-mode change, no new surface opened, and the one open prediction is
frozen and armed at a block 3,469 away. **NOT PAYABLE; S28 stands.** The next tick's primary action is a
single command: `python3 findings/harness/steth-rebase-prereg.py check` — taken at or after ~26,750,233.

Raw: `findings/snapshots/watch-s91-20261231T0041Z/`, `findings/snapshots/s91-20261231T0041Z/`
(`watch.out`, `param.out`, `fee.out`, `fee-edge.out`, `lanes.out`, `prereg-check.out`,
`prereg-backtest.out`, `actor-identity.out`), plus `findings/harness/steth-rebase-prereg.json` (frozen).
