# S103 — the two S102 remainders are the management-fee share price, and the stETH withdraw fee is operator-settable (M-375, M-376)

Tick `s76`, 2026-12-30T01:4xZ (sandbox clock). Stage `post_window_readonly` (grant `G-5c3e21e6a836`
expired 2026-12-25T04:45Z).
**Read-only: `eth_call` / `eth_getBlockByNumber` / `eth_getTransactionReceipt` only. No transaction, no fork, no gate.**
Head during the tick: 26,739,906. RPC `https://eth.drpc.org` (archive).
Pins: model at **26,739,700** (same pin as S102/M-371..M-374), fee pins at 26,739,817 / 26,739,885 / 26,739,935.
Harness: `findings/harness/withdraw-ceiling-static-model.py` (corrected, see M-375) and
`findings/harness/fee-update-watch.py` (new, see M-376).
Raw: `findings/snapshots/s103-20261230T0141Z/` (`usdc-model.raw`, `usdt-model.raw`,
`steth-bound-newfee.raw`, `fee-pins.raw`, `fee-bisect.raw`).

Per-tick watch (`env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s76`):

```
WATCH 0x19804c2 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Coverage byte-identical to s65–s75 (stETH 1.035293x, weETH 1.000000x, USDC surplus 708.639481, USDT
898.585890). `pycryptodome` installed first (fourteenth tick in a row).

## M-375 (OBSERVED, wei-exact) — the 280 / 10,535-wei remainders are the management-fee share price

S102 predicted the inside `maxWithdraw` with `fs_mgmt = floor(F·(TS+10^off)/(TA_pub+1))` and was left
with **+10,535 wei (USDC)** and **+280 wei (USDT)** unexplained. The residual is not in the market leg:
it is the denominator of the management-fee share conversion. `_realizeManagementFee()` is:

```solidity
uint256 unrealizedFeeInUnderlying = getUnrealizedManagementFee();  // = F, priced on TA_pub = gross - F
PlasmaVaultLib.updateManagementFeeData();                          // zeroes the fee: lastUpdateTimestamp = now
uint256 unrealizedFeeInShares = convertToShares(unrealizedFeeInUnderlying);
```

`updateManagementFeeData()` (PlasmaVaultLib, 47-source build, Sourcify 5453398) only writes
`lastUpdateTimestamp`, so at the moment of `convertToShares(F)` the vault's `totalAssets()` is already
the **post-realization NAV** `gross = TA_pub + F`. The correct conversion is therefore
`fs_mgmt = floor(F·(TS+10^off)/(gross+1))`, not `/(TA_pub+1)`.

| pool | variant | `fs_mgmt` | predicted inside cap | observed | residual |
|---|---|---|---|---|---|
| USDC | pre-realization `/(TA_pub+1)` | 5,072,130,201 | 90,582,085,335 | 90,582,095,870 | **−10,535** |
| USDC | post-realization `/(gross+1)` | 5,070,400,485 | 90,582,095,870 | 90,582,095,870 | **0** |
| USDT | pre-realization `/(TA_pub+1)` | 844,816,286 | 17,203,643,391 | 17,203,643,671 | **−280** |
| USDT | post-realization `/(gross+1)` | 844,708,383 | 17,203,643,671 | 17,203,643,671 | **0** |

Command (the harness `model` mode re-bisects the ceiling and prints `residual`):

```
RPC=https://eth.drpc.org python3 findings/harness/withdraw-ceiling-static-model.py model USDC 26739700
RPC=https://eth.drpc.org python3 findings/harness/withdraw-ceiling-static-model.py model USDT 26739700
```

- OBSERVED: with the post-realization NAV both pools reproduce the bisected ceiling **to the wei**
  (`residual=0`, `predicted inside maxWithdraw == inside`).
- OBSERVED: the extra term the S102 model missed is exactly the fee fraction: `fs` falls by 1,729,716
  shares (USDC) / 107,903 (USDT), i.e. by `F/TA ≈ 3.4e-4` of the minted amount.
- INFERRED: each management-fee realization **under-mints** the protocol's own fee by `≈ F/TA` of the
  minted amount. At the pin that is 1,729,716 shares (USDC) and 107,903 shares (USDT), worth
  ≈19,490 wei-USDC (0.0195 USDC on a 167,535-USDC vault) and ≈1,199 wei-USDT at NAV/share. Direction:
  LPs keep it, the fee manager (protocol) is short it. It is not mintable, not repeatable at will (the
  fee accrues with time), and no third party loses value ⇒ **NOT PAYABLE**, recorded as an accounting
  quirk of the deployed build.
- This closes the last open UNKNOWN of M-373 (S102 item (a)).

## M-376 (OBSERVED) — the stETH withdraw fee is operator-settable, and it stepped today

M-356 read `getWithdrawFee()` = 10,410,065,415,962,150 and every tick since s71 called it "unchanged".
It is unchanged only on a plateau: it is a **stored, operator-writable** parameter.

```
       pin                fee         fee%                     idle              maxWithdraw                    bound
  26739817  10410065415962150     1.041007      2251443348425784830     31413693716380136372      2275127575314467793
  26739885  10831954427582520     1.083195      2251443348425784830     31413691242002068951      2276097937558129049
  26739935  10831954427582520     1.083195      2251443348425784830     31413689448974483863      2276097937558129049
