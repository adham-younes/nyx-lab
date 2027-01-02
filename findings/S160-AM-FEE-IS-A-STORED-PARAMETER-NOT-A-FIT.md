# S160 — the accrual coefficient is a STORED PARAMETER, not a fitted slope: `feeInPercentage = 30` (0.3000 %/yr on gross), read from the vault's own diamond slot; M-582 CONFIRMED and the record's last open hypothesis is closed

tick s133 · 2027-01-02T02:4xZ (sandbox clock) · post-window **READ-ONLY** · spans
`[26,761,584, 26,761,644]` (61 pins, 60 steps) and `[26,761,544, 26,761,644]` (100 steps) ·
`eth_call` + `eth_getStorageAt` + `eth_getBlockByNumber` + Sourcify v2 only · no transaction, no fork, no gate call

raw
- `findings/snapshots/s133-20270102T0241Z/am-management-fee-identity.txt`
- `findings/snapshots/s133-20270102T0241Z/am-mark-accrual-s133span.txt`
- `findings/snapshots/s133-20270102T0241Z/authority-probe.txt`
- `findings/snapshots/watch-s133-20270102T0241Z/` (alarm set)

harness new: `findings/harness/am-management-fee-identity.py <lo> <hi>` (`A` storage word → `feeAccount |
feeInPercentage | lastUpdateTimestamp`; `B` per-pin `fee == floor(gross·Δt·fee/denom)`; `C` per-block
floor-difference residual + Δt histogram; `D` the coefficient, the implied wei/s and the measured wei/s)

## 0. Why this measurement existed (the class, named before it was measured — rule 126)

S159 §4 left exactly one open hypothesis in the whole record, **M-582**, with a falsifier that requires an
**event**: *"at the next gross step (deposit / withdrawal / market mark) `d_ta/Δt` must step by exactly
`Δgross × 0.003 / 31,536,000` (95.13 wei/s per stETH), and `implied_gross − net ta` must jump by the same
`Δgross`."* Waiting for someone else's deposit is not a measurement plan — and it is **not the strongest
available test**, because the coefficient being tested (`0.3 %/yr`) is a **configuration value** of the vault,
not an emergent property. The deployed `PlasmaVaultFeesLib` was already in hand from S148's source read, so the
question became: **is the observed 191,143,182,082.6 wei/s the arithmetic consequence of a stored `uint16`?**

**Class C-133 (named before measuring):** *replace the fitted coefficient with the protocol's own parameter and
show the whole per-block series is the code's own formula to the wei.* Routes out of the property, enumerated:
(i) the fee storage word (`feeInPercentage`, `lastUpdateTimestamp`), (ii) the deployed formula in
`PlasmaVaultFeesLib.getUnrealizedManagementFee`, (iii) the identity `totalAssets = gross − unrealizedFee` from
the deployed `PlasmaVault.totalAssets()`, (iv) the observable series (`totalAssets`, `getUnrealizedManagementFee`
per block), and (v) the reconstruction `gross = totalAssets + unrealizedFee`. A formula that reproduces (iv)
from (i)+(ii)+(v) with residual 0 at every block leaves no room for a fitted coefficient.

## 1. OBSERVED — the deployed code and the storage word (provenance `match: match`, Sourcify v2)

`curl -s "https://sourcify.dev/server/v2/contract/1/0xb8a451107a9f87fde481d4d686247d6e43ed715e?fields=abi,compilation,sources"`
→ `PlasmaVault contracts/vaults/PlasmaVault.sol:PlasmaVault`, `match/creationMatch/runtimeMatch = match/match/match`,
97 ABI entries. Verbatim from the deployed sources:

```solidity
// contracts/vaults/PlasmaVault.sol
function totalAssets() public view virtual override returns (uint256) {
    uint256 grossTotalAssets = _getGrossTotalAssets();
    uint256 unrealizedManagementFee = PlasmaVaultFeesLib.getUnrealizedManagementFee(grossTotalAssets);
    if (unrealizedManagementFee >= grossTotalAssets) { return 0; }
    else { return grossTotalAssets - unrealizedManagementFee; }
}

// contracts/vaults/lib/PlasmaVaultFeesLib.sol
uint256 private constant FEE_PERCENTAGE_DECIMALS_MULTIPLIER = 1e4; /// @dev 10000 = 100 % (2 decimals)
function getUnrealizedManagementFee(uint256 totalAssets_) internal view returns (uint256) {
    PlasmaVaultStorageLib.ManagementFeeData memory feeData = PlasmaVaultLib.getManagementFeeData();
    uint256 blockTimestamp = block.timestamp;
    if (feeData.feeInPercentage == 0 || feeData.lastUpdateTimestamp == 0
        || blockTimestamp <= feeData.lastUpdateTimestamp) { return 0; }
    return Math.mulDiv(totalAssets_ * (blockTimestamp - feeData.lastUpdateTimestamp),
                       feeData.feeInPercentage,
                       365 days * FEE_PERCENTAGE_DECIMALS_MULTIPLIER);
}

// contracts/libraries/PlasmaVaultStorageLib.sol
struct ManagementFeeData { address feeAccount; uint16 feeInPercentage; uint32 lastUpdateTimestamp; }
bytes32 private constant PLASMA_VAULT_MANAGEMENT_FEE_DATA =
    0x239dd7e43331d2af55e2a25a6908f3bcec2957025f1459db97dcdc37c0003f00;
```

