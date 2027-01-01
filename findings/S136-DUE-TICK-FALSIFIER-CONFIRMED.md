# S136 — THE DUE TICK: THE FALSIFIER IS CONFIRMED WEI-EXACT, AND THE ONE FLOW IN 3,621 BLOCKS LANDED 18 BLOCKS AFTER THE EVENT

tick s109 · 2027-01-01T00:03:05Z (sandbox clock) · head 26,753,713 (chain ts 2027-01-01T00:02:59Z)
mode `post_window_readonly` · read-only chain access (`eth_call` / `eth_getLogs` / `eth_getBlockByNumber`) · **no tx**
stage: this is the **first tick after the due window closed**, i.e. the tick the whole falsifier chain was built for.

## 0. Why this tick is the due tick

| clock | value |
|---|---|
| wall clock at tick start | `2027-01-01T00:03:05Z` |
| frozen due window (wall clock) | `2026-12-31T12:21:47Z .. 12:23:11Z` |
| frozen due window (blocks) | `DUE_WINDOW [26,750,228, 26,750,277]` |
| head at tick start | `26,753,713` → the window is **3,436..3,485 blocks in the past** |

OBSERVED: the window has closed, so absence would now be evidence of absence (rule 108). There was no absence —
the event is there, and it is inside both windows. Both armed falsifiers were read FIRST (rule 107).

## 1. OBSERVED — the rebase landed inside both frozen windows

```
RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 \
  python3 findings/harness/steth-rebase-prereg.py check 26750278
```

* event: `TokenRebased` at block **26,750,230**, tx **`0xf449026f8e7252377217e70c8329c27b68447dae8a347a3ef1be8e96df3261a8`**
* block timestamp **`2026-12-31T12:21:59Z`** → **inside** the frozen wall-clock window (`12:21:47Z..12:23:11Z`), 12 s after its opening edge
* block number → **inside** the frozen `DUE_WINDOW [26,750,228, 26,750,277]` (3 blocks above the lower edge)
* `timeElapsed = 86,400` (the 30th consecutive 86,400 s report)
* event words: `pre_shares 7,688,526,326,548,957,966,565,208` / `pre_pooled 9,636,598,883,090,160,773,759,225` /
  `post_shares 7,643,827,449,130,844,132,177,995` / `post_pooled 9,581,239,398,857,261,081,664,479`
* rate `1.253373985312944416 → 1.253460973919121368` = **+0.006940355 %** = **2.5332 %/yr**,
  **INSIDE** the pre-registered band `[2.0, 3.5] %` (frozen in `steth-rebase-prereg.json` at s91)
* second clock, wall-clock leg: latency = `12:21:59Z − 12:00:11Z` = **1,308 s**, inside the measured
  latency band `[1296, 1380] s` (S134/M-476). The block-number projection `[26,750,253, 26,750,261]`
  overshot by **23 blocks** (landing 3 blocks below the 7,146-block mode `26,750,233`) — INFERRED: the
  wall-clock latency model was right and the block-number projection is the weaker of the two, because
  `12.0545 s/block` is an average.
* second clock, full census **MEASURED on completion** (backgrounded `-u`, `timeout 400`, polled):
  `30 events / 29 intervals`, `d_report_ts set = [86400]`, `timeElapsed set = [86400]`,
  report time-of-day `['12:00:11Z']` 30/30, latency band `[1296, 1380] s` (**unchanged**), last event
  `block 26,750,230 report 2026-12-31T12:00:11Z latency 1308 s`, block time over span `12.05624 s/block`.
  Raw: `findings/snapshots/s109-20270101T0005Z/oracle-clock.log`.
* **TRAP (harness reading, not a falsification):** that run prints `NEXT block (oracle) = [26757395,
  26757403]` and `OVERLAP with frozen window: NO - independent signal disagrees`. Both lines compare the
  **next** event's projected window against a `DUE_WINDOW` that was frozen for the **previous** event, so
  `NO` is arithmetic, not evidence. The overlap that matters was measured directly on this event: block
  `26,750,230` ∈ `[26,750,228, 26,750,277]` and ts `12:21:59Z` ∈ `[12:21:47Z, 12:23:11Z]`. A harness line
  that names a window without naming **which event it belongs to** will read as a contradiction once the
  event has passed — rule 133 family.

## 2. OBSERVED — BOTH armed falsifiers hit confound (ii), and it was the SAME single flow