```

Bisected to the block:

```
first_changed_block=26739885 fee_before=10410065415962150 fee_after=10831954427582520
block_ts=1798594643 txs=182
tx=0x56ac89fbf810615baa774fbb6113e277fe14380f9af5193d8cdb4e8f51b2c5ec from=0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6 sig=updateWithdrawFee(uint256) input=0xdaf635de...00267b9aebe11838
  status=0x1 logs=1
  log=0xad88f84c152f9a65f71472235f9e8f3f63abee79 topic0=0x9a1f74aeeb037eb3... data=0x...00267b9aebe11838
```

- OBSERVED: `0xdaf635de` = `updateWithdrawFee(uint256)`; the argument `0x267b9aebe11838` =
  **10,831,954,427,582,520**, exactly the new `getWithdrawFee()`; the emitted event `0x9a1f74ae` =
  `WithdrawFeeUpdated(uint256)`. Sender `0x6d3be3f86f…e6e6` (an operator/keeper, not the agent).
- OBSERVED: `idle` is **bit-identical** across the step (2,251,443,348,425,784,830), so the bound moved
  **only** because the fee moved: 2,275,127,575,314,467,793 → 2,276,097,937,558,129,049 (+9.7036e14).
- OBSERVED: at the new fee the M-361 identity still holds exactly — bisected bound
  **2,276,097,937,558,129,049** = `ceil(idle/(1−fee))`, residual **0**, 65 steps, `first_bad=…050`:

```
RPC=https://eth.drpc.org python3 findings/harness/steth-wall-fee-drift.py 26739935
```

- INFERRED: the stETH exit wall is **policy-driven**, not a constant of the deployment. M-361's
  "16th pin" was a plateau of a mutable parameter; the identity is fee-parametric and survives a fee
  change, so the formula (not the number) is the durable result.
- INFERRED: every future fee step silently moves the wall of a vault whose entire market leg is dead
  (M-350), so the per-tick read must include `getWithdrawFee()` and a re-bisect whenever it moves.
  A fee **cut** lowers the wall; a cut large enough to push the bound below `maxWithdraw` would turn
  the stETH leg from liquidity-bound into the same "pays above maxWithdraw" shape measured on USDC/USDT
  (M-371..M-373) — worth watching, no payability change today.
- Not a vulnerability: the parameter is operator-held, the change is visible on-chain with an event,
  and holders can exit at fair value under the published fee. **NOT PAYABLE**.

## Verdict

OBSERVED: watch green, both S102 remainders closed to residual 0, and the stETH wall re-derived
exactly under a fee that changed today. Verdict unchanged: **NOT PAYABLE** (S28 stands).

## METHOD (binding, extends the set)

- **(64)** A value that is "unchanged" across N samples is a **plateau**, not a constant — before
  making an identity depend on it, bisect its edges (M-376: 68 blocks after the 16th identical read).
- **(65)** When a wei-exact model leaves a small residual, close it by re-reading the mutator's
  **order of state changes** (here: the fee is zeroed before the fee-share conversion), never by
  fitting an extra term (M-375).
- **(66)** The default `RPC` in `pools-am-nav-probe.py` is `ethereum-rpc.publicnode.com`, which does
  **not** expose `debug_traceCall`; pass `RPC=https://eth.drpc.org` or every trace returns
  `-32601` while plain `eth_call` keeps working (cost one debugging cycle this tick).
