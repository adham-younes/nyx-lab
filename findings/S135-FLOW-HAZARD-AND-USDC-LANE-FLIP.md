# S135 — the armed falsifier's exposure span is not flow-free by construction (measured), and the USDC lane flipped again (dated)

Tick **s108**, 2026-12-31T06:22Z..06:55Z (sandbox clock). Stage `post_window_readonly`
(grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md` stands).
Read-only: `eth_call` / `eth_getLogs` / `eth_blockNumber` / `eth_getBlockByNumber` only.
No fork, no tx, no gate.

## 0. Order of work (rule 107) and what the alarm set turned up

Both armed falsifiers ran FIRST and both read **FLAT_CONSISTENT** — the 21st flat read, and the
correct one: tick start **06:22:06Z**, due window **2026-12-31T12:21:47Z..12:23:11Z**,
**1,783..1,832 blocks** away. Neither prereg was re-recorded (rule 98).

The per-lane alarm row then broke the baseline it has held since s99: the **USDC lane changed
failure mode** (§3). That is the tick's live datum. The rest of the budget went to a risk that
the two instrument calibrations of s105..s107 did **not** cover — the falsifier's exposure span
(§1, §2).

## 1. M-477 — OBSERVED: the stETH AM vault's flow census, block-exact and log-free

The prereg falsifier requires `shares SAME` across the **whole** span `(pre_pin, pin]`; any vault
deposit or withdrawal in that span returns `FLOW_OR_BROKEN` regardless of whether `idle = shares*rate`
holds. `sharesOf(AM_VAULT)` moves **iff** stETH enters or leaves the vault, and it does **not** move
on a rebase (a rebase moves `balanceOf`). New harness `findings/harness/vault-flow-nologs.py`
(`eth_call` only, coarse scan + bisect to the block), so the census survives the log-provider outage
S134/M-473 removed from the rebase date.

```
RPC=https://eth.drpc.org python3 findings/harness/vault-flow-nologs.py selftest
RPC=https://eth.drpc.org python3 findings/harness/vault-flow-nologs.py span 26700000 26748445 --step 100
```
raw: `findings/snapshots/s108-20261231T0622Z/{flow-nologs-selftest.txt,flow-census-26700000.txt}`
(`SELFTEST PASS`, rc=0)

Selftest, three controls:

1. **positive** — the known flow pair of S118/M-422 inside `[26,744,000, 26,745,000]` is located
   block-exactly at **26,744,303** (`d_shares +35,283,631,435,281`, `d_balance +44,223,585,748,351`)
   and **26,744,468** (`d_shares −20,471,932,337,377,984`, `d_balance −25,658,987,420,756,387`);
2. **negative** — `[26,743,000, 26,743,200]`, which contains the rebase at 26,743,087, shows
   **0** share changes while the balance steps ⇒ the confound is separated: a rebase is not a flow;
3. **block-exactness** — each located block has a non-zero balance delta, i.e. the share move is a
   real stETH transfer and not a neighbour artefact.

Census over `[26,700,000, 26,748,445]` — **48,445 blocks ≈ 6.52 days** at the measured 12.05450 s/block:

| # | block | d_shares | d_balance (wei) |
|---|---|---|---|
| 1 | 26,700,222 | −3,957,661,064,576,730 | −4,958,565,151,837,825 |
| 2 | 26,705,737 | +2,020,503,628,179,731 | +2,531,494,919,948,485 |
| 3 | 26,707,361 | −1,591,846,902,654,814 | −1,994,553,075,157,281 |
| 4 | 26,712,097 | +83,857,620,678,421,119 | +105,071,960,702,107,185 |
| 5 | 26,712,226 | −83,181,102,041,053,479 | −104,224,296,064,061,625 |
| 6 | 26,714,560 | −655,262,752,742,720 | −821,082,514,533,063 |
| 7 | 26,720,706 | +1,285,467,235,167 | +1,610,765,552,266 |
| 8 | 26,729,954 | +802,081,716,645,900,706 | +1,005,178,214,101,420,453 |
| 9 | 26,730,004 | −800,885,300,359,231,932 | −1,003,678,851,179,417,214 |
| 10 | 26,733,439 | −12,196,281,028,617,808 | −15,284,522,422,841,016 |
| 11 | 26,734,869 | +79,794,976,193,641 | +99,999,999,999,999 |
| 12 | 26,735,679 | +24,806,116,954,257,206,209 | +31,087,316,692,794,311,308 |
| 13 | 26,735,710 | −24,794,141,214,142,553,185 | −31,072,308,554,831,351,060 |
| 14 | 26,735,961 | −745,381,453,513,286 | −934,182,649,592,582 |
| 15 | 26,744,303 | +35,283,631,435,281 | +44,223,585,748,351 |
| 16 | 26,744,468 | −20,471,932,337,377,984 | −25,658,987,420,756,387 |

`shares(26,700,000) = 1,799,615,874,547,947,823` → `shares(26,748,445) = 1,775,983,051,750,197,739`.

Three cross-checks, all OBSERVED:

* **against S92/M-327** (log-based census, `[26,683,472, 26,733,472]`, 17 log lines): every event
  in the overlap appears here at the same block, and S92's two log lines at 26,712,226 (dust in +
  large out) collapse to the single share-change block #5 — the call-based and log-based censuses
  agree block-for-block.
* **against M-413** (s89): the 26,744,303 inflow `+44,223,585,748,352` reproduces as
  `d_balance +44,223,585,748,351` (1 wei = the difference between a Transfer amount and a
  balance difference across a block); **26,744,303 is the vault block**, and the `26,744,308`
  quoted in S134's negative-control description is a transcription, not a measurement.
* **against the frozen prereg**: `shares` is bit-identical at `pre_pin` 26,746,657 and at head,
  so the exposure span is flow-free **so far** — the last vault flow is **26,744,468**, i.e. the
  current flow-free run is **3,977 blocks (~13.3 h)**.

Rate: **16 events / 48,445 blocks = 0.3303 per 1,000 blocks**, i.e. **1 vault flow per ~3,028
blocks**. Inter-event gaps (15 observed + the censored current run): 31, 50, 129, 165, 251, 810,
1,430, 1,624, 2,334, 3,435, 3,977\*, 4,736, 5,515, 6,146, 8,342, 9,248 — median 1,624, max 9,248.
A 1,800-block flow-free run is common but not guaranteed.

## 2. M-478 — INFERRED: the due-tick verdict has a ~44 % chance of degrading to `FLOW_OR_BROKEN` for a reason unrelated to the model

The prereg is a **frozen pin at 26,746,657** evaluated at the due block, so its exposure span is
**3,576 blocks**, not 50. At the measured rate that is `E = 1.181` flows ⇒
`P(at least one) = 1 − e^−1.181 = 0.693`. The `CONFIRMED`/`FALSIFIED` branches then become
**unreachable** and the harness prints `FLOW_OR_BROKEN` — a true statement about flows and a false
alarm about `idle = shares*rate`.

Hazard table (Poisson, rate 0.3303 / 1,000 blocks; INFERRED from M-477, not fitted to the event):

| span | blocks | E flows | P(≥1 flow) |
|---|---|---|---|
| committed prereg `26,746,657 → 26,750,233` | 3,576 | 1.181 | **0.693** |
| s108 hedge `26,748,445 → 26,750,233` | 1,788 | 0.591 | 0.446 |
| now → window start `26,748,445 → 26,750,228` | 1,783 | 0.589 | 0.445 |
| window-local `26,750,228 → 26,750,277` | 49 | 0.016 | 0.016 |

**Mitigation, pre-registered NOW (before the event, so it cannot be fitted):**

1. A **hedge pin** was recorded at 26,748,445 (`findings/harness/steth-rebase-prereg-s108hedge.json`,
   `PREREG_FILE` override, rc=0). The **committed** prereg was NOT touched (rule 98). Both pins
   carry the identical frozen share count `1,775,983,051,750,197,739` and bit-identical `idle`.
2. At the due tick, **report the verdict of whichever prereg has a flow-free span, and name which**:
   committed first (it is the pre-registered one), hedge second. If **both** spans contain a flow,
   re-pin at the last flow-free block **at or before** `DUE_WINDOW` start (`vault-flow-nologs.py span`
   answers this in one command) and evaluate across the ~50-block window only — `P(confound) ≈ 1.6 %`.
3. A `FLOW_OR_BROKEN` from a **flow** is not a finding; a residual ≠ 0 from the **prereg** at a
   flow-free span still is (rules 130/131, S133/M-471..M-472). The two must be reported separately.
4. Two preregs do not create a fitting advantage (both test the same prediction and both must be
   reported whatever they say); recording either one **after** the rebase would, which is why the
   hedge is committed six hours early.

## 3. M-479 — OBSERVED: the USDC lane's failure mode flipped at 26,748,387, twelve minutes before this tick

Per-lane row (`fee-edge-four-pool.py`), USDC lane only:

```
pin 26,748,356  idle=11268535883  mw=90586317992   X_obs=90586317992   [mw-payable]
pin 26,748,457  idle=11268586860  mw=90590163472   X_obs=26665019414   [next fails: eth_call:
                {'code': 3, 'message': 'execution reverted: ERC20: transfer amount exceeds balance'}]
                model ceil(idle/(1-fee)) = 11394055154, residual +15270964260, implied fee 57.740189 %
```

Reproduced twice at each pin (deterministic, `usdc-repro.txt`), so this is state, not RPC noise.
The flip is dated by bisecting the **pin** on a fixed amount:

```
withdraw(30,000.000000 USDC) from the treasury: payable at 26,748,386, reverts at 26,748,387
=> FLIP BLOCK 26,748,387  (ts 2026-12-31T06:10:11Z)
```

The same flip reproduces on the **committed** harness, not only on the ad-hoc bisect:

```
RPC=https://eth.drpc.org python3 findings/harness/usdc-wall-flip-bisect.py 26748300 26748460
lo 26748300: idle=11268535883 maxWithdraw=90586337303 pay=True
hi 26748460: idle=11268586860 maxWithdraw=90590162438 pay=False ... 'ERC20: transfer amount exceeds balan'
FLIP: last block with pay=True = 26748386; first block with pay=False = 26748387
      at 26748387: idle=11268586860 maxWithdraw=90590187611 bound=n/a
      idle move across the flip = 50977 wei
```

(the 50,977-wei idle move is exactly `11,268,586,860 − 11,268,535,883`, i.e. the flip is not an
idle jump — the vault's idle barely moves while its payout capacity falls by 64,000 USDC.)

Block 26,748,387 (298 txs) contains **exactly one** transaction touching the USDC vault or the IPOR
treasury:

```
0x9ee7ebb919ca161e03d263f546a373fae3a07727479bd81d1586b81caf451c56
  from 0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6   (the ops EOA; sole role-902 member)
  to   0x43ee0243ea8cf02f7087d8b16c8d2007cc9c7ca2   (the USDC Fusion PlasmaVault)
  sel  0xbaae8abf = execute((address,bytes)[])      nonce 27,220
```

INFERRED: this is the **third** instance of the mechanism already recorded as M-362 (flip at
26,739,308) and M-415 (flip at 26,742,181) — the ops EOA reallocating the third-party PlasmaVault's
USDC between markets, after which a withdrawal above the vault's remaining idle reverts at the
**token** layer (`ERC20: transfer amount exceeds balance`) instead of IPOR's own accounting guard
(`BALANCE_EXCEEDED`). Same signature, same actor, same selector, same failure string; the wall-closed
window measured at s88 was 1,079 blocks (~3.6 h).

OBSERVED detail that differs from the s88 wall-closed mode: the wall now sits at
`X_obs − idle = 26,665,019,414 − 11,268,586,860 = 15,396,432,554` (15,396.432554 USDC), whereas s88
recorded `X_obs = idle + 1,485` (1,485 wei). So the vault can source ~15,396 USDC from a market
before it hits the token limit; M-362's inner `0x11802451 15,394,044,500` call is within 2,388 wei
of that figure — corroborating M-357's "the binding term is one market's token balance" with a
second, independent number. Mechanism of the residual 2,388 wei **UNKNOWN** (third-party vault
internals, out of scope).

Not a value discrepancy and not a payability change: stETH/USDT/weETH lanes unchanged, IPOR's own
surplus identical to the wei (`708.639481` / `898.585890`), coverage identical
(`1.035286x / 1.000000x / 1.007650x / 1.052683x`), pause partition identical (24/52 of 76),
wiring GREEN. Recorded as a **recurrence of a closed mechanism**, not as a new finding.

## 4. The rest of the tick (all green, all identical to s99..s107 unless stated)

```
RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check
  shares SAME 1775983051750197739 | idle SAME 2225970955420390693 (delta +0) | rate SAME
  identity residual 0 | fee SAME | X_obs model delta 0 | TokenRebased in (26746657, 26748445]: 0
  VERDICT FLAT_CONSISTENT - due block 26750233, window [26750228, 26750277], 1783..1832 blocks away
RPC=https://eth.drpc.org python3 findings/harness/freeze-margin-rebase-step.py check
  pin 26747262 -> 26748446 | TokenRebased: 0 | buckets bit-identical: True | identity_resid 0
  VERDICT FLAT_CONSISTENT
```

Alarm set (`standing-watch.sh s108`, rc=0 on all five sub-scripts):

```
WATCH 0x1982629 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025631646988380073 AM=31.420260266241351107 LP=30.374121653853816993 coverage=1.035286x
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x
USDC  supply=70196.480104 float=2750.208094 AM=90590.164162 LP=92631.732775 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17203.948220 LP=17056.585280 surplus=898.585890 coverage=1.052683x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors
WIRING GREEN - every pointer matches the S2/S20 baseline
```

USDC AM/LP both moved **+3.845825** (90,586.318337→90,590.164162 / 92,627.886950→92,631.732775),
i.e. **both legs together**: surplus and coverage are unchanged to the wei, so this is out-of-scope
vault NAV accrual (the S61 attribution), not an IPOR leg imbalance.

`PARAM 0x1982629 | keys=75 drift=0 new=0`; fee `11,011,733,042,269,290` (**20th** identical read)
with `idle` bit-identical `2,225,970,955,420,390,693` ⇒ no re-bisect; `f* 929,154,916,633,421,418`
(92.915492 %), live 1.101173 % = **91.814318 pp** below, `bound < mw` at the live fee.

Per-lane at 26,748,457: stETH liquidity-bound `X_obs 2,250,755,676,068,630,790` residual 0, next
`BALANCE_EXCEEDED`; USDT `X_obs = mw = 17,203,948,089` [mw-payable]; weETH 0/0/0; USDC per §3.

Second clock (`timeout 400`, backgrounded with `-u`, polled; **MEASURED on completion**, rc=0):
30 events, `d_report_ts` {86400}, `12:00:11Z` 30/30, latency `[1296, 1380]`, next window
**`[26750253, 26750261]` inside the frozen `DUE_WINDOW [26750228, 26750277]`**, overlap YES,
**1,780..1,829 blocks** from head 26,748,448, 12.05450 s/block.

Authority probe **not due** (s107 ran it; next due **s110**).

## 5. Verdict

**NOT PAYABLE. S28 stands.** No value discrepancy, no unauthorised authority, no reachable freeze.
What this tick bought: (a) the falsifier's exposure span is now a **measured** quantity with a
pre-registered mitigation instead of an assumption, and (b) the USDC lane's third operator-caused
flip is dated to the block and to the transaction.

Method rules added:
**(134)** *a pre-registered falsifier inherits a confound from its exposure span, not only from its
arithmetic — measure how often the span's own precondition (here `shares SAME`) is violated per
block, and pre-register a shorter pin before the event, because a pin recorded after the event is a
fitted prediction;* **(135)** *a recurring mode flip that has a known actor and a known selector is
a recurrence, not a finding — date it, name the mechanism, and check that the invariant legs
(surplus, coverage, pause partition, wiring) are unchanged before deciding it is news.*

Raw: `findings/snapshots/s108-20261231T0622Z/`
(`falsifier1.txt`, `falsifier2.txt`, `flow-nologs-selftest.txt`, `flow-census-26700000.txt`,
`hedge-record.txt`, `watch-s108-SUMMARY.txt`, `param.txt`, `fee.txt`, `fedge.txt`, `four-pool.txt`,
`usdc-repro.txt`, `usdc-balances.txt` (+ the ad-hoc `usdc-probe.py` that produced it), `usdc-flip.txt`,
`usdc-flip-existing-harness.txt`, `blk-26748387-txs.txt`,
`second-clock.txt`)