```
# committed prereg (pre_pin 26,746,657) @ 26,750,278
  shares  pre 1775983051750197739  now 1798111827750013993  CHANGED
  TokenRebased in (26746657, 26750278]: 1   block 26750230
  VERDICT FLOW_OR_BROKEN - vault shares changed ...                       rc=1

# hedge prereg (pre_pin 26,748,445) @ 26,750,278   (PREREG_FILE override)
  shares  pre 1775983051750197739  now 1798111827750013993  CHANGED
  VERDICT FLOW_OR_BROKEN - vault shares changed ...                       rc=1
```

Neither prereg was re-recorded (rule 98). Per M-478 a flow-caused `FLOW_OR_BROKEN` is **not** a finding,
so this is a verdict about the instrument, not about the chain — and it triggered the pre-registered
fallback (iii).

## 3. OBSERVED — the flow census: one flow in 3,621 blocks, 18 blocks AFTER the rebase

```
RPC=https://eth.drpc.org python3 findings/harness/vault-flow-nologs.py span 26746657 26748445   # 0 changes
RPC=https://eth.drpc.org python3 findings/harness/vault-flow-nologs.py span 26748445 26750278   # 1 change
```

* `[26,746,657, 26,748,445]` (1,788 blocks): **0** share-change blocks
* `[26,748,445, 26,750,278]` (1,833 blocks): **1** share-change block
  * **26,750,248** — `d_shares +22,128,775,999,816,254` (`1,775,983,051,750,197,739 → 1,798,111,827,750,013,993`),
    `d_balance +27,737,557,116,367,761` → an **inflow** (stETH into the AM vault), 18 blocks **after** the rebase
* ⇒ the committed prereg's whole 3,621-block span carries **exactly one** flow, and it is the one that
  killed both preregs. `P(a flow in the span) = 0.69` (M-478) materialised, and it materialised in the
  worst possible place: the 18-block tail between the event and the earliest pin that still saw it.
* the pre-state is corroborated independently of logs: `idle` was **bit-identical**
  `2,225,970,955,420,390,693` at 26,746,657 and at 26,750,229 (3,572 blocks) with `shares` bit-identical —
  the third flat epoch observed, consistent with rule 97 (flat `idle` is bounded by the rebase period).

## 4. OBSERVED — the verdict, at two exposure spans

**(a) window-local re-pin (pre-registered fallback iii), 18-block exposure, rc=0**

```
PREREG_FILE=findings/harness/steth-rebase-prereg-s109window.json \
  python3 findings/harness/steth-rebase-prereg.py record 26750229   # frozen, hash 0xbae8eb6f98ec89dc..
  ... check 26750247
  shares  pre 1775983051750197739  now 1775983051750197739  SAME
  idle    pre 2225970955420390693  now 2226125445710656194  delta +154490290265501
  identity residual now 0        fee SAME 10994913434618710
  model step at block 26750230 on the FROZEN share count 1775983051750197739:
    2225970955420390693 -> 2226125445710656194 = +154490290265501
  VERDICT CONFIRMED - idle stepped +154490290265501 == the model step to the wei (residual 0).
  X_obs moved +156207781298694 (fee unchanged)
```

**(b) 1-block exposure — the rebase block boundary itself, rc=0** (throwaway prereg, deleted)

```
  shares SAME   idle +154490290265501 == model step   residual 0   fee SAME
  VERDICT CONFIRMED - idle = shares*rate holds across a block-dated rebase.
```

OBSERVED: `idle_pin − idle_pre = +154,490,290,265,501` equals
`floor(s·post_pooled//post_shares) − floor(s·pre_pooled//pre_shares)` **to the wei**, on the frozen share
count `1,775,983,051,750,197,739`, with `identity_residual = 0` (`balance == shares·pooled//shares`) at
**every** pin used this tick. `X_obs = ceil(idle/(1−fee))` moved `+156,207,781,298,694`, which is exactly
`154,490,290,265,501 / (1 − 0.010994913434618710)` — the ceiling moved only because `idle` did.

## 5. OBSERVED — the fee moved TWICE (first move in 21 ticks), dated by bisection

| block | UTC | fee | Δ |
|---|---|---|---|
| 26,748,818 | 2026-12-31T07:37:11Z | `11,011,733,042,269,290 → 11,349,796,244,354,000` | +3.0696 % |
| 26,749,414 | 2026-12-31T09:37:23Z | `11,349,796,244,354,000 → 10,994,913,434,618,710` | −3.1267 % |

The fee had been flat at `11,011,733,042,269,290` for 20 consecutive ticks (s89..s108); it is now
**0.927177 %** (`9,271,774,321,361,920`). A single-change bisect on this range is **invalid** (two moves,
opposite signs, non-monotone) — the scan-then-bisect in the census above is the correct instrument.

