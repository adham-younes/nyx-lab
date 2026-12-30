# S99 — the four instant-withdraw bounds over time, the stETH ceiling vs the fee, and the cause of the USDC flip

Tick `s72`, 2026-12-30T00:2xZ (sandbox clock). Stage `post_window_readonly` (grant expired 2026-12-25T04:45Z).
Read-only: `eth_call` / `eth_getBlockByNumber` only. **No transaction, no fork, no gate operation.**
Pin A: **block 26,739,510** (`0x1980336`), RPC `https://eth.drpc.org`. Pin B: **26,739,308** (`0x198026c`).
Harness: `findings/harness/am-leg-accounting.py`, `findings/harness/steth-wall-fee-drift.py` (new),
`findings/harness/usdc-wall-flip-bisect.py` (new).
Raw: `findings/snapshots/s72-20261230T0022Z/{am-leg-accounting.raw,steth-wall-fee-drift.raw,usdc-wall-flip.raw,flip-block-26739308.json}`.

Per-tick watch (one command, `env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s72`):

```
WATCH 0x1980338 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Coverage byte-identical to s65–s71 (stETH 1.035293x, weETH 1.000000x, USDC surplus 708.639481, USDT 898.585890).
`pycryptodome` installed first (tenth tick in a row).

## M-360 (OBSERVED) — the four bounds re-measured 72 blocks later: three unchanged, one drifted by 1.67e-10 DAI

`am-leg-accounting.py 26739510`, same method as S98 (width-1 bisection on `withdraw` from=treasury).

| vault | pin 26,739,438 (s71) | pin 26,739,510 (s72) | drift | bound/maxWithdraw |
|---|---|---|---|---|
| USDC | bound := maxWithdraw 90,581,698,657 (**no wall**) | bound := maxWithdraw 90,581,673,831 (**no wall**) | n/a (both open) | 1.000000 |
| USDT | bound := maxWithdraw (**no wall**) | bound := maxWithdraw 17,203,402,556 (**no wall**) | n/a (both open) | 1.000000 |
| DAI | 2,634,863,864,096,944,682,594 | **2,634,863,864,097,111,525,652** | **+166,843,058 wei (1.668e-10 DAI)** | 0.423982 (unchanged to 6 dp) |
| stETH | 2,275,127,575,314,467,793 | **2,275,127,575,314,467,793** | **0** | 0.072425 |

- OBSERVED: stETH `idle` is **2,251,443,348,425,784,830 at both pins** — bit-identical, i.e. no stETH moved
  into or out of the vault in 72 blocks, and the fee is still `10,410,065,415,962,150`. The stETH bound is
  therefore *frozen* while the fee is frozen; the movement in S98/M-356 was the fee, not a flow.
- OBSERVED: DAI `idle` is also bit-identical across the two pins (1,075,031,521,067,770,857,853), so the
  +166,843,058 wei drift is **market-side liquidity**, not idle: `bound − idle` went from
  1,559,832,343,029,173,824,741 to 1,559,832,343,029,340,667,799.
- OBSERVED: USDC and USDT both pay their whole `maxWithdraw` at this pin (no instant wall), i.e. M-357's
  "OK at 26,739,438" was not a one-block artefact — the open state persists at least 72 blocks.
- INFERRED: the DAI drift rate (~2.3e-12 DAI/block at this sample) is interest accrual inside the third-party
  markets behind the fuses, not a rebalancing event; a single 72-block delta cannot separate the two, so this
  stays INFERRED and the next tick should date it the way M-362 dates the USDC flip.

## M-361 (OBSERVED) — the stETH ceiling tracks the withdraw fee 1:1; `idle` is the only other term

`steth-wall-fee-drift.py` re-measures the bound by width-1 bisection at three pins spanning the three fee
values M-356 found, with `idle` identical at all three (so the fee is the only variable):

| pin | `getWithdrawFee()` | fee % | idle | maxWithdraw | measured bound | `ceil(idle/(1−fee))` | residual | steps |
|---|---|---|---|---|---|---|---|---|
| 26,736,000 | 10,922,260,129,361,450 | 1.092226013 | 2,251,443,348,425,784,830 | 31,417,744,775,759,491,007 | 2,276,305,751,982,903,834 | 2,276,305,751,982,903,834 | **0** | 64 |
| 26,737,500 | 10,622,476,769,222,220 | 1.062247677 | 2,251,443,348,425,784,830 | 31,415,876,632,330,032,226 | 2,275,616,026,806,203,496 | 2,275,616,026,806,203,496 | **0** | 65 |
| 26,739,510 | 10,410,065,415,962,150 | 1.041006542 | 2,251,443,348,425,784,830 | 31,413,704,869,011,715,619 | 2,275,127,575,314,467,793 | 2,275,127,575,314,467,793 | **0** | 64 |

- OBSERVED: at every pin `withdraw(bound)` succeeds and `withdraw(bound+1)` reverts, so each bound is exact to
  the wei (`first_bad` printed in the raw), and the model reproduces it with residual **0** at **three distinct
  fee values**. The queued question "(c) does the ceiling move 1:1 with the fee, or is there a second term?" is
  answered: **1:1, no second term.** `∂bound/∂fee = −idle/(1−fee)²` reproduces the observed deltas
  **−689,725,176,700,338** wei (1.0922 % → 1.0622 %) and **−488,451,491,735,703** wei (1.0622 % → 1.0410 %)
  exactly — the model's two deltas equal the measured ones to the wei.
- INFERRED: the exit wall is now a pure function of two numbers, one of which (`idle`) is 0-flow-stable and the
  other (`fee`) a third party is lowering on purpose. When the fee reaches 0 the wall disappears entirely
  (`bound → idle → maxWithdraw`); that is a liveness change, not a value change: the payout is still fair value
  (S28 §4, S25/M-081..M-086), so it does not create payability.

## M-362 (OBSERVED, with cause) — the USDC wall flip is dated to block 26,739,308 and it is an operator fuse call

S98/M-357 left the *cause* of the USDC oscillation INFERRED ("third-party market liquidity"). This tick dates
it to one block and names the transaction.

`usdc-wall-flip-bisect.py 26739300 26739510` bisects on **block number** for `withdraw(maxWithdraw)` payability:

```
lo 26739300: idle=11267334902 maxWithdraw=90580388223 pay=False (ERC20: transfer amount exceeds balance)
hi 26739510: idle=11267850294 maxWithdraw=90581673831 pay=True
FLIP: last block with pay=False = 26739307; first block with pay=True = 26739308
      at 26739308: idle=11267850294 maxWithdraw=90581744170
      idle move across the flip = 515392 wei   (0.515392 USDC)
