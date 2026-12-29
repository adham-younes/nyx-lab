# S89 — s62 watch: green, vault frozen for a 1,987-block continuous span, wall re-pinned, next refill cycle predicted (M-315..M-317)

Tick s62 (2026-12-29T03:0xZ) · stage `post_window_readonly` · **READ-ONLY**

Methods used, all read-only: `eth_call`, `eth_getLogs`, `eth_getCode`, `eth_getStorageAt`,
`eth_getBlockByNumber`. No transaction was sent, no fork was started, no gate op was performed,
no grant was issued or touched (the grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; renewal is
`findings/RENEWAL-REQUEST.md`, operator-held).

Head pins used: **26,733,167** (`0x197ea6f`, watch) and **26,733,168** (`0x197ea70`, flow/wall),
chain ts `1798513391`. RPC `https://eth.drpc.org`; cross-checked on `https://ethereum-rpc.publicnode.com`.

Exact commands:

```
python3 -m pip install pycryptodome                  # fresh sandbox: Crypto absent, see s60 rule 23
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s62
python3 findings/harness/steth-vault-idle-flow.py 86      # since the s61 pin
python3 findings/harness/steth-vault-idle-flow.py 600     # ~2 h
NYX_RPCS="https://ethereum-rpc.publicnode.com,https://eth.drpc.org,https://rpc.mevblocker.io" \
  python3 findings/harness/multi-rpc-pin.py 26733168
```

Raw: `findings/snapshots/watch-s62-20261229T0302Z/`, `findings/snapshots/vault-wall-s62/`
(`idle-86.txt`, `idle-600.txt`, `multirpc-pin.txt`).

---

## M-315 (OBSERVED) — per-tick watch is green; all six terms zero