## 6. OBSERVED — per-lane row at head−1 (`26,753,712`), post-rebase and post-fee-move baseline

```
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26753712
```

| lane | idle | mw | X_obs | residual | next failure | mode |
|---|---|---|---|---|---|---|
| stETH | `2,253,863,002,827,023,955` | `31,429,136,138,747,930,919` | `2,274,955,880,340,597,205` | **0** | `BALANCE_EXCEEDED` | liquidity-bound |
| weETH | `0` | `0` | `0` | 0 | — | empty |
| USDC | `11,269,419,830` | `90,594,838,412` | `11,269,424,081` | `−105,461,118` | `ERC20: transfer amount exceeds balance` | **WALL-CLOSED** (unchanged from s108/M-479) |
| USDT | `11,116,675,375` | `17,204,709,909` | `17,204,709,909` | `+5,983,998,631` | — | mw-payable |

`NAV == mw` on all four lanes; `f*` stETH `92.828747 %` vs live `0.927177 %` → distance **91.901569 pp**,
`bound < mw` (liquidity binds, not the fee). USDC stayed wall-closed — no flip back, so nothing to date
(rule 135 not triggered this tick).

## 7. INFERRED / HYPOTHESIS / UNKNOWN

* **INFERRED (M-480):** `idle = shares × rate` is **CONFIRMED** across a block-dated rebase, wei-exact, at
  two independent exposure spans. The S117 §2 falsifier is resolved in the affirmative; there is **no
  unnamed fourth writer** on the stETH AM vault's balance. The flat-idle tripwire (rule 97) never fired.
* **INFERRED (M-481):** the payability conclusion is unchanged and now rests on a measured rebase rather
  than a model: a rebase raises `idle` **and** the ceiling `X_obs` and every claim pro-rata
  (`+154,490,290,265,501` idle vs `+156,207,781,298,694` ceiling, both from the same step), so it is not
  extractable. **NOT PAYABLE; S28 stands.**
* **INFERRED (M-482, method):** the hazard that actually materialised was **not** "a flow somewhere in a
  3,576-block span" but "a flow in the 18-block tail between the event block and the check pin". A
  rebase falsifier never needs a long span: the identity `balance == shares·pooled//shares` is checkable at
  **any** block, and the event carries its own `pre/post pooled` — so the exposure can be cut to **one
  block** (`pre = B−1`, `post = B`), where `P(flow) ≈ 0.03 %`. The long span existed only because the pin
  had to be recorded before the event block was known; the *evaluation* does not have to inherit that span.
  Rule 136 below.
* **HYPOTHESIS:** the 26,750,248 inflow is an ordinary AM deposit (share count up, balance up at the
  post-rebase rate, identity residual 0). Not investigated further this tick — it is not on the verdict path
  and the identity held on both sides of it.
* **UNKNOWN:** the identity of the 26,750,248 depositor and whether it is an IPOR `provide` or a direct
  stETH transfer into the vault. Not needed for the verdict.

## 8. Method rules added (binding, extends the set to 136)

* **(136) A falsifier's evaluation span is a choice, not an inheritance.** Record the prediction as far
  ahead as you like, but evaluate at the **event block boundary** (`B−1 → B`) whenever the event is
  block-dated: the identity is per-block, so a 3,576-block span adds exposure without adding evidence.
  The s109 read printed `FLOW_OR_BROKEN` twice on spans that were clean right up to `B+17`, and `CONFIRMED`
  at `B−1 → B` — the same chain, the same arithmetic, three different verdicts, decided only by span.

## 9. Reproduce from clean state

```bash
python3 -m pip install pycryptodome
cd nyx-lab
# 1. the event exists, inside both frozen windows
RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 \
  python3 findings/harness/steth-rebase-prereg.py check 26750278            # FLOW_OR_BROKEN (confound ii)
# 2. the flow, block-exactly, log-free
RPC=https://eth.drpc.org python3 findings/harness/vault-flow-nologs.py span 26748445 26750278   # 26,750,248
# 3. the verdict, 1-block exposure (throwaway prereg; committed files untouched)
W=/tmp/p.json; rm -f $W
PREREG_FILE=$W RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 \
  python3 findings/harness/steth-rebase-prereg.py record 26750229
PREREG_FILE=$W RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 \
  python3 findings/harness/steth-rebase-prereg.py check 26750230            # CONFIRMED, residual 0
# 4. the lane baseline after the fee moves
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26753712
```

Verdict: **NOT PAYABLE; S28 stands.** The last open hypothesis on the stETH AM leg is closed in the
affirmative, and it closes against exploitability.