- **OBSERVED** — `eth_getStorageAt(0xb8a4…715E, 0x239dd7…3f00)` at head:

  ```
  word = 0x0000000000006b3740bb001ede48cff1afef35dd24ad9217c440289352a5b195
  feeAccount           = 0xde48cff1afef35dd24ad9217c440289352a5b195
  feeInPercentage      = 30          (uint16, 1e4 = 100 %)  ⇒ 0.3000 %/yr EXACTLY
  lastUpdateTimestamp  = 1798783163  = 2027-01-01T05:59:23Z
  ```

  The coefficient is **30/10000**, an integer, not a fit. `191,143,182,082.6 × 31,536,000 × 10⁴ / 30` is
  `2.009297e21` — and the reconstructed gross below is `2,009,297,130,052,411,047,709`.

## 2. OBSERVED (M-583) — the formula reproduces **every** block to 0 wei, and `gross` never moves

```bash
RPC=https://eth.drpc.org python3 findings/harness/am-management-fee-identity.py 26761584 26761644
# SELECTORS totalAssets=0x01e1d114 getUnrealizedManagementFee=0x3032403a  (keccak, computed locally)
```

- `getUnrealizedManagementFee()` is a **deployed getter** (selector `0x3032403a`, recomputed locally from
  `keccak("getUnrealizedManagementFee()")` — never hand-typed, memory rule), so the fee is readable directly
  and the net/gross gap does not have to be inferred.
- **61/61 pins**: `fee == floor(gross·Δt·30 / (31,536,000·10⁴))` with **residual 0**, where
  `gross = totalAssets + fee` and `Δt = block.timestamp − 1,798,783,163`.
- **`gross` is BIT-IDENTICAL at all 61 pins**: `2,009,297,130,052,411,047,709` wei; `d_gross = 0` on **60/60**
  blocks. So the fee accrues on a **frozen** gross and the net `totalAssets` decline is **exactly** the fee:
  `d_ta = −d_fee` on every block, which is the arithmetic reason S159's `d_ta/Δt` was constant across 194 blocks.
- **60/60 blocks**: the per-block Δ`fee` equals the **floor difference of the code's own formula**
  (`floor(gross·Δtₙ·f/D) − floor(gross·Δtₙ₋₁·f/D)`), residual **0**, with `dt_histogram=[(12, 60)]`. The
  `−2,293,718,184,991 / −2,293,718,184,992` alternation of S159/M-580 is therefore **the floor pattern of a
  single linear accumulator**, not a sampled rate — the two values differ by 1 wei because the floor moves.
- Measured span slope `(ta_lo − ta_hi)/Δt = 191,143,182,082.6 wei/s` over 720 s; **implied** slope from the
  stored parameter and the reconstructed gross `= 191,143,182,082.6 wei/s`; **ratio 1.000000000000**.
- S159/M-582's annual-% spread identity (rule 194) repeats on the new span: `annual_min 0.300002094`,
  `median 0.300002111`, `max 0.300002127`, `spread 113.014 ppb`, `outliers_gt_1ppm=0` =
  `100 × slope / ta` (rule 194).

## 3. INFERRED → OBSERVED upgrades and one numeric correction

- **S159's INFERRED** — *"the accrual is denominated in a GROSS while net `ta` falls"* — is now **OBSERVED**:
  the deployed `totalAssets()` subtracts the fee from `_getGrossTotalAssets()`, and the harness reconstructs a
  gross that is bit-identical across 61 pins while net falls. The "constant base over ≥194 blocks" of S159 is
  not a property of the accrual, it is a property of **no flow**: `d_gross = 0` is the measurement.
- **Numeric correction (S159 §4).** S159 wrote the implied-gross gap as `0.013813 stETH`. The **measured**
  unrealized fee at pin 26,761,584 is `14,113,247,992,251,695` wei = **0.014113248 stETH**, and gross
  `2,009.297130052411` vs net `2,009.283016804419` stETH. The two numbers are the **same quantity at two
  timestamps**: `14,113,247,992,251,695 − 13,813,000,000,000,000 = 300,247,992,251,695` wei
  `÷ 191,143,182,082.6 = 1,570.8 s ≈ 26 min` of accrual — i.e. S159 compared a gap at one timestamp with a
  gross implied at another. Rule 196.
- **M-582 → CONFIRMED**, and its original falsifier (*wait for the next gross step*) is **superseded**: the
  coefficient is a stored `uint16` whose value is `30`, and the whole per-block series is that parameter times
  a frozen gross to 0 wei. A deposit would now only re-test `d_gross ≠ 0` handling, not the coefficient.
