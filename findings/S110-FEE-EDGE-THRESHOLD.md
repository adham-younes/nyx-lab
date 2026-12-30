# S110 — tick s83: the stETH withdraw-fee "edge" is a bound-crossing at 92.83 %, and the brief had it inverted

Read-only tick. No transaction, no fork, no gate op. Stage `post_window_readonly`
(grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; renewal is operator-held — see
`findings/RENEWAL-REQUEST.md`). RPC `https://eth.drpc.org`. pycryptodome installed first
(twentieth tick — the standing-watch sub-scripts `upgrade-watch-pin`, `full-pause-census`,
`head-soap-four-pool`, `emergency-close-branch` **do** import `Crypto.Hash.keccak`; the brief's
note that "the others are pure urllib" is wrong for these four).

Pins: live `26,740,616 / 26,740,617`; pre-step control `26,739,817`.

---

## 1. Per-tick baseline — OBSERVED (all green)

```
standings/watch-s83-20261230T0403Z (structure):
WATCH 0x1980784 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
coverage byte-identical to s65–s82 (stETH 1.035293x, weETH 1.000000x, USDC surplus 708.639481 / USDT 898.585890 to the wei)

param-watch.py:      PARAM 0x1980785 | keys=75 drift=0 new=0
fee-update-watch.py: fee 10,831,954,427,582,520 (plateau since 26,739,885), idle bit-identical
                     2,251,443,348,425,784,830, bound 2,276,097,937,558,129,049 => no re-bisect
```

Note on a failed first pass: the first `standing-watch.sh s83` run returned `impl/pause/soap/emerg
rc=1` and a blank `WATCH` line **only because `Crypto` was absent** — every failure was
`ModuleNotFoundError: No module named 'Crypto'`. After `python3 -m pip install pycryptodome` the
re-run is fully green (command above). Recorded so a blank-WATCH run is never mistaken for drift.

## 2. M-396 (OBSERVED) — the deployed instant-withdraw bound is monotone INCREASING in the fee

From the deployed harness formula (`findings/harness/fee-update-watch.py`, reused verbatim):

```
bound(fee) = ceil( idle * 1e18 / (1e18 - fee) )      idle = stETH.balanceOf(AM_VAULT)
mw         = maxWithdraw(TREASURY)                    # ERC-4626 share cap, fee-independent
```

`1e18 - fee` shrinks as `fee` grows ⇒ `bound` grows. An instant withdrawal of size `X` is served
from idle alone while `X <= min(mw, bound(fee))`. The two monotone bounds cross at exactly one fee
`f*`. New harness `findings/harness/fee-edge-threshold.py` binary-searches that integer `f*` from
measured `idle`/`mw` and prints `bound` on both sides.

```
# block 26740617
idle = 2251443348425784830
mw   = 31413664848636016456
  fee(now)  fee= 10831954427582520 (1.0832%)  bound= 2276097937558129049   bound< mw  (liquidity binds)
  f*-1e15   fee= 927329172693661604 (92.7329%) bound= 30981391458982502905  bound< mw  (liquidity binds)
  f*        fee= 928329172693661604 (92.8329%) bound= 31413664848636016546  bound>=mw  (share cap binds)
  f*+1e15   fee= 929329172693661604 (92.9329%) bound= 31858171670559389676  bound>=mw  (share cap binds)
f* = 928329172693661604 wad = 92.832917%   (closed form 1 - idle/mw = 92.832917%)
live fee 1.083195%  ->  distance to f* = 91.749722 pp
```

Reproduced at the pre-step control pin `26,739,817` (fee 1.041007 %): `f* = 92.832924 %`, distance
`91.79 pp`. The crossing is stable to ~1e-5 % because `idle` is bit-identical across pins and `mw`
drifts only by ~3e8 wei over ~800 blocks (rate accrual). Raw:
`findings/snapshots/fee-edge-s83-20261230T0404Z/{edge-latest,edge-pre-step,edge-pin26740616}.raw`.

