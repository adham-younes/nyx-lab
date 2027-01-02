# S154 / tick s127 — the rebase DOES reach the AM: exposure is 0.11 % of `totalAssets`, reproduced at TWO rebases (M-437b corrected)

Tick start `2027-01-02T00:41Z`, head **26,761,048** (`0x1985758`), head at end **26,761,064** (`0x1985768`),
read-only (`eth_call`, `eth_getLogs`, `eth_getBlockByNumber`), **no transaction**.
Stage: `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; see
`findings/RENEWAL-REQUEST.md`). This tick runs no gate-bound tool: every call is a plain
JSON-RPC read.

In-scope surface touched: **none new**. The object measured is the stETH lane's bound input
`maxWithdraw(treasury)` on the AM vault `0xB8a4…715E`, which is **not** one of the 12 in-scope
addresses (S27/M-087). Nothing here is a candidate; **S28 stands**.

---

## 0. Alarm set (complete this tick, all three instruments)

| instrument | command | result |
|---|---|---|
| standing watch | `bash findings/harness/standing-watch.sh s127` | `WATCH 0x1985758 \| impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0`, five sub-probes `rc=0`, pause **24/52 of 76**, `WIRING GREEN`, both legacy `surplus` invariants byte-identical to s65..s126 (**708.639481** / **898.585890**) |
| param drift | `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` | `PARAM 0x1985758 \| keys=75 drift=1 new=0`; the single drift is `withdrawManager.getWithdrawFee: 9271774321361920 -> 7596474129096220` = the **already-recorded s125 move** (rule 180), **not** a new one |
| fee series | `python3 findings/harness/fee-event-series.py` | `FEE-SERIES 26761048 \| withdraw_fee_moves=0 \| request_fee_moves=0 \| last_withdraw_move=26760429 \| events=0` over `[26760956, 26761048]` ⇒ fee **0.759647 %** held **≥619 blocks** |

`pycryptodome` and `requests` were absent again at container start (**11th** tick) and were installed
before the set ran. Authority probe (due s127, 3-tick cadence from s124):
`python3 findings/harness/withdraw-manager-authority.py` ⇒ role **902** / `adminRole 100`,
`grantDelay 0`, **9 of 28** PUSH4 selectors role-gated, **no membership change** vs s124/M-532
⇒ **no role crawler** (rule 84). Identical to s120 and s124.

---

## 1. OBSERVED / M-563 — the post-rebase drift law SURVIVES the rebase (six-interval profile)

```
RPC=https://eth.drpc.org PINS=26755000,26755600,26757000,26758500,26760000,26760954,26761048 \
  python3 findings/harness/steth-mw-drift-slots.py
