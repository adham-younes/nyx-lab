# S125 — the per-block fee drag is a FAMILY property with TWO rates (0.30 %/yr stETH, 1.00 %/yr stables), and it is now OBSERVED through a getter, not inferred

tick s98 · 2026-12-31T03:0xZ (sandbox clock) · post-window **READ-ONLY** · pins 26,743,088 /
26,747,459 / 26,747,465 / 26,747,467 · no transaction, no fork, no gate call

raw
- `findings/snapshots/s98-20261231T0303Z/am-vault-fee-drag.txt` (§1–§2, harness `am-vault-fee-drag.py`)
- `findings/snapshots/s98-20261231T0303Z/fee-drag-rates.txt` (§3, arithmetic on §1–§2 + S124)
- `findings/snapshots/s98-20261231T0303Z/am-fee-getter-probe.txt` (§4a)
- `findings/snapshots/s98-20261231T0303Z/am-fee-getter-family.txt` (§4b)
- `findings/snapshots/s98-20261231T0303Z/{watch,param,fee,fee-edge,per-lane,prereg-check,freeze-check,authority}.txt` (§5)

harness new: `findings/harness/am-vault-fee-drag.py [head] [--n 8]`

## 0. Why this measurement existed

S124/M-442 measured a constant `-2,291,103,532,368 wei/block` decline of `totalAssets` on the **stETH**
AM vault over seven non-rebase blocks and annualised it to **0.3000258 %/yr**, with the identity
("this is a fee") left **INFERRED** because "no fee getter exists (S91)". One vault is not a family,
and an inferred identity is not a measurement, so this tick tested both halves:
*does every IPOR AM vault show the drag, at the same rate, and can the fee be read directly?*

## 1. OBSERVED (M-444) — all four non-empty AM vaults show a per-block decline of `totalAssets` with `totalSupply` bit-constant; the weETH vault is EMPTY, not unmeasured

```bash
RPC=https://eth.drpc.org python3 findings/harness/am-vault-fee-drag.py --n 8
# head 26,747,468, pin 26,747,467, pins 26,747,458..26,747,465
```

| vault | `totalAssets` at 26,747,458 | step / block | shape (7 deltas) | `totalSupply` moved |
|---|---|---|---|---|
| stETH `0xB8a4…715E` | 2,008,073,417,069,275,472,585 | **−2,292,329,142,057** | 2 values (−…057 ×4, −…056 ×3) | no |
| USDC `0x43Ee…7cA2` | 167,545,572,585 (6 dp) | **−638** | 2 values (−638 ×5, −637 ×2) | no |
| USDT `0xAbAb…8E3e` | 73,517,747,190 (6 dp) | **−280** | 2 values (−280 ×5, −279 ×2) | no |
| DAI `0x20e9…ac44` | 6,434,252,375,842,189,152,651 | **−24,488,298,279,379** | **1 value (7/7)** | no |
| weETH `0x087b…a860` | 0 | — | — | code **22,333 B**, `asset()` = `0xCd5f…b7ee` (weETH), `totalSupply` = 0 |

