# S114 — tick s87: the per-lane instant-withdraw ceiling at one pin — the S94 fee identity holds on stETH only, the USDC wall has RETURNED, and USDT pays its whole maxWithdraw from markets (M-405)

Tick `s87`, 2026-12-30T05:4xZ (sandbox clock). Stage `post_window_readonly` (grant `G-5c3e21e6a836`
expired 2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md`).
**Read-only: `eth_call` / `eth_getStorageAt` only. No transaction, no fork, no gate operation.**
Head at tick: 26,741,104 (`0x1980968`); all bound reads at pin **26,741,102** (`0x1980966`), RPC
`https://eth.drpc.org`. New harness `findings/harness/fee-edge-four-pool.py`.
Raw: `findings/snapshots/s87-20261230T0541Z/{fee-edge-four-pool.raw,usdc-bound-confirm.raw}`,
`findings/snapshots/watch-s87-20261230T0541Z/{standing-watch.raw,weeth-bucket-words.raw}`.

## 0. Per-tick baseline (OBSERVED, all green)

```
WATCH 0x198096b | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH coverage=1.035293x rate=1.163512266976049285 | weETH 1.000000x | USDC surplus=708.639481 | USDT surplus=898.585890
PARAM 0x198096b | keys=75 drift=0 new=0
```

- fee at 26,741,099 = `10,831,954,427,582,520` (**fifth** identical read; plateau since 26,739,885);
  idle bit-identical `2,251,443,348,425,784,830`; bound `2,276,097,937,558,129,049` ⇒ no re-bisect.
- fee-edge (stETH): f* = `928,329,133,012,647,972` wad (92.832913 %), live fee 1.083195 % =
  **91.749718 pp below** ⇒ alarm not tripped.
- `weeth-bucket-word-watch.py` pins 26,700,102 / 26,721,102 / 26,741,102: slots 190..220 of the weETH
  AmmStorage **all zero at all three pins** (`nonzero -> NONE`, 31/31 each) ⇒ M-404's tripwire green.
- Authority probe **not run** this tick (last run s86, unchanged; brief schedules it "every few ticks").
  That is a deliberate omission, not a measurement: role 902 membership is UNKNOWN *as of s87*.

## 1. M-405 (OBSERVED) — one pin, four lanes, the largest non-reverting `IERC4626.withdraw(X)`

Method (one command, `RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26741102`):
for each lane `idle = asset.balanceOf(AM)`, `mw = AM.maxWithdraw(treasury)`, then bisect the largest
`X ∈ [1, mw]` for which `eth_call from=treasury to=AM withdraw(X, treasury, treasury)` does not revert
(monotone at a pin), and compare with S94/M-339's model `ceil(idle·1e18/(1e18−fee_global))`,
`fee_global = WithdrawManager.getWithdrawFee() = 10,831,954,427,582,520` (1.083195 %).

| lane | `idle` (asset units) | `mw` | `X_obs` largest OK withdraw | S94 model | residual `X_obs−model` | failure at `X_obs+1` |
|---|---|---|---|---|---|---|
| stETH | `2,251,443,348,425,784,830` (2.251443) | `31,413,647,348,686,785,997` (31.413647) | **`2,276,097,937,558,129,049`** | `2,276,097,937,558,129,049` | **0** | `BALANCE_EXCEEDED` |
| weETH | `0` | `0` | `0` | `0` | 0 | n/a (no shares, no idle) |
| USDC | `11,267,987,135` (11,267.987135) | `90,582,019,196` (90,582.019196) | **`11,267,988,620`** (11,267.988620) | `11,391,378,023` | **−123,389,403** (−123.389403) | `ERC20: transfer amount exceeds balance` |
| USDT | `11,111,648,450` (11,111.648450) | `17,203,297,542` (17,203.297542) | **`17,203,297,542` = mw** | `11,233,327,340` | **+5,969,970,202** (+5,969.970202) | none — `mw` itself is payable |

- **stETH — the S94 identity re-proves at a third independent pin, residual exactly 0.** `X_obs` equals
  the model to the wei, `X_obs+1` reverts `BALANCE_EXCEEDED`; the implied fee back-solved from
  `X_obs` is `10,831,954,427,582,521` = `fee_global + 1` wei (a 1-wei ceiling artefact, not a second
  fee). So on this lane the ceiling is the AM vault's own fee arithmetic over its own idle balance.
- **weETH — nothing to bound**: `idle = 0`, `mw = 0` (the treasury holds 0 weETH shares); consistent
  with S113/M-404 (the weETH AM leg is empty and no writer exists for the bucket terms).
- **USDC — the wall is back and it is idle-bound, not fee-bound.** `withdraw(mw)` **reverts**
  (`ERC20: transfer amount exceeds balance`), so the treasury's whole `maxWithdraw` (90,582.019196 USDC,
  = its full share NAV: `nav = 90,582.0191965534`) is *not* instantly withdrawable at this pin.
  The largest payable amount is `11,267,988,620` = `idle + 1,485` **raw units (0.001485 USDC)** ⇒
  instant market liquidity behind the fuses ≈ **dust**; the global withdraw fee plays no part in this
  revert (an ERC-20 balance failure, not `BALANCE_EXCEEDED`), so the S94 model *overstates* the USDC
  ceiling by 123.389403 USDC. The payable ceiling is **12.439543 % of `mw`**.