```

| interval | blocks | d_mw (wei) | per_block | **per_s** | dev. vs M-513 `-2,989,243,297` |
|---|---|---|---|---|---|
| 26,755,000 → 26,755,600 | 600 | −21,755,510,856,393 | −36,259,184,760.7 | **−2,986,753,275** | +0.0833 % |
| 26,755,600 → 26,757,000 | 1,400 | −50,684,967,339,577 | −36,203,548,099.7 | **−2,989,205,434** | +0.0013 % |
| 26,757,000 → 26,758,500 | 1,500 | **+15,605,500,510,221,973** | +10,403,667,006,814.6 | **+861,230,712,484** | step (see §2) |
| 26,758,500 → 26,760,000 | 1,500 | −54,370,837,524,612 | −36,247,225,016.4 | **−2,990,695,133** | −0.0486 % |
| 26,760,000 → 26,760,954 | 954 | −34,416,919,594,788 | −36,076,435,633.9 | **−2,990,695,133** | −0.0486 % |
| 26,760,954 → 26,761,048 | 94 | −3,445,280,793,638 | −36,651,923,336.6 | **−2,990,695,133** | −0.0486 % |

**OBSERVED:** five of six intervals drift **negatively** at `−2.98675e9 … −2.99070e9` wei/s. The
M-513 constant `−2,989,243,297` wei/s (measured pre-rebase) still explains every drift interval to
**≤ 0.0833 %**. `shares(treasury)` is **byte-identical** at all seven pins
(`2,844,611,436,591,447,877,984`) ⇒ the lane is a pure rate lane across the whole window; no share
movement anywhere in it.

**INFERRED:** the brief's item (e) — "`+11.2 wei per elapsed slot` was the pre-rebase calibration and
is now UNKNOWN after the rebase" — is answered for the **per-second law** (unchanged, table above).
The `+11.2 wei/slot` figure is a **different quantity** (a residual, not `d_mw/Δt`) and is **not**
re-derived here; transplanting it onto this table would be rule 177 all over again. Quote the
per-second row, not the per-slot figure, until someone re-derives the residual lens.

---

## 2. OBSERVED / M-564 — the one positive interval is a FLOW, located to a single block

The interval `(26,757,000, 26,758,500)` is the only positive one. Bisecting it (new instrument
`findings/harness/lane-step-locate.py`, `eth_call` bisect on one quantity to the first differing
block, then every watched quantity at `[b−1, b]`):

```
RPC=https://eth.drpc.org python3 findings/harness/lane-step-locate.py 26757000 26758500 supply
RPC=https://eth.drpc.org python3 findings/harness/lane-step-locate.py 26757000 26758500 mw
```

- `supply` first differs at block **26,757,397** (previous 26,757,396):
  `181,804,009,728,288,235,164,523 → 181,806,589,281,648,310,317,722`, **delta +2,579,553,360,075,153,199**;
  `d_shares(treasury) = 0`, `d_ta = +1,029,177,224,475,519,312` ⇒ **kind = FLOW**.
- `mw` first differs at block **26,757,001** only by `−35,870,465,209`, i.e. the ordinary drift band
  (the bisect cannot see drift vs step at that resolution) — the *material* `mw` step is the same
  block as the mint: `+15,657,041,912,915,465` at 26,757,397.

**Identity check (the point of the exercise):**

| block | `mw` | `floor(shares·ta/supply)` | residual |
|---|---|---|---|
| 26,757,396 | 31,422,460,899,653,319,497 | 31,422,460,899,653,319,497 | **0** |
| 26,757,397 | 31,438,117,941,566,234,962 | 31,438,117,941,566,234,962 | **0** |

⇒ `mw` is a **pure share-value read**, and the `mw` step is fully explained by the `ta` step times
the treasury's share: `mw_excess / ta_excess = 0.015646582`, treasury share
`shares/supply = 0.015646582` (**9 decimals exact**). No liquidity term moved in this block.

---

## 3. OBSERVED / M-565 — the s126 "a rebase occurred" claim is CONFIRMED and now LOCATED

```
LOG_RPC=https://rpc.mevblocker.io  eth_getLogs  address=0xae7ab9…fE84 (stETH)
  topics=[TokenRebased(uint256,uint256,uint256,uint256,uint256,uint256,uint256)]
  fromBlock=26,755,501 toBlock=26,760,954
