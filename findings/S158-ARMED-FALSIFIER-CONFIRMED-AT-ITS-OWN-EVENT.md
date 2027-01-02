# S158 — the armed S118 falsifier is CONFIRMED at its own event, to the wei; and it had sat unadjudicated because a deposit landed 18 blocks after the rebase

**Tick s131.** Start head `26,761,450` (`0x19858ea`) — three RPCs agree (drpc / publicnode / mevblocker).
Read-only: `eth_call`, `eth_getLogs`, `eth_getBlockByNumber`. **No transaction.** Stage `post_window_readonly`
(grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; renewal operator-held, `findings/RENEWAL-REQUEST.md`).

Unit of work: the one genuinely open, falsifiable item left in the record — the S118/M-420 pre-registered
falsifier had **never been adjudicated against its own due event**, because every tick from s127 to s130
recorded `preregs — not re-run`. It is adjudicated below.

---

## 0. Alarm set (queued item (a)) — green, and the bound re-pin trigger did NOT fire

OBSERVED — `bash findings/harness/standing-watch.sh s131` (pin printed `0x19858ec` = `26,761,452`, converted by
expression per rule 187):

```
WATCH 0x19858ec | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025635320984763933 AM=31.437971265914114111 LP=30.391836327522963856 coverage=1.035265x rate=1.164444418820160380
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90604.061473 LP=92645.630086 surplus=708.639481 coverage=1.007649x
USDT  supply=12839.637171 float=751.222950 AM=17205.347279 LP=17057.984339 surplus=898.585890 coverage=1.052678x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Five sub-probes `rc=0`. Both legacy `surplus` invariants **byte-identical to s65..s130** (`708.639481` /
`898.585890`). stETH `float` `0.025635320984763933` **bit-identical to s129 and s130** ⇒ no rebase since
`26,757,377` (consistent with M-578 below: the next one is ~10 h away, the cadence is time-driven, M-424).

OBSERVED — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py`:
`PARAM 0x19858ec | keys=75 drift=1 new=0`; the single drift line is
`withdrawManager.getWithdrawFee: 9271774321361920 -> 7368655560654280`, i.e. the **already-recorded s130 move**
(baseline is the s115-era value; `drift=1` is not a move count, rule 180).

OBSERVED — `python3 findings/harness/fee-event-series.py` (cursor `26,761,350` → head):
```
# RAW_LOGS 0 events over [26761351, 26761453]
FEE-SERIES 26761453 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=26761323 | window=[26761351, 26761453] | events=0
```
⇒ the fee `7,368,655,560,654,280` = **0.736866 %**, set at `26,761,323`, has held **≥130 blocks**, quoted as a
**count** of moves (rule 146), not as "unchanged since".

OBSERVED — the queued re-pin trigger (brief item (b)) did **not** fire. At pin `26,761,453` (`head−1`),
`findings/snapshots/s131-20270102T0205Z/lane-26761453.txt`:

| term | value |
|---|---|
| `fee` | `7,368,655,560,654,280` (0.736866 %) — identical to pin C |
| `idle` = `stETH.balanceOf(AM)` | `2,253,447,329,580,800,809` — **delta 0** vs pins A/B/C (**4th** consecutive pin) |
| `mw` = `AM.maxWithdraw(treasury)` | `31,437,971,158,249,089,310` |
| `nav` = `AM.convertToAssets(shares)` | `31,437,971,158,249,089,310` — `NAV == mw` |
| `model` = `ceil(idle/(1−fee))` | `2,270,175,470,686,536,101` (identical to pin C) |
| `mw − model` | `29,167,795,687,562,553,209` |
| `mw/X` | `13.848256` |

Both triggers required by brief item (b) (fee moves **or** `idle` moves) are quiet ⇒ `fee-edge-four-pool.py`
was **not** re-run; the three-pin bound law (S157/M-574) stands untouched. Drift, not an event: `mw` fell
`3,768,275,868,043` wei from pin C (`26,761,349` → `26,761,453`, 104 blocks); the recorded accrual step
`−35,870,919,553` wei/blk (M-513) projects `−3,730,575,633,512` over 104 slots, so the observed span is **1.0 %
larger** than the projection. The per-block rate was **not** re-measured this tick, so the 1.0 % is recorded as
an unexplained residual, **not** fitted (rule 151: a magnitude is not a level).

---

## 1. M-576 — OBSERVED: the armed prereg is CONFIRMED at its own event, wei-exact