- **USDT — no wall**: `withdraw(mw)` succeeds at the *whole* share NAV, which is `6,091.649092 USDT`
  above the vault's own token balance ⇒ the vault sources that difference from markets inside the
  same call. The S94 model therefore *understates* the USDT ceiling by 5,969.970202 USDT and the
  crossing f\* (35.41 %) is moot: the ceiling is the share cap, not the fee wall.

## 2. INFERRED — why the identity is lane-specific, and what it does and does not license

- The `ceil(idle/(1−fee))` form is the *vault's own* transfer arithmetic over its own token balance
  (S94's conclusion). It can only bind when (i) the vault charges an exit fee and (ii) the vault has
  no synchronous market source. The stETH `fusnstETH` BaseV1 vault satisfies both at this pin; the
  Legacy (`sUSDe`-era) Fusion PlasmaVaults do not: USDC charges no visible exit fee on `withdraw`
  (the burn for `X_obs` is `999,978,296,390` shares, versus `convertToShares(X_obs) = 999,994,252,079`
  — `1.6e−5` **fewer**, not the `1.0832 %` *more* a fee would require) and both Legacy vaults can pull
  from markets synchronously.
- Cross-check of the same claim from the M-362 side: S99 measured at 26,739,510 that **both** Legacy
  lanes paid their whole `maxWithdraw` ("no instant wall"). At 26,741,102 — 1,592 blocks later — the
  USDC lane again refuses its own `maxWithdraw`. So the USDC flip has oscillated **both ways**: the
  M-362 dating (market liquidity behind one fuse) is corroborated, and its *magnitude* at this pin is
  measured: `+1,485` raw units of instant market liquidity, i.e. essentially zero.
- **What this does not license**: an exit-DoS or mispricing claim. IPOR prices its own AM leg at
  `maxWithdraw` (S98/M-357); the fact that a third-party vault will refuse that `maxWithdraw` is a
  property of a contract that is both **out of scope** and already covered by S24/M-074, S95/M-343,
  S99/M-357, M-362. It is a liveness description of the third party, not a value discrepancy inside
  IPOR's accounting. **NOT PAYABLE. S28 stands.**

## 3. Method notes (extends the set)

- (**88**) **a proven identity is proven for the object it was measured on, not for its class** — S94's
  `ceil(idle/(1−fee))` was reproduced three times *on the stETH BaseV1 vault* and silently assumed
  pool-agnostic; measured on the Legacy Fusion vaults it misses by −123.39 USDC (+123.39 for USDT) and
  the failure *mode* differs (`ERC20: transfer amount exceeds balance` vs `BALANCE_EXCEEDED`). Re-run a
  shared economic identity per lane before quoting it in a report.
- (**89**) **`maxWithdraw` can exceed what `withdraw(maxWithdraw)` actually pays** — here by 79,314.03
  USDC (87.56 % of the reported cap). Any "exit bound = maxWithdraw" statement (S99's "no wall") is a
  *pin-local* fact; assert it with `withdraw(mw)` succeeding, never by reading `mw`.
- Harness `findings/harness/fee-edge-four-pool.py` (4 lanes × ~47–77 bisection calls ≈ 7 s at drpc;
  single JSON-RPC calls, batch is still 403 on drpc — rule 85).

## 4. Queued (s88)

(a) structure + parameter + fee + fee-edge watches each tick; (b) authority probe (role 902 membership /
delays / setter EOA) — **due**, skipped at s87; (c) the freeze class stays CLOSED (S32 + S113), do not
re-measure before ~50k blocks; (d) new classes must be NAMED first. Do NOT re-open: S114/M-405,
S113/M-403..M-404, S112/M-400..M-402 (+ s85 addendum M-406..M-409), S111/M-398..M-399,
S110/M-396..M-397, S109/M-393..M-395, S108/M-391..M-392, S107/M-387..M-390, S106/M-383..M-386,
S105/M-379..M-381, S104, S103, S102, S101, S100, S99, S98, S97, S96, S95, S94, S87, S85, S83, S82,
S32/M-103..M-107, M-303, S28.