```

- OBSERVED: the transition is a single block, 26,739,308 (`0x198026c`, ts 1798587635), and that block contains
  exactly one transaction to the USDC AM vault `0x43ee0243…`: `0xc548d5adda1ed61fea63567aa2bf6f384bea0820d1a93f65261f7e7a506446be`
  from **`0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6`** (the same operator address that set the stETH withdraw
  fee in M-356), selector **`0xbaae8abf` = `execute((address,bytes)[])`** (the PlasmaVault fuse executor).
- OBSERVED (calldata decoded): three inner calls, all to fuse **`0xd08cb606cee700628e55b0b0159ad65421e6c8df`**:

| # | inner selector | argument (bytes32, uint256) | uint256 |
|---|---|---|---|
| 0 | `0xbf1c77ee` | `0x64d65c9a2d91c36d56fbc42d69e979335320169b3df63bf92789e2c8883fcc64` | 76,970,987,306 |
| 1 | `0x11802451` | `0xb323495f7e4148be5643a4ea4a8221eef163e4bccfdedc2a6f4696baacbc86cc` | 61,576,427,414 |
| 2 | `0x11802451` | `0x3a85e619751152991742810df6ec69ce473daef99e28a64ab2340d7b7ccfee49` | 15,394,044,500 |

- OBSERVED: 61,576,427,414 + 15,394,044,500 = 76,970,471,914, i.e. the two `0x11802451` amounts sum to the
  `0xbf1c77ee` amount within 515,392 wei — **exactly the idle move** (0.515392 USDC). So the transaction moved
  76,970.47 USDC out of two markets and 76,970.99 USDC into a third inside one block, leaving idle flat.
- UNKNOWN: the semantics of `0xbf1c77ee` / `0x11802451` — neither is in 4byte.directory, and the fuse
  `0xd08cb606…` is a third-party component outside the 11 in-scope addresses. I did not reverse it further.
- INFERRED: the binding term on the USDC exit path is the **token balance of the specific market a fuse pulls
  from**, and the vault operator can and does move that liquidity with a fuse `execute`; the wall therefore
  flips within a single block, not on a schedule. "USDC instant bound = idle + 8,248 wei" (S95/M-343) is a
  snapshot of that market balance and nothing else.
- Consequences for the engagement: no new payability. A wall that can be lifted by the operator in one block is
  a liveness property of a third-party vault; the payout, when it happens, is still fair value.

## Verdict

Unchanged: **NOT PAYABLE.** S28 stands. The two queued measurements of s71 are closed: the bound drift over
72 blocks is zero except DAI's 1.67e-10 (M-360), the stETH ceiling is the fee 1:1 with no second term (M-361),
and the USDC oscillation now has a dated, named cause that is outside the scope (M-362). Item (d) — a static
pass on the ETH pool swap/close accounting — is **not** triggered: no valuation discrepancy appeared in (b) or
(c), and both are wei-exact.

## METHOD (binding, extends the set)

(**55**) **A wall that flips must be dated, not sampled.** Bisect on **block number**, then read that block's
transactions: a payability flip inside one block has a transaction inside that block, and naming it converts an
INFERRED cause into an OBSERVED one (M-362). Sampling amounts at intervals can only ever bracket it (M-357).
(**56**) **To test a parameter-to-effect ratio, hold the other variable bit-identical.** The stETH test is only
decisive because `idle` was identical to the wei at all three pins (2,251,443,348,425,784,830), so the fee was
the single free variable; a test with two moving inputs proves nothing (M-361).
