# S134 — A `getLogs`-free rebase detector, validated block-exact; and a plausible-looking getter that is frozen (M-473..M-476)

Tick **s107**, 2026-12-31T06:02Z..06:16Z (sandbox clock). Stage `post_window_readonly`
(grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md` stands).
Read-only: `eth_call` / `eth_getLogs` / `eth_blockNumber` / `eth_getBlockByNumber` only.
No fork, no tx, no gate.

## 0. Why this tick measured the instrument's dependency, not the event

Both armed falsifiers ran FIRST (rule 107) and both read **FLAT_CONSISTENT** — the 20th flat
read, and the correct one: tick start was **06:02:31Z**, the due window is
**2026-12-31T12:21:47Z .. 12:23:11Z**, 1,881..1,930 blocks away.

Both falsifiers obtain their `TokenRebased` from `eth_getLogs`. That is the **only** call in the
chain that is not redundant: drpc refuses log ranges (rule 82), so every tick routes logs to
`rpc.mevblocker.io`, and this tick's cross-provider pin caught mevblocker **timing out** on a
plain block read:

```
NYX_RPCS=https://eth.drpc.org,https://rpc.mevblocker.io,https://ethereum-rpc.publicnode.com \
  python3 findings/harness/multi-rpc-pin.py 26748356
  pin=0x19825c4  providers_ok=2/3
    https://eth.drpc.org                    ok  f05aa686b1a3ed64
    https://rpc.mevblocker.io               FAIL The read operation timed out
    https://ethereum-rpc.publicnode.com     ok  f05aa686b1a3ed64
  cross-provider byte-equality: PASS
```

So the due-tick verdict has a single point of failure: if mevblocker is unavailable at
26,750,2xx, the most important read of the engagement comes back **UNMEASURED** — and rule 102
forbids reading that as flat. A detector that needs no log call removes that dependency. This
tick built and calibrated one.

## 1. M-473 — OBSERVED: `Lido.getBeaconStat().beaconBalance` is a rebase detector with no log call, and it is block-exact

`getBeaconStat()` → `(depositedValidators, beaconValidators, beaconBalance)`; `beaconBalance` is
written only by the oracle report, so it changes between two pins **iff** a report landed.
New harness `findings/harness/rebase-detect-nologs.py` (binary-searches the first changed block).

```
RPC=https://eth.drpc.org python3 findings/harness/rebase-detect-nologs.py selftest
```
raw: `findings/snapshots/s107-20261231T0602Z/nologs-selftest.txt` (rc=0, `SELFTEST PASS`)

```
== control 1: positive span, must find the independently dated event 26,743,087
  26743000: deposited=505049 beaconValidators=505049 beaconBalance=9611325494689892000000000
  26743200: deposited=505052 beaconValidators=505052 beaconBalance=9611910328826813000000000
  d_beaconBalance = +584834136921000000000   d_validators = +3
  first changed block = 26743087  (beaconBalance ...892000000000 -> ...813000000000, +584834136921000000000)
VERDICT REBASE_DETECTED at 26743087 - beaconBalance stepped; no eth_getLogs used
  expected 26743087, got 26743087 -> PASS

== control 2: negative span (flow only), must stay silent
  26744000 .. 26745000  d_beaconBalance = +0   d_validators = +0
VERDICT NO_REBASE - beaconBalance bit-identical across the span
  expected NO_REBASE, got None -> PASS

== control 3: block-exactness around the event
  26743086: deposited=505049 beaconValidators=505049 beaconBalance=9611325494689892000000000
  26743087: deposited=505049 beaconValidators=505049 beaconBalance=9611910328826813000000000
  26743088: deposited=505049 beaconValidators=505049 beaconBalance=9611910328826813000000000
  26743089: deposited=505052 beaconValidators=505052 beaconBalance=9611910328826813000000000
```

OBSERVED, three independent facts in that transcript:

1. **positive control** — the bisect lands on **26,743,087**, the block S117/S133 dated from
   `TokenRebased` (tx `0x0ddc621a…1d206ba`), i.e. the log-free path reproduces the log path's
   block exactly, not merely "some block in the span".
2. **negative control** — the flow span `[26,744,000, 26,745,000]` (contains the 26,744,308
   inflow and the 26,744,468 outflow of S118/M-422) is **bit-identical** in `beaconBalance`, so
   value movement is not mistaken for a report (the same negative control S132/M-468 used).
3. **confound separated** — at 26,743,089 a **deposit** moves both validator counters
   (+3) and leaves `beaconBalance` **unchanged**: a deposit is not a rebase, and the detector
   keys on the balance, not the counters.

## 2. M-474 — OBSERVED: `LegacyOracle.getLastCompletedReportDelta()` is the wrong getter — it is frozen

The natural-looking detector is `getLastCompletedReportDelta()` on the legacy oracle
`0x442af784a788a5bd6f42a01ebe9f287a871243fb` → `(postTotalPooledEther, preTotalPooledEther, timeElapsed)`.
It is **identical at every pin tested**, including across the known event:

```
pin 26743000 = (9712033027760740633827249, 9750705483524764079948551, 86400)
pin 26743200 = (9712033027760740633827249, 9750705483524764079948551, 86400)   <- across 26,743,087
pin 26744000 = ... identical ...        pin 26745000 = ... identical ...
pin 26748356 = ... identical ...
pin 26600000 = ... identical ...        pin 26700000 = ... identical ...       <- 148k blocks
```

INFERRED: this field is stale (not rewritten per report in this era), so a detector built on it
would answer `NO_REBASE` on a real rebase — a **false negative on exactly the read that matters**.
Recorded as a trap, not used. Note the shape of the trap: the getter exists, returns well-formed
plausible numbers (`timeElapsed` 86400, post < pre), and is *silent* — the failure mode is
invisible without the positive control of §1.

## 3. M-475 — OBSERVED: the pins are provider-independent; and publicnode does not serve archive

The falsifier's own quantity, read at the pin block from two independent providers:

```
# stETH.balanceOf(0xb8a4…715e) at block 0x19825c4 = 26,748,356
https://eth.drpc.org                 0x…1ee43cca4e2b5525  = 2225970955420390693
https://ethereum-rpc.publicnode.com  0x…1ee43cca4e2b5525  = 2225970955420390693
# getBeaconStat() at 0x19825c4 and at head 0x19825d5, both providers
drpc / publicnode  -> byte-identical words (beaconBalance 0x7f366b3f8a0788bd52200, validators 0x7b4de)
```

So the flat read is not one provider's opinion. Limit, measured: publicnode answers **only the
recent window** — the same call at 26,743,086 returned
`Archive requests require a personal token`. Cross-provider redundancy therefore exists for
"is there a rebase near head" but not for historical pins; historical reproducibility still
depends on drpc (calls) and mevblocker (logs).

## 4. The rest of the tick (all green, all identical to s99..s106)

Both armed falsifiers — neither prereg re-recorded (rule 98):

```
RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check
  shares pre 1775983051750197739 SAME | idle 2225970955420390693 SAME (delta +0) | fee SAME
  identity residual 0 | TokenRebased in (26746657, 26748347]: 0
  VERDICT FLAT_CONSISTENT - due block 26750233, window [26750228, 26750277], 1881..1930 blocks away
RPC=https://eth.drpc.org python3 findings/harness/freeze-margin-rebase-step.py check
  pin 26747262 -> 26748352 | TokenRebased: 0 | buckets bit-identical: True | identity_resid 0
  VERDICT FLAT_CONSISTENT
```

Alarm set (`findings/harness/standing-watch.sh s107`, rc=0 on all five sub-scripts):

```
WATCH 0x19825c5 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025631646988380073 AM=31.420263853045504536 LP=30.374125240657970405 coverage=1.035286x
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0 LP=0.486320372188819783 coverage=1.000000x
USDC  supply=70196.480104 float=2750.208094 AM=90586.318337 LP=92627.886950 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17203.954767 LP=17056.591827 surplus=898.585890 coverage=1.052683x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors
WIRING GREEN - every pointer matches the S2/S20 baseline
```

`PARAM 0x19825c5 | keys=75 drift=0 new=0` (withdrawManager fee `11011733042269290`, the **19th**
identical read, `idle` bit-identical `2,225,970,955,420,390,693` ⇒ no re-bisect).

`fee-edge-threshold` at 26,748,356: `f* 929154924720795883` (92.915492 %), live fee 1.101173 %,
distance **91.814319 pp**, `bound < mw` at the live fee.

Per-lane row at 26,748,356 (`fee-edge-four-pool.py 26748356`), per-lane lines:

```
stETH  idle=2225970955420390693 mw=31420263817177463002  X_obs=2250755676068630790  residual=0  [next: BALANCE_EXCEEDED]
USDC   idle=11268535883        mw=90586317992            X_obs=90586317992          [mw-payable]
USDT   idle=11111648450        mw=17203954702            X_obs=17203954702          [mw-payable]
weETH  idle=0                  mw=0                       X_obs=0                    [mw=0]
```

Second clock (`timeout 400`, backgrounded with `-u`, polled — completed, rc=0):
30 events, `d_report_ts` {86400}, `12:00:11Z` 30/30, latency `[1296, 1380]`,
next block window **`[26750253, 26750261]` inside the frozen `DUE_WINDOW [26750228, 26750277]`**,
overlap YES, **1,869..1,918 blocks from head 26,748,359**, 12.05450 s/block.

Authority probe **due at s107 and run** (`withdraw-manager-authority.py`, block 26,748,351):
`diff` against the s104 snapshot is **empty except the block number** ⇒ role 902 membership
unchanged (sole member the EOA `0x6d3b…e6e6`, grant delay 0), 9 of 28 PUSH4 selectors gated,
`isTargetClosed=0`, all delays 0, `canCall` `[1,0]` for that EOA and `[0,0]` for every other
candidate **and for the `0x…DeaDBeef` control** ⇒ **no membership change, crawler not run**.
Next due **s110**.

## 5. Verdict

**NOT PAYABLE. S28 stands.** No value discrepancy, no unauthorised authority, no reachable
freeze, no open hypothesis. What this tick bought is insurance on the 12:2xZ read: the rebase
can now be dated **block-exactly without `eth_getLogs`**, on a detector that is proven to fire
on a known event and to stay silent on a flow span and on a deposit.

Method rules added:
**(132)** *a falsifier inherits its dependency's failure modes — enumerate which of its inputs
comes from a provider that can be down, and build the log-free path before the due block, not
after;* **(133)** *a getter that returns plausible, well-formed and unchanged values across a
known event is a trap, not a control — a detector needs a positive control that moves, and the
stale field is indistinguishable from a quiet chain until you run one.*

Raw: `findings/snapshots/s107-20261231T0602Z/`
(`falsifier1.txt`, `falsifier2.txt`, `authority.txt`, `watch-s107-*`, `param.txt`, `fee.txt`,
`fedge.txt`, `four-pool.txt`, `second-clock.txt`, `multirpc.txt`, `idle-two-provider.txt`,
`nologs-selftest.txt`, `nologs-spans.txt`, `nologs-recent-crossprovider.txt`,
`nologs-second-provider.txt`)