```
WATCH 0x197ea6f | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

| term | s61 | s62 |
|---|---|---|
| impl_drift / wiring_drift | 0 / 0 | 0 / 0 |
| soap_nonzero / dRate_bad | 0 / 0 | 0 / 0 |
| pause_disagree / emerg_not_owner | 0 / 0 | 0 / 0 |
| head | `0x197ea13` | `0x197ea6f` |

Pool pin at 26,733,167 (as printed by `head-soap-four-pool.py`):

| pool | supply | LP | AM | coverage |
|---|---|---|---|---|
| stETH | 26.099860015917816652 | 30.359410653422067650 | 31.405552583991285655 | 1.035303x |
| weETH | 0.438684912160995870 | 0.486320372188819783 | 0.000000000000000000 | 1.000000x |
| USDC | 70,196.480104 | 92,618.490001 | 90,576.921388 | 1.007651x |
| USDT | 12,839.637171 | 17,055.329058 | 17,202.691998 | 1.052687x |

**OBSERVED:** no term moved. The only numeric movement against s61 is USDT coverage printed
1.052686x → **1.052687x** (LP-and-supply drift inside the same print precision) — bookkeeping, not a signal.
Coverage > 1 on every lane = pool-favourable surplus, which is not reportable (S2/S6 identity work).

## M-315b (OBSERVED) — the frozen span now covers 1,987 consecutive blocks (≈6.6 h)

| window | blocks | stETH `Transfer` logs | logs touching the vault | idle start | idle end | Δ |
|---|---|---|---|---|---|---|
| `[26,733,082 … 26,733,168]` (this tick, since s61 pin) | 86 | 28 | **0** | 2,252,404,742,230,677,845 | 2,252,404,742,230,677,845 | 0 |
| `[26,732,568 … 26,733,168]` (~2 h) | 600 | 159 | **0** | 2,252,404,742,230,677,845 | 2,252,404,742,230,677,845 | 0 |
| S88/M-313 `[26,731,181 … 26,733,081]` | 1,900 | 939 | 0 | 2,252,404,742,230,677,845 | 2,252,404,742,230,677,845 | 0 |

The three windows are contiguous, so the vault's idle stETH has been **byte-identical across
`[26,731,181 … 26,733,168]` = 1,987 blocks (6.62 h)** with **0** vault transfers in that span.

- **INFERRED:** M-313's "the buffer steps, it does not trickle" now rests on a single continuous
  observation span rather than one window, and the idle word is unchanged at every endpoint measured.
- **OBSERVED (identity):** idle did not grow at all in the last 6.6 h even though the pool accrues —
  i.e. the vault's stETH is *not* rebasing upward in this span (Lido rebase events would move the
  idle word; none did). M-312's earlier +0.000140964123921160 residual remains a one-off rebase term.

## M-316 (OBSERVED) — wall re-pinned: 1.957764868477975817 ipstETH = 7.5011 % of supply

```
withdraw bound (measured) = 2277276098728179930   (2.277276098728179932 stETH)
rate=1163202045043642822 supply=26099860015917816652 treasury_float=25628328806696185
exit wall in ipstETH = 1957764868477975850 (1.957764868477975817) = 7.5011% of supply
```

| tick | ceiling (ipstETH wei) | % of supply |
|---|---|---|
| S26 | 1,959,310,172,142,068,038 | 7.507 |
| S30 | 1,959,627,270,698,547,363 | 7.508 |
| s61 | 1,957,764,669,653,640,688 | 7.5011 |
| **s62** | **1,957,764,868,477,975,817** | **7.5011** |

- **OBSERVED:** Δ vs s61 = **+198,824,335,162 wei ipstETH** (+2.0e-7 ipstETH). The s61 note said the wall
  was "shrinking slowly"; this tick it ticked *up* by 2e-7. **INFERRED:** the ceiling is a function of
  (idle buffer, rate, supply) and idle is frozen, so the movement is rate/supply rounding, not a trend —
  do not publish a monotone direction from spaced pins. The claim that stands is only: **≈7.50 % of
  supply, unchanged in substance** across four pins.
- **OBSERVED:** this remains a *liveness* bound on LP exit (S28 §4), not a loss; the refiller is the
  out-of-scope Fusion strategy `0xf9039d4f…`. Payability verdict untouched.

## M-317 (HYPOTHESIS, now falsifiable with a numeric trigger) — next refill cycle ≈ block 26,737,154

From M-312 the only observed vault cycle in 24 h is: in-leg at block **26,729,954** / ts `1798474559`,
out-leg at **26,730,004** / ts `1798475171`. At the s62 pin (26,733,168 / `1798513391`) that is
**3,214 blocks (10.79 h)** and **3,164 blocks (10.62 h)** respectively.

If the cadence is ≈24 h, the next pair lands at **26,737,154 (in) / 26,737,204 (out)**, i.e.
**3,986 blocks ≈ 13.3 h after the s62 pin**.

- **Falsifier (cheap, one command):** run `steth-vault-idle-flow.py <span>` from 26,733,168 once the head
  passes 26,737,204.
  - a vault in/out pair near 26,737,15x → cadence ≈ 24 h **confirmed** (INFERRED→OBSERVED over 2 cycles);
  - **any** vault transfer inside `[26,733,168 … 26,737,154)` → the "1 cycle / 24 h" reading is **refuted**
    (cadence is shorter or event-driven by an unseen trigger);
  - **no** vault transfer by ≈26,740,000 (≈37 h since the last cycle) → the "≈24 h cadence" reading is
    **refuted** as periodic (it is then event-driven with an unknown trigger, and the wall's dwell time is
    unbounded from below).
- **Why it is worth carrying:** it is the only remaining quantity that changes the *severity* of the S28 §4
  griefing hypothesis (dwell time). It cannot make it payable — the refiller and the victim-side capital are
  out of the impact class — so this is bookkeeping for the watch, not a new candidate.

## Reproduction note (OBSERVED)

`multi-rpc-pin.py 26733168` → `providers_ok=2/3`, `cross-provider byte-equality: PASS`
(payload digest `5f20ec6a0d52e112` identical on drpc + publicnode; `rpc.mevblocker.io` reported
`FAIL The read operation timed out` and is treated as unavailable, not as zero — s60 rule 23).
Block 26,733,168 hash `0xfeb3abb74439da2646d25986974d6ac220a48c882108ac8a3554a782e6caa07a`.

## Verdict

- No payable candidate this tick; **S28 engagement verdict unchanged**.
- Watch green at a new head; vault frozen for a 1,987-block continuous span; wall ≈7.5011 % of supply.
- Next tick's cheapest useful work: the M-317 falsifier above. One cheap read on
  `0xf9039d4f…` / `0x586d0bce…` was **not** spent: it is out of scope and, per the s61 brief, cannot
  change the in-scope accounting, which is exact to the wei.