## 3. M-397 (OBSERVED, direction correction) — the brief's fee-edge sign flips every other tick

The queued item has been written with **both** inequalities across ticks:

| tick | written edge |
|---|---|
| s76 / s77 / s78 | `fee <  ~92.8 %` (where `ceil(idle/(1-fee))` **<** `maxWithdraw`) |
| s79 / s80 / s81 / s82 | `fee >  ~92.8 %` (where `ceil(idle/(1-fee))` drops **below** `maxWithdraw`) |
| S103 §M-376 (prose) | "a fee **cut** large enough to push the bound **below** `maxWithdraw`" |

Both the "cut" framing (S103) and the "drops below at high fee" framing (s79+) are inverted against
the deployed formula. Correct statement, from M-396:

- `bound` is **already far below** `mw` at every realistic fee (1.08 % ⇒ 2.276e18 vs 31.41e18). It is
  never "pushed below" — it starts below and rises with the fee.
- The **only** crossing is a fee **increase** to `f* = 92.8329 %`, above which `bound > mw` and the
  share cap `mw` becomes the binding instant-withdraw constraint; below `f*`, liquidity (`idle`) binds.
- The live fee is **91.75 pp below** `f*`.

## 4. INFERRED — the edge is not a payable vector; close it

`updateWithdrawFee` is role-gated (S107/M-387: only `0xb7be…3459` gets past IPOR_404, no readable admin,
S109/M-395), so no external actor can move the fee. Even if the operator raised it past `f*`, the effect
is only that the ERC-4626 share cap `mw` binds before the idle-liquidity floor — it swaps **which
honest monotone ceiling** limits an instant withdrawal; it does not let any party withdraw above fair
value. The prior "pays above maxWithdraw" shape (S102/M-373, the USDC/USDT slack) is the vault paying
*more* than the stale getter — a benefit to the withdrawing LP, not a loss to anyone. **NOT PAYABLE.**
The queued "fee-cut edge" item can be retired to a standing watch term: alarm **only** if the live fee
ever reaches `f*` (currently 92.83 %; recompute with `fee-edge-threshold.py`).

- **UNKNOWN (unchanged, out of scope here):** whether the `WithdrawManager` fee authority is a single
  EOA or a contract (M-395) — it reverts on every `owner()/getOwner()/admin()/getAdmin()/governance()`;
  resolving it needs proxy-slot / tx-graph work, not this tick.

## 5. Method rules (binding, extends the set)

- **(77) A threshold that depends on two monotone functions must be solved for the crossing, not quoted
  from memory** — the "~92.8 %" was right to four digits but the *inequality direction* was recorded
  both ways across six ticks and in S103's prose; one binary search for `f*` plus `bound` on each side
  fixes both the value and the sign (M-396/M-397).
- **(78) A missing dependency fails the watch SILENTLY as an empty verdict, not a red one** — the failed
  first run printed `WATCH  | ...=0` with a blank block and `rc=1` per sub-script; a blank/zeroes run is
  an error, never "green". Grep the snapshot for `ModuleNotFoundError` before trusting a green line.

## 6. Verdict

Still **NOT PAYABLE**. Baseline green (structure/params/fee, coverage byte-identical), and the last
named open edge is now a solved threshold: `f* = 92.8329 %`, live fee 91.75 pp below it, monotone,
role-gated, no value leak on crossing. S28 stands.

Queued next (s84): (a) structure + parameter + fee watches every tick; (b) add `fee-edge-threshold.py`
to the per-tick read **only as a threshold alarm** (recompute `f*`, alarm iff live fee ≥ `f*`); (c) any
new class must be NAMED first. Do NOT re-open: S110/M-396..M-397, S109/M-393..M-395,
S108/M-391..M-392, S107/M-387..M-390, S106/M-383..M-386, S105/M-379..M-381, S104/M-377..M-378,
S103, S102, S101, S100, S99, S98, S97, S96, S95, S94, S87, S85, S83, S82, M-303, S28.