```

**1 event**, at block **26,757,377** (`report_ts 1798804811`), i.e. **20 blocks before** the mint:

```
timeElapsed=86400  preTotalShares=7689038746874713454520500  preTotalEther=9637909996159438897357815
postTotalShares=7623562640305788880155849 postTotalEther=9556544711196456546588894
sharesMintedAsFees=50599902799879344773
LIDO rate_pre=1.253460973919121368  rate_post=1.253553641793534679  step=+0.007392960 %
```

**OBSERVED:** the s126 statement "a stETH rebase occurred between 26,755,501 and 26,760,954" is
**confirmed**, and the rebase is now **located to a single block** with the protocol's own event.
Note `drpc` answers **HTTP 400** on this `eth_getLogs` range and mevblocker answers it: the log lens
is still `LOG_RPC`, unchanged.

---

## 4. OBSERVED / M-566 — **M-437b is FALSIFIED**: the rebase *does* reprice the AM, through 0.1122 % of its assets

AM state at the rebase block and its neighbours (`eth_call`, `lane-step-locate` quantities):

| block | `mw` | `supply` | `ta` | rate `ta/supply` |
|---|---|---|---|---|
| 26,757,376 | 31,422,459,010,036,893,352 | 181,804,009,728,288,235,164,523 | 2,008,263,402,889,484,319,128 | 0.011046310 |
| **26,757,377** | **31,422,461,581,192,215,003** | unchanged | **2,008,263,567,216,443,388,970** | **0.011046311** |
| 26,757,378 | 31,422,461,545,321,746,819 | unchanged | 2,008,263,564,923,900,069,031 | 0.011046311 |

- `d_ta` at the rebase block = **+164,326,959,069,842** wei against the following-block drift
  **−2,292,543,319,939** ⇒ **excess = +166,619,502,389,781** wei.
- Implied exposure `excess / (rate_post/rate_pre − 1)` = **2.253758868 stETH**
  = **0.112224 %** of `ta` (2,008.2636 stETH).
- `d_mw` excess = `+2,607,025,789,835` wei; `mw_excess/ta_excess = 0.015646582` = the treasury share,
  i.e. the same identity as §2, at a second block.

**The correction.** S123/M-437b concluded "a stETH rebase does not reprice the Fusion PlasmaVault's
`totalAssets`" by comparing the **relative** `ta` step (**+6.98e−8**) with the **relative** rebase
step (**+0.0063231 %**) and reading a three-order-of-magnitude gap as "no transmission". That
comparison measures the **exposure fraction**, not the transmission: `6.98e−8 / 6.3231e−5 =
0.1104 %`. This tick's rebase gives `0.00016662/2008.2636 ÷ 0.007392960 % = 0.1122 %`. **The same
0.11 % appears at both rebases** ⇒ it is a stable structural parameter of the AM, not noise, and the
transmission is real, just small.

**What survives of M-437b:** its *conclusion* (the freeze margin improves at a rebase because the
fixed buckets are diluted, not because the AM leg reprices) is untouched — a 0.11 % exposure cannot
move a 96.6 % margin. Its *premise* ("does not reprice") is **falsified** and must not be quoted again.

---

## 5. What this tick does NOT say

- **Not a candidate, not payable.** Every number is a read of the out-of-scope AM vault
  `0xB8a4…715E` and of Lido's own event. The stETH lane's in-scope claim (S110/M-396, S113) is
  unchanged by a 0.11 % exposure.
- **The share mint at 26,757,397 is UNKNOWN in origin.** 2,579,553,360,075,153,199 shares were minted
  while `ta` rose 1,029,177,224,475,519,312 wei; at the post-block rate (0.011051815) those shares
  cost only **2.85e16 wei**, so ~**1.0007 stETH of value arrived without shares**. The block carries
  **no** `TokenRebased` (0 logs, two RPCs) and the rebase 20 blocks earlier is fully accounted for by
  the 2.25 stETH exposure above ⇒ the mint is a **separate** event. One tx read closes it; queued, not
  claimed.
- The **venue selector** is untouched (vault-internal, out of scope, not narrated — rule 175);
  **B-reachability** at historical blocks untouched (condition held at exactly two pins, both said no).
- Second clock, preregs: **not re-run** at s115..s127 — recorded as not measured, never as flat.

---

## 6. Method (binding, extends the set to 183)

**(181) A step in a derived quantity must be located to a BLOCK before it is named.** An interval-level
delta cannot distinguish a rebase from a flow: this tick's only positive interval contained a share
mint and a value step, and the two have different causes. Bisect one primitive to its first differing
block, then print every other primitive at `[b−1, b]`; the classification (`FLOW` / `REBASE` /
`LIQUIDITY_ONLY`) is then a read, not a judgement. Instrument: `lane-step-locate.py`.

**(182) A rebase claim must carry the protocol's own event at the located block.** `TokenRebased` at
26,757,377 is the evidence; "the float moved" is not. Corollary measured this tick: the value step at
26,757,397 has **no** `TokenRebased` in its block and must not be called a rebase.

**(183) Comparing two RELATIVE steps measures the exposure fraction, never "no transmission".**
If a container's relative step is `r_c` and the source's is `r_s`, then `r_c/r_s = exposure/container`,
not "the container ignores the source". M-437b's "three orders of magnitude smaller ⇒ not the rebase
rate" was this error; the correct reading (0.1104 %) reproduces at a second rebase (0.1122 %). Before
declaring a leg inert, divide the two steps and ask whether the quotient is a plausible exposure.
