# S152 — market B is measured UNREACHABLE with residual +0 while it holds the vault's entire market position, and the reachability set is now {A observed, C observed, B never}

Tick s125, 2027-01-02T00:0xZ start (sandbox clock), head at start **26,760,107** (`0x19856ab`).
Read-only (`eth_call` only in this tick's unit; `eth_getLogs` for the fee series). **No transaction was
sent.** Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z;
`findings/RENEWAL-REQUEST.md`).

Labels: **OBSERVED** = reproduced by the printed command; **INFERRED** = derived with the derivation
shown; **HYPOTHESIS** = not established; **UNKNOWN** = not measured.

**Result in one line.** At two pins where the vault's market position sat **entirely in market B**
(153,976,980,820 and 153,979,733,990 wei USDC) and markets A and C were **dust and zero**, the treasury's
maximum payable withdraw was `idle + posA` — **residual +0**, with `posA = 4,251` and `1,259` wei — while
`maxWithdraw` advertised **90,594,827,725** (87.56 % more than the vault could pay). Market **B** has now
been measured **unreachable** at the exact pins where it is the only material venue; market **C** was
measured **reachable** at two independent pins with residual inside its own accrual band. The reachability
set is therefore **{A observed, C observed, B never observed}**, and "the reachable venue is the largest
position" is **FALSIFIED**. **NOT PAYABLE; S28 stands** — the vault `0x43Ee..7cA2` is not one of the
in-scope addresses and every state change on it is the operator's own `execute`.

---

## 0. Environment and alarm set (partial this tick — recorded as not measured, never flat)

- **OBSERVED (environment)** — `python3 -c "import Crypto, requests"` failed for **both** at tick start
  (**9th** consecutive tick, s117..s125); installed (`pip install pycryptodome requests` → Crypto 4.8.1).
- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` →
  `PARAM 0x19856c8 | keys=75 drift=1 new=0`, the drift being the **fee** (below). No new key.
- **OBSERVED** — `python3 findings/harness/fee-event-series.py` (advances the cursor) →
  `FEE-SERIES 26760904 | withdraw_fee_moves=4 | request_fee_moves=4 | last_withdraw_move=26760429 |
  window=[26755503, 26760904] | events=8`. Quoted as a **count** (rule 146): the fee moved **4 times**
  since s124, not "unchanged".
- **NOT MEASURED at s125** (recorded, never as flat): `standing-watch.sh` (the 76-selector pause matrix,
  impl/wiring drift, SOAP terms, legacy surplus), the per-lane bound row, stETH drift, the second clock,
  the two fee sub-spans. The authority probe is next due **s127** (3-tick cadence from s124).

### 0.1 The fee moved 4 times, and every forward number computed at 0.833006 % is superseded

```
26760130 REQ_FEE tx=0x38704ee2..5746 from=0x6d3b..e6e6 nonce=27408 value_after=7818791553749430 = 0.781879 %
26760131 WD_FEE  tx=0xfd1b0214..20ca from=0x6d3b..e6e6 nonce=27409 value_after=7818791553749430 = 0.781879 %
26760428 REQ_FEE tx=0x56dda039..928b from=0x6d3b..e6e6 nonce=27416 value_after=7596474129096220 = 0.759647 %
26760429 WD_FEE  tx=0x9dca9f61..3214 from=0x6d3b..e6e6 nonce=27417 value_after=7596474129096220 = 0.759647 %
```

- **OBSERVED** — `getWithdrawFee` at the `PARAM` pin is **7,596,474,129,096,220** = **0.759647 %**, down
  from 0.833006 % (s123/M-544) and 0.927177 % (the value that served s117..s122). Four moves, all from the
  same operator EOA, each pair (request fee, withdraw fee) one block apart. **INFERRED** — any `f*`,
  `bound`, or fee-dependent model number computed before 26,760,429 is stale; do not quote it forward.

---

## 1. The unit: is market B reachable? (the last unnamed venue of the reachability set)

`findings/harness/usdc-payability-identity.py` bisects `max_payable` (largest non-reverting
`withdraw(amount, treasury, treasury)`) at a pin and decomposes it against the **four** terms:
`idle = USDC.balanceOf(vault)`, `posX = floor(shares(vault,X) * totalSupplyAssets(X) / totalSupplyShares(X))`
for X in {A, B, C}. Command (one line, per pin set):

```
RPC=https://eth.drpc.org python3 findings/harness/usdc-payability-identity.py 26753742 26754742
```

Raw output → `findings/snapshots/s125-20270102T0007Z/payability-Bwindow.txt`,
`.../payability-Cwindow.txt`, `.../payability-26742182.txt`.

### 1.1 OBSERVED — six pins, the same probe, all four terms

| pin | idle | mw | posA | posB | posC | max_payable | max_payable−(idle+posA) |
|---|---|---|---|---|---|---|---|
| 26,742,182 | 11,268,006,685 | 90,584,517,093 | 123,158,939,360 | 4,955 | 30,789,734,840 | **90,584,517,093** (=mw) | −43,842,428,952 |
| 26,749,000 | 11,268,586,860 | 90,589,974,155 | **1,718** | 138,568,717,191 | 15,396,517,267 | 26,665,115,261 | **+15,396,526,683** |
| 26,750,000 | 11,268,586,860 | 90,589,626,210 | **1,718** | 138,570,345,506 | 15,396,705,828 | 26,665,296,588 | **+15,396,708,010** |
| 26,752,000 | 11,269,194,346 | 90,591,895,985 | 123,177,430,603 | 5,410 | 30,794,358,510 | **90,591,895,985** (=mw) | −43,854,728,964 |
| **26,753,742** | 11,269,419,830 | 90,594,827,725 | **4,251** | **153,976,980,820** | **0** | **11,269,424,081** | **+0** |
| **26,754,742** | 11,269,791,595 | 90,596,043,547 | **1,259** | **153,979,733,990** | **0** | **11,269,792,854** | **+0** |

- **OBSERVED (B unreachable, residual +0)** — at **26,753,742** and **26,754,742** the vault held
  **153,976,980,820** / **153,979,733,990** wei of claim in market **B**, **nothing** in market C, and
  **4,251** / **1,259** wei in market A. `maxWithdraw` advertised **90,594,827,725** /
  **90,596,043,547**, i.e. **79,325,403,644** / **79,326,250,693** more than the vault could actually pay
  (**87.56 %** of `mw` at both pins, computed from the printed numbers). The bisected payable limit was
  **`idle + posA` to the wei** — not `idle + posA + posB`, not `idle + posB`. B contributed **exactly 0**.
- **OBSERVED (C reachable, residual inside its own accrual band)** — at **26,749,000** and
  **26,750,000**, with A at dust (1,718) and B at 138.5 M, the payable limit was
  `idle + posC + eps` with `eps` = **11,134** and **3,900** wei (residual vs `idle+posA+posC` =
  **+9,416** and **+2,182**). s124/M-552's single C datum is therefore **reproduced at a second pin**.
- **OBSERVED (control, mw binds)** — at 26,742,182 and 26,752,000 the vault held **123.16 M / 123.18 M**
  in market A, `mw` (90.58 M) was **below** `idle + posA`, so the withdraw cap bound and the probe can say
  nothing about venue reachability at those pins. They are printed to show the probe **does not** invent a
  venue answer when the cap hides it.

### 1.2 INFERRED — what the six pins establish

1. **"Reachable venue = largest position" is FALSIFIED.** At 26,753,742 and 26,754,742 the largest venue
   (B, 154 M) was unreachable and the reachable venue (A) held **4,251 / 1,259 wei** — three orders of
   magnitude below the position it could not reach.
2. **The reachability set is complete on the observed pins**: A observed reachable (26,753,742,
   26,754,742 residual +0; 26,755,286 per s124/M-553), C observed reachable (26,749,000, 26,750,000),
   **B never observed reachable** at any pin where the test condition held. It is *not* a claim that B can
   never be reachable — the selector is **UNKNOWN** and vault-internal (see 2).
3. **`eps` is an accrual on the reachable venue, and it floors to 0 on a dust position** (rule 177):
   `eps` = 3,900..11,134 on a 15.4e9 position (~2.5e-7, ≈22 blocks of interest) and **exactly 0** on a
   4,251-wei position. `eps` must be quoted with the position size it describes, never as a constant.
4. **`mw` is not a solvency measure for this treasury.** The in-scope `AmmTreasuryUsdc` (0x1370..7Dc9) is
   the withdrawer; `maxWithdraw` on the vault over-reports the treasury's real exit by up to **87.56 %** at
   these pins. This is the same shape already recorded for stETH (S94/S145: `maxWithdraw` over idle), and
   it does not by itself constitute a payable in-scope bug.

### 1.3 UNKNOWN (explicitly not closed)

- **Which venue the withdraw path will reach at a given block** — vault-internal, out of scope, and "last
  touched" was already FALSIFIED at s124. Do not narrate it. The only rule that survives measurement is
  the disjunction: `max_payable = min(mw, idle + pos_v + eps)`, `v ∈ {A, B, C}`, one venue per pin.
- **Whether B is reachable at any historical block** — not measured. The test condition (B large, A and C
  dust, `mw > idle + posA + posC`) held at exactly two pins in the window scanned, and both said no.

---

## 2. Verdict

**NOT PAYABLE; S28 stands.** Every number above is a read of the **out-of-scope** PlasmaVault
`0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2` and out-of-scope Morpho Blue markets; no permissionless
route to change the reachable venue was found or is claimed, and no in-scope contract's behaviour moves
with the venue selection. Nothing in this tick adds an in-scope attack path.

## 3. Method rules added (binding, extends the set to 177)

- **(176) An unreachable venue is only measurable where the other venues are dust.** If `mw` binds below
  `idle + posA`, the bisect cannot see past the cap and any venue claim from that pin is an artefact of
  the cap, not a measurement of reachability. Print `mw − max_payable` next to every decomposition: when
  it is 0 the pin is a **control**, not evidence, and the tick must say so before it quotes a venue.
- **(177) A residual band is a function of the magnitude of the term it describes.** The same in-call
  accrual term read **+0** on a 4,251-wei position and **+9,416** on a 15.4e9 position. Quote `eps` with
  the position size, and never carry a band measured on one venue to another.