The frozen record (`findings/harness/steth-rebase-prereg.json`, written **2026-12-31T00:43:33Z**, never edited
since — rule 98): `pre_pin 26,746,657`, `pre_block_hash 0x509921cb7ba7451a573253f6b323e3764ddf72f6266925a0deb01d24c59714bf`,
`vault_shares 1,775,983,051,750,197,739`, `vault_idle 2,225,970,955,420,390,693`,
`model_idle 2,225,970,955,420,390,693` (identity residual 0), `fee 11,011,733,042,269,290`,
`due_block 26,750,233`, `apr_band_pct [2.0, 3.5]`, prediction: *"idle steps by
`floor(s*pooled_after//shares_after) − floor(s*pooled_before//shares_before)`; a flat idle at the due block with
no vault transfer FALSIFIES `idle = shares*rate`"*.

Command and raw output (`findings/snapshots/s131-20270102T0205Z/prereg-check-26750240.txt`):

```bash
python3 findings/harness/steth-rebase-prereg.py check 26750240
```
```
# prereg pin 26746657 (0x509921cb7ba7451a573253f6b323e3764ddf72f6266925a0deb01d24c59714bf)  check pin 26750240
  shares  pre 1775983051750197739  now 1775983051750197739  SAME
  idle    pre 2225970955420390693  now 2226125445710656194  delta +154490290265501
  rate    pre 1.253373985312944416  now 1.253460973919121368  delta +8.698860617695203246e-05 (+0.006940355%)
  identity residual now 0 (0 = balance == shares*pooled//shares)
  fee     pre 11011733042269290  now 10994913434618710  CHANGED (ceiling moved - re-bisect)
  X_obs   model pre 2250755676068630790  now 2250873606162682940  delta 117930094052150
  TokenRebased in (26746657, 26750240]: 1
    block 26750230 tx 0xf449026f8e725237… timeElapsed 86400 rate 1.253373985312944416 -> 1.253460973919121368 (+0.006940355%, 2.5332%/yr)
      APR 2.5332% INSIDE the pre-registered band [2.0, 3.5]

  model step at block 26750230 on the FROZEN share count 1775983051750197739:
    2225970955420390693 -> 2226125445710656194 = +154490290265501

VERDICT CONFIRMED - idle stepped +154490290265501 == the model step to the wei (residual 0). idle = shares*rate holds across a block-dated rebase.
```

- The predicted event exists: **`TokenRebased` at block `26,750,230`**, tx `0xf449026f8e725237…`,
  `timeElapsed 86,400` (the time-driven cadence of M-424, not a block count).
- The due block was `26,750,233` (mode) and the measured due **window** `[26,750,228, 26,750,277]` (M-430);
  the event landed **3 blocks before the mode**, i.e. inside the window.
- Realised step `+154,490,290,265,501` wei == the model step computed on the **frozen** share count,
  **residual 0 wei**. Identity `idle == sharesOf(AM)*getTotalPooledEther()//getTotalShares()` residual **0** at
  the check pin.
- APR `2.5332 %/yr` — **inside** the band frozen two days earlier.
- `X_obs` moved `+117,930,094,052,150` while the fee also moved (`11,011,733,042,269,290` →
  `10,994,913,434,618,710`) ⇒ the gross-up is **not** separable at this pin pair (M-575 remains the net-level
  statement; nothing here contradicts it).

INFERRED: M-417/M-420's model — *the stETH AM vault's `idle` is `shares × rate`, and a Lido rebase reprices it
by exactly `Δ(floor(shares*pooled//total_shares))`* — survives its own pre-registered falsification test, on a
prediction frozen **before** the event. This is the first out-of-sample test of that model in the record that
was adjudicated inside its event window.

---

## 2. M-577 — OBSERVED: why it sat unadjudicated for 13 ticks — a deposit landed 18 blocks after the rebase

`check` resolves `state()` at the check pin and `rebase_census()` over the whole span, so the test is only valid
if **no vault flow** is inside the span (the prediction is denominated in the pre-state share count).

OBSERVED — the same command at a pin 60 blocks later (`findings/snapshots/s131-20270102T0205Z/prereg-check-26750290.txt`, rc=1):

```
  shares  pre 1775983051750197739  now 1798111827750013993  CHANGED
  idle    pre 2225970955420390693  now 2253863002827023955  delta +27892047406633262
VERDICT FLOW_OR_BROKEN - vault shares changed (1775983051750197739 -> 1798111827750013993); flows and the rebase are mixed, date the transfers before claiming the step.
```

OBSERVED — bisecting `sharesOf(AM)` over `(26,746,657, 26,750,290]` (12 `eth_call`s) localises the **entire**
share change to **one block**:

```
shares 26746657 1775983051750197739 -> 26750290 1798111827750013993 delta 22128775999816254
first changed block: 26750248 shares@hi-1 1775983051750197739 shares@hi 1798111827750013993 delta 22128775999816254
```

