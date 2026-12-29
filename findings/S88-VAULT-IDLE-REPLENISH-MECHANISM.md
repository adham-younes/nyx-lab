# S88 — the stETH exit window is refilled by a discrete wrap/unwrap cycle, not a continuous drip (M-312..M-314)

Tick 2026-12-29T02:4xZ · stage `post_window_readonly` · **READ-ONLY**
(`eth_call` / `eth_getLogs` / `eth_getBlockByNumber` / `eth_getTransactionByHash` / `eth_getCode` only;
no transaction, no fork, no gate operation, no grant action)

- Head pin **26,733,082** (`0x197ea1a`), chain ts `1798512359`, RPC `https://eth.drpc.org`
  (fallback `https://ethereum-rpc.publicnode.com`).
- New harness: `findings/harness/steth-vault-idle-flow.py` (window-parameterised; event-based, not sampled).
- Raw: `findings/snapshots/steth-vault-idle-flow-s61/idle-flow.txt` (1,900-block window),
  `idle-flow-24h.txt` (7,200-block window).
- Standing watch this tick: `findings/snapshots/watch-s61-20261229T0244Z/` →
  `WATCH 0x197ea13 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0`
  (24 paused / 52 not-paused of 76, 0 DISAGREE, wiring GREEN).

Question carried since S26/M-086 and refined by S30/M-096: the exit wall is the vault's idle stETH
(~2.25 of ~31.4 NAV). M-096 established the buffer is ≈0.114 % of NAV and grows with it. What was never
measured is **how the buffer actually moves** — M-096's growth rate came from spaced *samples*, and a sample
cannot distinguish a continuous drip from discrete top-ups. This tick reads the vault's own stETH
`Transfer` stream, which can.

---

## M-312 (OBSERVED) — 24 h of vault stETH flow is exactly one in / one out, and it is a wrap/unwrap pair

Window `[26,725,882 … 26,733,082]` = 7,200 blocks (≈24 h at 12 s). 2,516 stETH `Transfer` logs in the
window; **2** involve the vault (`0xb8a451107a9f87fde481d4d686247d6e43ed715e`):

| # | block | ts | dir | amount (stETH) | counterparty | tx |
|---|---|---|---|---|---|---|
| 1 | 26,729,954 | 1,798,474,559 | **in** | 1.005178214101420497 | `0xf9039d4f49686f34936b6937d13bbbe413f910c4` | `0x907c7bcd…c946b`, `tx.to=0x586d0bce…11c6`, sel `0x244b0f6a` |
| 2 | 26,730,004 | 1,798,475,171 | **out** | 1.003678851179417242 | `0x7f39c581f595b53c5cb19bd0b3f8da6c935e2ca0` = **wstETH** | `0x34676ee6…bbd4`, `tx.to=` the vault, sel `0xbaae8abf` |

- **OBSERVED:** 50 blocks (~10 min) separate them; the out-leg sends stETH **to the wstETH contract**
  (`tx.to` is the vault itself, selector `0xbaae8abf`) — i.e. the vault *wrapped* 1.0037 stETH.
  The in-leg arrives from `0xf9039d4f…`, a 7,706-byte contract that holds **4.175581677827619131 wstETH**
  and 1 wei stETH (measured) — consistent with an unwrap-and-return, but the wstETH-side transfers were not
  decoded this tick, so the *causal* link is INFERRED, not observed.
- **OBSERVED:** net flow `+0.001499362922003238`; idle moved `2.250764415184753453 → 2.252404742230677659`
  = `+0.001640327045924398`; residual `+0.000140964123921160` is rebase on the returned amount
  (`explained by net flow: False` — the residual is the expected rebase term, not an unexplained gap).
- **OBSERVED (identity):** the vault holds **0.000060514816270472 wstETH** and the in-scope treasury holds
  **0 wstETH** / `0.025628328806696184` stETH. So the vault does **not** keep a wstETH reserve it can unwrap
  on demand; refill depends on the external contract returning stETH.

