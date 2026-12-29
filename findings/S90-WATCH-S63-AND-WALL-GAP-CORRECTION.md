# S90 — WATCH s63, EXIT-WALL GAP CORRECTION, LIVE BOUND RE-DERIVATION

Tick: 2026-12-29T03:2xZ (sandbox clock). Stage: `post_window_readonly` (grant `G-5c3e21e6a836`
expired 2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md` on file — the agent does not issue grants).
Chain access: `eth_call` / `eth_getLogs` / `eth_getBlockByNumber` **only**. No transaction, no fork,
no gate operation. RPC: `https://eth.drpc.org` (watch) and `https://ethereum-rpc.publicnode.com`
(wall bracket, the probe's default).

Unit of work this tick: the per-tick watch, the M-317 partial falsifier, and one **falsifiable
re-derivation of a published number** — the exit-wall withdraw bound and the provenance of the gap
between that bound and the vault's idle stock.

Raw:
- `findings/snapshots/watch-s63-20261229T0321Z/` (SUMMARY.txt + impl/wiring/pause/soap4/emergency)
- `findings/snapshots/vault-wall-s63/idle-since-s62.txt`
- `findings/snapshots/vault-wall-s63/wall-bracket-s63.txt`

---

## M-318 (OBSERVED) — watch green at a new head

Command: `env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s63`
(dependency: `python3 -m pip install pycryptodome` first — a fresh sandbox lacks it and the WATCH line
comes out EMPTY otherwise; the s60 rule held again).

```
WATCH 0x197eacc | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 float=0.025628328806696185 AM=31.405549178125410492 LP=30.359407247556192484 coverage=1.035303x rate=1.163201918670849484
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90576.888635 LP=92618.457248 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17202.685779 LP=17055.322839 surplus=898.585890 coverage=1.052687x
```

**OBSERVED:** all six alarm terms are 0 at block 26,733,260 (`0x197eacc`). Identical coverage to s62
(stETH 1.035303×, weETH 1.000000×, USDC 1.007651×, USDT 1.052687×) and identical USDC/USDT surplus
to the wei. The weETH AM leg is still `0.000000` and the weETH vault is still empty (below).

---

## M-319 (OBSERVED, CORRECTION) — the exit-wall gap is **not** the unrealized management fee

S88/M-314 wrote the withdraw bound as `idle + 24,871,356,497,502,085` and labelled that gap
"= unrealized mgmt fee". **That attribution is refuted by two same-block readings:**

| pin | block | `getUnrealizedManagementFee()` | `bound − idle` | equal? |
|---|---|---|---|---|
| S26 | 26,705,266 | `11,956,389,057,082,770` | `19,569,379,632,315,668` | **no** (Δ 7.6e15) |
| s63 head | 26,733,264 | `7,518,300,901,438,273` | `24,871,356,497,502,085` | **no** (Δ 1.7e16) |

**OBSERVED:** at 26,733,264 the fee is `7,518,300,901,438,273` (0.007518 stETH) while the gap is
`24,871,356,497,502,085` (0.024871 stETH) — a factor 3.3 apart, measured in the same `eth_call` batch.
At S26 the two are also unequal but in the opposite proportion (gap 0.019569 vs fee 0.011956, factor 1.6).
The gap is therefore **not** the fee, and it does not scale with the fee; the S88 parenthetical is
**WITHDRAWN**.

**OBSERVED:** the gap is stable in the short run (`24,871,356,497,502,085` byte-identical at 26,733,076
and 26,733,264 — two pins 188 blocks apart) but not constant over the long run (0.019569 at S26 →
0.024871 now). **UNKNOWN:** what the vault adds to `idle` to obtain its synchronous-payment bound
(candidates not yet distinguished: a per-config instant-withdraw allowance, a second liquid position
counted by the vault, or fee accrued in the vault's own accounting at a granularity different from the
public `getUnrealizedManagementFee()` getter). This does **not** touch payability: the bound is the
vault's own limit on an **out-of-scope** Fusion contract, and the in-scope ceiling is derived from it.

---

## M-320 (OBSERVED) — the published bound re-derived live; the constant is not stale

`python3 findings/harness/vault-exit-wall-probe.py 26733264` (24-step bisection on
`withdraw(uint256,address,address)` simulated from `from = treasury`, plus controls):

```
## stETH vault 0xb8a451107a9f87fde481d4d686247d6e43ed715e
   totalAssets            = 1975999559304837437529
   totalSupply            = 178979547381915584203244
   balanceOf(treasury)    = 2844611436591447877984 shares
   convertToAssets(shares)= 31405548998869311799
   idle asset in vault    = 2252404742230677845
   maxWithdraw(treasury)  = 31405548998869311799      <- 100 % of NAV, over-reports by 13.8x
   getUnrealizedManagementFee = 7518300901438273
   withdraw(1)                       -> OK
   withdraw(31000000000000000000)    -> REVERT BALANCE_EXCEEDED   (bracket valid)
   largest OK withdraw    = 2277276098728179930   (first reverting = 2277277946472167968)
   bound - idle           = 24871356497502085
```

**OBSERVED:** the bisected bound at 26,733,264 is **byte-identical** to the s61/s62 constant
`2,277,276,098,728,179,930`. The harness's hard-coded value is therefore a live, re-measured quantity,
not a stale pin — this closes the one open provenance gap under M-316.

**OBSERVED:** ceiling re-derived at head —
`2,277,276,098,728,179,930 × 1e18 / 1,163,201,911,802,762,889 = 1,957,765,092,733,379,087` ipstETH
`= 7.5011 %` of supply `26,099,860,015,917,816,652`. Δ vs s62 (`1,957,764,868,477,975,817`) =
**+224,255,403,270 wei (+2.2e-7 ipstETH)** — it ticked **up** again. Method rule 34 holds: no monotone
direction may be published for this quantity.

**OBSERVED (controls):** `withdrawFromAssetManagementInternal(uint256)` and
`depositToAssetManagementInternal(uint256)` revert `IPOR_008` from an unprivileged caller (router-gated);
`requestRedeem` / `redeemFromRequest` revert with **empty** data (absent, i.e. no fallback). S26 §3's
"the in-scope treasury has no asynchronous exit path" is therefore re-confirmed at a new block, not
merely carried forward.

**OBSERVED (weETH leg):** `totalAssets 0`, `totalSupply 0`, treasury shares `0`, `idle 0`,
`maxWithdraw 0`, and `withdraw(1)` reverts `0x24a01144` — the weETH AM position stays fully unwound, so
there is still no weETH exit wall to measure (matches the watch's `AM=0.000000`).

---

## M-321 (OBSERVED) — idle buffer frozen across 2,084 contiguous blocks while NAV decays

`python3 findings/harness/steth-vault-idle-flow.py 96` (span = head − 26,733,168):

```
# head=26733264 (0x197ead0) ts=1798514555 window=[26733168,26733264] span=96
# Transfer logs on stETH in window: 30
# vault inflows  : n=0 sum=0 (0.000000000000000000 stETH)
# vault outflows : n=0 sum=0 (0.000000000000000000 stETH)
# idle at 26733168: 2252404742230677845
# idle at 26733264: 2252404742230677845
# idle delta     : 0  | explained by net flow: True
```

**OBSERVED:** 0 vault-involving transfers among 30 stETH `Transfer` logs in the 96 blocks since the s62
pin; idle byte-identical. Unioned with s62's measured window `[26,731,181 … 26,733,168]`, the vault's
idle stock is **byte-frozen across 2,084 contiguous blocks = 25,140 s = 6.98 h**
(ts 1,798,489,415 → 1,798,514,555), with **0** vault transfers across the whole span.

**OBSERVED:** over the same period the vault's NAV *does* move —
`totalAssets` 1,975,999,696,903,503,800,486 @26,733,204 → 1,975,999,559,304,837,437,529 @26,733,264
(−137,598,666,362,957 wei over 60 blocks = **−2.29e12 wei/block**), and
`convertToAssets(treasury shares)` 31,405,551,185,793,715,851 → 31,405,548,998,869,311,799 over the
same 60 blocks. **INFERRED:** the vault charges a continuous fee against NAV while its *liquid* stock is
frozen — consistent with M-313's "steps, does not trickle" and with the fee accruing without a transfer
event. (Publicnode answered `403` for blocks older than ~200 back; those rows are recorded as
`unavailable`, not as zero.)

---

## M-322 (PARTIAL FALSIFIER) — M-317 cadence: branch (a) not triggered yet

M-317's prediction (if the refill cadence is ~24 h): next vault pair at blocks
**26,737,154 / 26,737,204**. Refutation branch (a): any vault transfer in
`[26,733,168 … 26,737,154)`.

**OBSERVED:** head is 26,733,264; the window `[26,733,168 … 26,733,264]` (96 blocks) contains **0** vault
transfers. Branch (a) is therefore **not triggered** and branch (b) cannot fire before ≈26,740,000.
**HYPOTHESIS M-317 stands open**; it becomes decidable in ≈13 h of chain time with the same one command
(`python3 findings/harness/steth-vault-idle-flow.py <head − 26,733,168>`).

---

## Verdict

**OBSERVED:** no payable candidate this tick; S28's NOT PAYABLE verdict is unchanged. The tick's value is
provenance: a published number (`bound − idle` = fee) was **refuted by same-block measurement**, the
withdraw bound was **re-derived live** and found identical, and the frozen-span evidence base grew from
1,987 to 2,084 contiguous blocks.
