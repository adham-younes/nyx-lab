# S91 — WATCH s64, THE EXIT-WALL BOUND WAS NEVER CONVERGED (M-323), GAP IDENTITY STILL UNKNOWN

Tick: 2026-12-29T03:4xZ (sandbox clock). Stage: `post_window_readonly` (grant `G-5c3e21e6a836`
expired 2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md` on file — the agent does not issue grants).
Chain access: `eth_call` / `eth_getCode` / `eth_getStorageAt` / `eth_getLogs` / `eth_getBlockByNumber`
**only**. No transaction, no fork, no gate operation. RPC: `https://eth.drpc.org`.

Unit of work this tick: the per-tick watch; the M-317 window re-read **with a positive control**; and one
falsifiable attack on the M-319 gap identity (same-block equality + storage scan) which instead **found a
method defect in the published bound**.

Raw:
- `findings/snapshots/watch-s64-20261229T0341Z/`
- `findings/snapshots/vault-flow-s64/idle-flow-3800.txt`
- `findings/snapshots/vault-gap-s64/gap-identity.txt` (pin = head)
- `findings/snapshots/vault-gap-s64/gap-identity-pin26733264.txt` (control pin = s63 block)
- `findings/snapshots/vault-gap-s64/ceiling-same-block.txt`

---

## M-324 (OBSERVED) — watch green at a new head

Command: `env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s64`
(`python3 -m pip install pycryptodome` first — the fresh-sandbox rule held again, 4.8.1 installed).

```
WATCH 0x197eb30 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025628328806696185 AM=31.405545593003436635 LP=30.359403662434218611 coverage=1.035303x rate=1.163201781309117594
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90576.854158 LP=92618.422771 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17202.679232 LP=17055.316292 surplus=898.585890 coverage=1.052687x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

**OBSERVED:** all six alarm terms 0 at block 26,733,360 (`0x197eb30`); coverage identical to s63 to the
last digit (stETH 1.035303×, weETH 1.000000×, USDC 1.007651×, USDT 1.052687×). No upgrade, no wiring
change, no pause disagreement this tick.

---

## M-325 (OBSERVED) — M-317 window re-read **with a positive control**

Command: `python3 findings/harness/steth-vault-idle-flow.py 3800` (window `[26,729,563 … 26,733,363]`)

```
# Transfer logs on stETH in window: 1464
# vault inflows  : n=1 sum=1005178214101420453
# vault outflows : n=1 sum=1003678851179417215
# net flow       : 1499362922003238
# idle at 26729563: 2250905379308674606
# idle at 26733363: 2252404742230677845
# idle delta     : 1499362922003239 | explained by net flow: False
```

**OBSERVED:** the probe **does** detect the known wrap/unwrap pair (n_in = n_out = 1), so the "0 vault
transfers" readings of s61–s63 were not a dead sensor. Since the pair at blocks 26,729,954 / 26,730,004
there is **no further vault transfer** — M-317 branch (a) still not triggered; branch (b) is decidable
only at ≈26,740,000.

**OBSERVED:** idle delta = net flow **+ 1 wei** over this window. **INFERRED:** the 1.4096e14 wei
"rebase residual" reported at s61 was not rebase growth in this span — with a single provider and a
single window the accounting closes to 1 wei. The earlier residual came from mixing providers/pins,
not from a rebase inside the window.

---

## M-323 (OBSERVED, CORRECTION) — the published withdraw bound was an artefact of `steps=24`

Command: `RPC=https://eth.drpc.org python3 findings/harness/vault-gap-identity.py 26733264 8`
(new harness; bisection runs until `hi − lo == 1`, unlike `vault-exit-wall-probe.py`'s `steps=24`).

| quantity | value |
|---|---|
| idle stETH in vault | `2,252,404,742,230,677,845` (byte-identical to s63) |
| **converged bound** (largest OK) | `2,277,277,762,337,740,812` |
| **first reverting** | `2,277,277,762,337,740,813` (width = 1 wei) |
| published bound (S26/S30/S63/M-320) | `2,277,276,098,728,179,930` |
| difference | `+1,663,609,560,882` wei |

Then the same block re-run with the **published method** (lo=1, hi=31e18, `steps=24`):

```
24-step bracket: largest_ok=2277276098728179930 first_rev=2277277946472167968 width=1847743988038 steps_used=24
```

**OBSERVED:** `steps=24` on a 1 → 31e18 bracket needs 75 halvings; it stops with **1,847,743,988,038 wei
of slack**, and it returns `2,277,276,098,728,179,930` — *byte-exactly* the published constant, at two
different pins. The 188-block "byte-identical" reproducibility check of S90/M-320 was therefore a
reproducibility check of the **algorithm**, not a convergence check of the chain: the same deterministic
path on the same state yields the same number, converged or not.

**OBSERVED:** with the converged search the bound is **identical at 26,733,264 and 26,733,366**
(102 blocks apart) — so "the bound is stable" survives, but only now as a measurement; the published
value was a lower bound with ±1.85e12 wei of unstated uncertainty.

**Corrected numbers (same block 26,733,264):**

| quantity | corrected | previously published |
|---|---|---|
| bound (wei) | `2,277,277,762,337,740,812` | `2,277,276,098,728,179,930` |
| gap = bound − idle | `24,873,020,107,062,967` | `24,871,356,497,502,085` |
| ceiling (ipstETH) | `1,957,766,522,931,820,133` | `1,957,765,092,733,379,087` |
| % of supply | **7.5011 %** | 7.5011 % |

**INFERRED:** every published `%` of supply, and the "gap" arithmetic derived from the bound, is right to
4 decimals but wrong by ~1.66e-6 stETH in absolute terms. The **verdict is unchanged** (still a wall,
still ~7.5 %, still third-party, still not payable) — this is a precision defect in the instrument, not
in the conclusion.

**FIX APPLIED:** `findings/harness/vault-exit-wall-probe.py` `bracket(..., steps=24)` → `steps=80`
(docstring records why: steps must exceed log2(hi−lo)).

---

## M-326 (OBSERVED, NEGATIVE) — no fee getter and no plain storage word explains the gap

Command: `RPC=https://eth.drpc.org python3 findings/harness/vault-gap-identity.py` (pin = head 26,733,366,
storage slots 0..63).

**A. Selector scan of the vault runtime code (22,333 bytes), with a positive control:**

```
PRESENT  getUnrealizedManagementFee()  -> 7750639633165889
absent   getUnrealizedPerformanceFee()  getUnrealizedFees()  getUnrealizedFee()
absent   getLiquidBalance()  getLiquidAssets()  liquidBalance()  getTotalIdle()  totalIdle()  idle()
absent   getInstantWithdrawLimit()  getPendingWithdrawals()  totalPendingWithdrawals()  getPendingFees()
absent   getConfiguration()  getVaultConfiguration()  lastFeeUpdate()
absent   managementFee()  performanceFee()  feeRecipient()  getTotalAssetsInFuse()  getFuseLiquidity()
```

**OBSERVED:** the scan finds `getUnrealizedManagementFee()` — the control passes, so "absent" is a real
verdict for those exact signatures (it does **not** rule out a differently-named getter).

**B. Storage scan, slots 0..63, for words equal to bound / gap / idle / totalAssets / totalSupply:**

```
bound       -> slots NONE        gap         -> slots NONE        idle -> slots NONE
totalAssets -> slots NONE        totalSupply -> slots NONE
```

**INFERRED:** `totalSupply` is certainly stored, so its absence in slots 0..63 means the vault uses a
**namespaced (ERC-7201-style) storage layout** — the scan is therefore **inconclusive as a negative**, not
evidence that the gap is unstored. Recorded so it is not misread as a result.

**OBSERVED (same block, 26,733,366):** gap `24,873,020,107,062,967` vs
`getUnrealizedManagementFee()` `7,750,639,633,165,889` → **factor 3.21, still unequal** (S90/M-319 holds
with converged numbers). Also `maxWithdraw(treasury)` `31,405,545,306,193,678,726` **fell** 3.69e12 wei
while the bound stayed fixed — so the bound is not a fraction of NAV.

**M-319 status: identity still UNKNOWN.** Remaining cheap candidate that has *not* been excluded: a
per-config instant-liquidity allowance inside a namespaced slot. Excluding it needs the namespaced base,
i.e. the verified source of the Fusion vault — which is out of scope and cannot change payability.

---

## Verdict

No payable candidate. S28 verdict unchanged. The exit wall is still real, still ~7.5 % of LP, still
third-party, still non-payable; what changed this tick is that its **bound and every derived number now
carry a converged measurement instead of a 24-step artefact**.