- The **in-scope** consequence is only economic and already bracketed: the in-scope stETH treasury holds
  `2,844,611,436,591,447,877,984` of `181,806,589,281,648,310,317,722` shares (`1.564636 %`), so this fee
  takes `0.01564636 × 191,143,182,082.6 = 2.99e9 wei/s` of its claim and pays it to
  `0xde48cff1afef35dd24ad9217c440289352a5b195` — a **declared management fee**, authorized by the protocol,
  in the out-of-scope vault. Not a candidate, and it does not touch the 11 in-scope addresses.

## 4. Per-tick alarm set (rule 102 — executed, not assumed)

`import Crypto, requests` **absent again at container start (17th consecutive tick s117..s133)**; installed
before the set (`Crypto 4.8.1`, `requests 2.34.2`). Then, all five sub-probes `rc=0`:

- `bash findings/harness/standing-watch.sh s133` → `WATCH 0x19859ac | impl_drift=0 wiring_drift=0
  soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0`; pause **24/52 of 76**, `WIRING GREEN`;
  surplus `708.639481` / `898.585890` **byte-identical to s65..s132**; stETH `float 0.025635320984763933`
  **bit-identical to s129..s132** ⇒ no rebase since 26,757,377. Coverage `1.035265x / 1.000000x / 1.007649x /
  1.052678x`.
- `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` → `PARAM 0x19859b1 | keys=75 drift=1
  new=0`; the drift is the **already-recorded s130 fee move** (`9,271,774,321,361,920 → 7,368,655,560,654,280`,
  rule 180), **not** a new one.
- `python3 findings/harness/fee-event-series.py` → `FEE-SERIES 26761650 | withdraw_fee_moves=0 |
  request_fee_moves=0 | last_withdraw_move=26761323 | window=[26761572, 26761650] | events=0` — a **COUNT**:
  **0 moves over 78 blocks** ⇒ fee **0.736866 %** (`7,368,655,560,654,280`), set at **26,761,323**, has held
  **327 blocks**.
- **Authority probe DUE and RUN** (`withdraw-manager-authority.py`, pin `0x…` = 26,761,649, manager
  `0xad88f84c…ee79`): code **8,872 B**, three EIP-1967 slots **empty**, slots 0..47 **zero**, getter census
  still only `asset()` / `getWithdrawFee()` / `getSharesToRelease()` (all 24 other authority-shaped selectors
  `in_code=n` → `0x` revert), `updateWithdrawFee` → **role 902**, adminRole **100**, guardian **2**,
  grantDelay **0**, `canCall` + `hasRole` `[1,0]` for the setter EOA `0x6d3b…e6e6` **only** and `[0,0]` for all
  seven other probed accounts, `hasRole(100,·)` `[0,0]` ×8, **9 of 28** `PUSH4` role-gated ⇒ **no membership
  change, crawler not run** (rule 84). Byte-identical shape to s104/s120/s130.
- Bound re-pin trigger (S157/M-574): fee quiet, AM `totalSupply` constant, stETH `idle` unmoved ⇒
  `fee-edge-four-pool.py` deliberately **not** re-run (quote the count, not "unchanged", rule 146).

## 5. VERDICT

**NOT PAYABLE; S28 stands; the record now has ZERO open hypotheses.** M-582 was the last one and it is
**CONFIRMED** — not by a fitted slope and not by waiting for a deposit, but by reading the protocol's own
`uint16` out of its diamond slot and showing the deployed formula reproduces 60 consecutive blocks and 61 pins
to **0 wei** with a **frozen gross**. Every quantity read remains either in-scope lane state or the
out-of-scope AM vault's own `totalAssets` / `getUnrealizedManagementFee` / `totalSupply` / `balanceOf`.

## 6. METHOD (binding, extends the set to 196)

- (**195**) **A fitted coefficient is a hypothesis; a stored parameter is a measurement.** When a stream's rate
  is attributed to a protocol parameter, read the parameter from the deployed storage layout (the erc7201 slot
  is in the verified source) and check the *verbatim formula* against the series, instead of designing an event
  that would perturb the base. Here the standing falsifier ("wait for the next gross step") was **strictly
  weaker** than `eth_getStorageAt`, cost more ticks, and would have left the coefficient an inference even
  after it fired. Corollary: once the parameter is read, the per-block series must be floored **through the
  formula** (rule 193) — a per-second rate times Δt reproduces the trend, never the last wei, and the ±1 wei
  alternation of a linear accumulator is the floor, not two rates.
- (**196**) **A gap between an inferred gross and a measured net is a time-dependent quantity — compare it only
  at one timestamp.** `implied_gross − net ta` grows at exactly the accrual slope, so two "gaps" 1,570 s apart
  differ by `3.0025e14` wei, which reads like a 2 % model error and is not one. Before treating a discrepancy
  between two derived quantities as a model failure, print both at the **same block** — the reconciling
  interval here was `Δgap / slope = 26 min`.