## M-313 (OBSERVED) — over the 6.3 h nearest the head the vault was byte-frozen

Window `[26,731,181 … 26,733,081]` = 1,900 blocks: 939 stETH `Transfer` logs, **0** with the vault on either
side; idle `2,252,404,742,230,677,845` wei at **both** endpoints (Δ = 0, `explained by net flow: True`).

- **INFERRED:** the buffer does not trickle. It steps, on events (rebase, or a strategy wrap/unwrap), which is
  exactly why M-096's spaced samples looked like a rate: 1.209e-7 stETH/block over ~5.6k blocks and 0 over the
  last 1.9k blocks are the same stepped process sampled at different granularity.
- **INFERRED (impact on the recorded griefing hypothesis, S28 §4):** a holder who redeems at the ceiling
  consumes the window, and the window stays consumed until the next external cycle — observed cadence
  **1 cycle / 24 h**. This gives the griefing HYPOTHESIS a measured timescale (hours, not minutes). It does not
  change payability: the actor who can refill is the third-party Fusion strategy, and the impact is liveness,
  so S28's NOT PAYABLE verdict stands.

## M-314 (OBSERVED) — the wall re-pinned at head: 1.957764669653640688 ipstETH = 7.5011 % of supply

`vault-exit-wall-probe.py` at 26,733,076 / flow probe at 26,733,082:

| quantity | value |
|---|---|
| vault `idle` stETH | 2,252,404,742,230,677,845 |
| largest OK `withdraw` from the treasury | 2,277,276,098,728,179,930 (`bound − idle = 24,871,356,497,502,085` = unrealized mgmt fee) |
| `maxWithdraw(treasury)` (NAV) | 31,405,555,774,749,842,388 |
| ipstETH `rate` / `supply` | 1,163,202,163,174,732,247 / 26,099,860,015,917,816,652 |
| **max single redeem** | **1,957,764,669,653,640,688 ipstETH = 7.5011 %** |

Drift vs prior pins: S26 1.959310172142068038 (7.507 %), S30 @26,710,861 1.959627270698547363 (7.508 %),
now 1.957764669653640688 (7.5011 %) — **−0.0019 ipstETH over ~22k blocks**, i.e. the rate is rising slightly
faster than the idle buffer. Direction unchanged, magnitude immaterial.

weETH leg, same pin: vault `totalAssets = 0`, `totalSupply = 0`, treasury shares `0`, and `withdraw` reverts
`0x24a01144` even for 1 wei — the weETH AM position is fully unwound and the pool is 100 % treasury float
(consistent with the watch's `AM=0.000000`). No weETH exit wall exists to measure.

---

## Verdict

No payable candidate. **OBSERVED:** the stETH exit wall is a code-path limit (the vault's `withdraw` pays only
idle stETH and does not convert its wstETH), it refills only when an external strategy cycle runs
(1 observed in 24 h), and it sits at 7.5011 % of ipstETH supply. This is the same structural issue as
S25/S26/S28, now with a measured refill mechanism and cadence. S28 engagement verdict unchanged.

## Method rules added

- (32) A "rate" derived from spaced samples of a stepped process is not a rate — read the **event stream**
  (`eth_getLogs` on the asset's `Transfer` topic, filtered by the holder) before describing any balance as
  continuously growing.
- (33) An `eth_call` balance read cannot see rebases, but `eth_getLogs` cannot see them either; when the
  balance delta and the net log flow disagree, attribute the residual to rebase explicitly instead of
  calling the accounting broken.

## Reproduce

```bash
python3 -m pip install pycryptodome
python3 findings/harness/steth-vault-idle-flow.py 7200    # 24 h event + idle + wall
python3 findings/harness/steth-vault-idle-flow.py 1900    # 6.3 h byte-frozen control
python3 findings/harness/vault-exit-wall-probe.py         # withdraw bracket, async-surface census
```