The two-value shapes are **integer rounding of a 6-decimal asset** (638/637, 280/279), not a step: the
18-decimal vaults are single-valued (DAI 7/7; stETH's two values differ by 1 wei). The weETH vault is
`EMPTY_VAULT` — code present, `asset()` decodes, supply zero — so **no drag can exist there**; that is a
real state, not a failed read (rule 102), and it matches the standing watch (`weETH AM=0.000000000000000000`).

## 2. OBSERVED (M-445) — the step is exactly proportional to `totalAssets`, so it is a RATE, not a markdown

Two windows on the same vault, **4,377 blocks apart**:

| pin | step / block | `totalAssets` | rate = step/assets |
|---|---|---|---|
| 26,743,088 (S124/M-442) | −2,291,103,532,368 | 2,006,989,553,557,853,307,390 | 1.141562261e−09 |
| 26,747,465 (this tick) | −2,292,329,142,057 | 2,008,073,417,069,275,472,585 | 1.141556440e−09 |

The step grew ×1.000535 while `totalAssets` grew ×1.000540 — the **rate is invariant to 5.1e−6
relative** across 4,377 blocks. A market markdown or a one-off write would not be proportional to
`totalAssets` to 5 ppm; a per-block fee on `totalAssets` must be. This is the discriminator that
M-442 did not have.

## 3. OBSERVED (M-446) — the family has TWO rates: 0.300001 %/yr (stETH) and ~1.00 %/yr (USDC, USDT, DAI)

```bash
python3 - <<'EOF'   # arithmetic over §1–§2, blocks/yr = 7,200 x 365 = 2,628,000
EOF
```

| vault | rate / block | %/yr | ratio to the nearest round rate |
|---|---|---|---|
| stETH | 1.141556e−09 | **0.300001** | ×1.000003 of **0.3 %/yr** |
| DAI | 3.805928e−09 | **1.000198** | ×1.000198 of **1.0 %/yr** |
| USDC | 3.807919e−09 | 1.000721 | ×1.000721 of 1.0 %/yr (6-dp rounding) |
| USDT | 3.808604e−09 | 1.000901 | ×1.000901 of 1.0 %/yr (6-dp rounding) |

DAI (18 dp) is the cleanest witness: **1.000198 %/yr**, i.e. a 1 %/yr management fee to 2e−4. The two
6-dp vaults sit 0.07–0.09 % above 1 %/yr, which is exactly the quantisation of a sub-unit step
(637.8 and 279.8 units/block). So: **0.3 %/yr on the stETH vault, 1 %/yr on the USDC/USDT/DAI vaults.**
S124/M-442's "0.3000258 %/yr" is therefore **vault-specific, not a family constant** — the family
statement is the *shape* (a constant per-block drag proportional to assets), not the number.

## 4. OBSERVED (M-447) — the fee is directly readable: `getUnrealizedManagementFee()` exists, and its step equals the `totalAssets` step wei-for-wei in all four vaults

S91 recorded "no fee getter exists", which forced M-442 to leave the identity INFERRED. A 12-selector
census on the stETH vault finds one (`findings/snapshots/s98-20261231T0303Z/am-fee-getter-probe.txt`):
`getUnrealizedManagementFee()` = **`0x3032403a`**, returning 6,913,664,692,442,902 at 26,747,459 and
6,927,418,667,295,242 at 26,747,465. The other eleven candidates
(`unrealizedManagementFee()`, `managementFee()`, `getManagementFee()`, `performanceFee()`,
`getPerformanceFee()`, `highWaterMark()`, `getHighWaterMark()`, `getAccruedManagementFee()`,
`accruedManagementFee()`, `feeManager()`, `getFeeManager()`) all REVERT — so this is one getter, not a
name guess that happened to land.

Family check over the same 6 blocks (`am-fee-getter-family.txt`):

| vault | fee at 26,747,459 | fee at 26,747,465 | Δfee / 6 blocks | −Δ`totalAssets` / block | equal |
|---|---|---|---|---|---|
| stETH | 6,913,664,692,442,902 | 6,927,418,667,295,242 | 2,292,329,142,056.7 | 2,292,329,142,056.7 | **yes** |
| USDC | 62,143,685 | 62,147,512 | 637.8 | 637.8 | **yes** |
| USDT | 11,578,630 | 11,580,309 | 279.8 | 279.8 | **yes** |
| DAI | 1,272,436,466,894,809,150 | 1,272,583,396,684,485,424 | 24,488,298,279,379.0 | 24,488,298,279,379.0 | **yes** |
| weETH | 0 | 0 | 0 | 0 | empty vault |

⇒ **M-442's identity is now OBSERVED, not INFERRED**: `totalAssets` declines by exactly the accrual of
`unrealizedManagementFee` (which is a subtraction term in the Fusion `totalAssets` formula,
S104/M-377). No fee is minted as shares inside this window (`totalSupply` constant), so the accrual is
carried as an unrealized liability.

## 5. Alarm set, both armed falsifiers, and the s98 authority probe — all green, nothing changed

```bash
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s98
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-threshold.py
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26747458
RPC=https://eth.drpc.org python3 findings/harness/steth-rebase-prereg.py check
RPC=https://eth.drpc.org python3 findings/harness/freeze-margin-rebase-step.py check
RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py
```

* `WATCH 0x1982243 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0
  emerg_not_owner=0`, six sub-scripts `rc=0`, 24 paused / 52 not-paused of 76, WIRING GREEN;
  coverage stETH 1.035286x, weETH 1.000000x, USDC surplus 708.639481, USDT 898.585890 (byte-identical
  to s65..s97).
* `PARAM 0x1982243 | keys=75 drift=0 new=0`.
* fee `11,011,733,042,269,290` — **10th** identical read (plateau since the s76 step at 26,739,885);
  idle 2,225,970,955,420,390,693 bit-identical, bound 2,250,755,676,068,630,790 ⇒ no re-bisect.
* fee-edge: `f* = 929,154,997,749,703,682` (92.9155 %), live 1.1012 % ⇒ 91.81 pp below; ALARM only if
  live ≥ f*.
* per-lane at 26,747,458: stETH residual 0 (liquidity-bound), USDC `mw-payable` 90,586,629,715, USDT
  `mw-payable` 17,204,013,891, weETH 0/0/0 — modes identical to s89..s97.
* **falsifier 1** `steth-rebase-prereg.py check` @ 26,747,459: shares/idle/rate/fee all SAME as pre_pin
  26,746,657, identity residual 0, **zero** `TokenRebased` in the window ⇒ **`FLAT_CONSISTENT`**, due
  window [26,750,228, 26,750,277] (2,769..2,818 blocks away). The prereg was **not** re-recorded (rule 98).
* **falsifier 2** `freeze-margin-rebase-step.py check` @ 26,747,461: buckets bit-identical, identity
  residual 0, zero `TokenRebased` ⇒ **`FLAT_CONSISTENT`**. Not re-recorded.
* **authority probe (due s98)** `withdraw-manager-authority.py` @ 26,747,460: **byte-identical to the
  s95 snapshot except the block number** (`diff` empty after normalising `block=`). Manager
  `0xad88…be79`, 8,872 B, EIP-1967 impl/admin/beacon all empty, fee setter = EOA `0x6d3b…e6e6`
  (`canCall` `[1,0]`, `hasRole(902)` member=1), role 902 admin=100 / guardian=2, `getTargetFunctionRole`
  gated **9 of 28** PUSH4 constants — unchanged ⇒ **no crawler** (rule 82 gate not tripped).

## 6. What this does and does not change

* **NOT PAYABLE. S28 stands.** A management fee the vault charges its own LPs is disclosed behaviour of
  the third-party Fusion vault; the IPOR side reads the same number down through `convertToAssets`
  (S124/M-440: `maxWithdraw == convertToAssets` at three pins), so there is no stale book, no
  mispricing and no transfer of value across the IPOR boundary.
* It **does** quantify the AM leg's decay: the IPOR treasury's claim on the stable vaults shrinks
  **1 %/yr** and on the stETH vault **0.3 %/yr**, before whatever yield the Fusion strategies earn.
  That is the correct figure to use if a future class needs "how fast does the AM leg bleed".
* It **closes** S124 §8.3 (the open cheap item) and the §4 UNKNOWN "no fee getter exists" for the AM
  vaults. It does **not** touch the freeze class (CLOSED: S32 + S113 + S123 + S124) nor the 26,743,087
  event's share-invariant residual of −799,106,176,484,444,557,432 shares, which remains **UNKNOWN**.

## 7. Next (s99)

(a) both armed falsifiers in **wall clock** — due on chain 2026-12-31T12:21:47Z..12:23:11Z; before that
absence is `FLAT_CONSISTENT`; if the wall window closes with no event run
`RPC=https://rpc.mevblocker.io CHUNK=9000 python3 findings/harness/steth-rebase-locate.py 26743087 <head>`
**before** any "late" language; (b) per-tick alarm set (all five green at s98); (c) second clock
`lido-oracle-clock.py` (~40 s); (d) authority probe next due **s101** (3-tick cadence from s98);
(e) freeze class stays CLOSED; (f) any NEW class must be NAMED first (structure S106, economics
S108..S110, governance S112). Do **not** re-open S125/M-444..M-447, S124/M-440..M-443,
S123/M-437..M-439, S122/M-432..M-436, S121/M-428..M-431, S120/M-424..M-427, S119/M-423,
S118/M-420..M-422, S117/M-416..M-419, S116/M-412..M-415, S115/M-410..M-411, S114/M-405,
S113/M-403..M-404, S112/M-400..M-409, S111/M-398..M-399, S110/M-396..M-397, S109/M-393..M-395,
S108/M-391..M-392, S107/M-387..M-390, S106/M-383..M-386, S105/M-379..M-381, S104, S103, S102, S101,
S100, S99, S98, S97, S96, S95, S94, S87, S85, S83, S82, S32, M-303, S28.