⇒ a single deposit at **`26,750,248`** added `+22,128,775,999,816,254` vault shares (**+1.246 %**), **18 blocks
after** the rebase. That block is the **already-recorded S138 flow**, not a new event. Any check pin
≥ `26,750,248` therefore returns `FLOW_OR_BROKEN`, and the only valid adjudication window is
`[26,750,231, 26,750,247]` — 17 blocks wide.

INFERRED: this is why "preregs — not re-run" was harmless-looking and wrong: the event the prereg predicted had
already fired (inside the window), and every head-pinned re-check would have returned `FLOW_OR_BROKEN`, which the
record would have read as "still armed, not yet due". A `FLOW_OR_BROKEN` verdict on a prereg whose due event is
past is a **date-the-flow** instruction, never a "not yet".

---

## 3. M-578 — OBSERVED: the same law at a second, independent event; and the frozen `idle` is frozen because the share count is

`findings/snapshots/s131-20270102T0205Z/second-rebase-and-head-identity.txt`:

```
TokenRebased near 26,757,377: [(26757377, '0x0492f6b2e652cd053b')]
block 26757377 timeElapsed 86400 rate 1.253460973919121368 -> 1.253553641793534679 (0.007392960%, 2.6984%/yr)
 shares@pre 1798032670294883865 shares@post 1798032670294883865 SAME
 model 2253763782046223585 -> 2253930401911905539 step +166619865681954
 idle@pre 2253763782046223585 idle@post 2253930401911905539 delta +166619865681954
 RESIDUAL vs model: 0
HEAD-1 26761453 identity shares*pooled//total_shares = 2253447329580800809 idle = 2253447329580800809 residual 0
 vault shares 1797647307981697514 rate 1.253553641793534679
```

- Second event (`26,757,377`, the one S154/M-565..M-566 measured for AM **exposure**): shares identical across
  it, model step `+166,619,865,681,954` == `idle` delta, **residual 0**, APR `2.6984 %/yr` inside the band. The
  model form was frozen in advance, so this is a second independent confirmation, not a re-fit.
- Head-1 `26,761,453`: identity residual **0** — `idle` is exactly `sharesOf(AM)*pooled//total_shares`.
- `sharesOf(AM)` at head `1,797,647,307,981,697,514` vs `1,798,032,670,294,883,865` at `26,757,378` ⇒
  `−385,362,313,186,351` shares left the vault before `26,759,000`. **That** is why the `idle` column has been
  bit-identical at pins A/B/C/D (M-396): the vault's *numerator* is frozen because its *share count* is frozen.

Model status across three events, all wei-exact (residual 0 each): `26,743,087` (S123/M-437 back-test),
`26,750,230` (this tick, frozen prereg), `26,757,377` (this tick, independent).

---

## 4. Rules added (191-192)

**(191) A pre-registered falsifier is only adjudicable inside its own event window — pin at the event, never at
head.** A frozen pre-state plus a far check pin turns a wei-exact test into `FLOW_OR_BROKEN`, because the
prediction is denominated in the pre-state share count and any later deposit/withdrawal changes that count
(here one deposit at `26,750,248`, 18 blocks after the rebase, moved it 1.246 %). Before choosing the check pin,
bisect the flow-sensitive column (`sharesOf`) to date every share-changing block — one `eth_call` per bisection
step, 12 for a 3,633-block span. Corollary: a prereg reported "not re-run" for N ticks is **unadjudicated**, not
"still armed"; its due event may already have fired (here 3 blocks before the mode).

**(192) "Bit-identical across N pins" is a claim about the whole state, not about the column.** stETH `idle` was
byte-identical at four pins; the cause is that the vault's *share count* was frozen too, and the identity
`idle == sharesOf(AM)*getTotalPooledEther()//getTotalShares()` held to the wei at head. Quote the identity
alongside any frozen column — a frozen numerator can simply be a frozen denominator, and "no flow" must be
measured, not assumed from the column that is being watched.

---

## 5. Status

**NOT PAYABLE. S28 stands.** Nothing here is a vulnerability: it is a prediction test of an out-of-scope
third-party vault's accounting, plus the alarm set. `tx_sent: false`, read-only, inside the 11 in-scope
addresses' state and the four AM vaults' own `idle`/`shares`/`pooled`/`mw`.

Not measured this tick (recorded, never as flat): the second clock (s115..s131); the authority probe
(next due **s133**, 3-tick cadence from s130); the 11 inner `MorphoFlashLoanFuse` actions (vault-internal,
out of scope); B-reachability at historical blocks (S152, two pins, both no).
