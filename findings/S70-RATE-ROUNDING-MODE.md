# S70 — the lens rounding mode is HALF-UP; the S69 1-wei UNKNOWN is closed (M-227..M-230)

Tick 2026-12-28T02:02Z–02:12Z · stage `post_window_readonly` · head pin **26,725,718** (`0x197cd56`)
Read-only throughout: `eth_call` only. **No fork, no transaction, no gate operation.** Grant
`G-5c3e21e6a836` expired 2026-12-25T04:45Z (renewal operator-held: `findings/RENEWAL-REQUEST.md`).

Unit of work **s44_rate_rounding** — procedure rank (a0-1): the one UNKNOWN S69/M-222 left open.

**Question.** At the S69 pin, `router.getIpTokenExchangeRate(weETH)` returned
`floor(LP·1e18/supply) + 1` while a same-block stETH control returned the exact floor. Three
explanations were left standing: (i) a ceiling in the weETH path, (ii) the lens reading an LP
**1 wei larger** than `treasury.getLiquidityPoolBalance()`, (iii) **half-up** rounding —
`IporMath.division(x,y) = (x + y/2)/y`, the formula S25 read in the deployed BaseV1 source.

**Test.** Half-up differs from floor **iff** the division remainder > `supply/2`, so each pin is an
independent trial: a half-up lens returns `floor` at some pins and `floor+1` at others, while a
floor lens returns `floor` at every pin and a ceil lens returns `floor+1` at every pin. stETH
re-prices at every Lido daily rebase (~7,200 blocks), which randomises the remainder; weETH has had
zero flow since pin 26,704,531 (M-223), so its pins repeat one trial — useful only for the
**LP-input boundary test**.

```bash
RPC=https://ethereum-rpc.publicnode.com \
ARCHIVE_RPC=https://gateway.tenderly.co/public/mainnet \
python3 findings/harness/exchange-rate-rounding-sweep.py --pins=8 --step=7200
```

Harness (new): `findings/harness/exchange-rate-rounding-sweep.py` (read-only `eth_call`; head pins
on publicnode, historical pins on the tenderly **archive** gateway; imports the keccak/`eth_call`
helpers from `pools-am-nav-probe.py`).
Raw: `findings/snapshots/rate-rounding-sweep-20261228T0204Z/sweep.json`.

> **VERDICT — no finding, one UNKNOWN closed.** The router lens is **half-up**
> `IporMath.division(LP·1e18, supply)`, with `LP = treasury.getLiquidityPoolBalance()` to the wei.
> There is no ceiling, no 1-wei LP discrepancy, and therefore no weETH-specific anomaly. The same
> mode is already visible in the mint path (S25: "the mint is half-up, not floor"). S28 verdict
> unchanged.

---

## 1. M-227 (OBSERVED) — stETH, 8 pins: the lens tracks half-up 8/8; floor and ceil are both refuted

Pins 7,200 blocks apart (26,675,318 … 26,725,718), `supply` constant (zero ipstETH flow), `LP`
moving with the rebases. `rem` = `LP·1e18 mod supply`; `half_up ≡ floor+1 iff rem > supply/2`.

| pin | LP | lens | floor | half_up | ceil | rem/S | lens−floor | match |
|---|---|---|---|---|---|---|---|---|
| 26,725,718 | 30,354,354,315,584,248,984 | 1,163,008,318,706,372,211 | …210 | **…211** | …211 | 0.5054 | +1 | half_up |
| 26,718,518 | 30,351,621,571,604,769,585 | 1,162,903,615,310,345,843 | …842 | **…843** | …843 | 0.9487 | +1 | half_up |
| 26,711,318 | 30,346,534,971,096,442,515 | 1,162,708,725,356,712,956 | …955 | **…956** | …956 | 0.7435 | +1 | half_up |
| 26,704,118 | 30,334,796,418,744,538,144 | 1,162,258,969,980,831,811 | **…811** | …811 | …812 | 0.2704 | +0 | half_up |
| 26,696,918 | 30,336,785,243,994,806,829 | 1,162,335,170,590,683,961 | **…961** | …961 | …962 | 0.3456 | +0 | half_up |
| 26,689,718 | 30,331,736,244,815,020,126 | 1,162,141,721,308,706,686 | …685 | **…686** | …686 | 0.8814 | +1 | half_up |
| 26,682,518 | 30,326,215,456,084,435,439 | 1,161,930,195,701,779,382 | **…382** | …382 | …383 | 0.0119 | +0 | half_up |
| 26,675,318 | 30,320,304,623,307,325,796 | 1,161,703,725,798,358,263 | …262 | **…263** | …263 | 0.6419 | +1 | half_up |

- **floor is refuted at 5/8 pins** (rem > ½ ⇒ lens = floor+1).
- **ceil is refuted at 3/8 pins** (rem < ½ ⇒ lens = floor, while ceil = floor+1).
- **half_up matches 8/8**, with **8 distinct remainders** — so this is not one lucky alignment.

## 2. M-228 (OBSERVED) — weETH, 8 pins: the LP input is the treasury getter to the wei

At all 8 pins (same blocks as above) `lp = 486,320,372,188,819,783` and
`supply = 438,684,912,160,995,870` are **byte-identical**, and `lens = 1,108,586,957,762,390,199`
= `half_up(LP)` at every pin. That extends M-223's zero-flow statement from 21,086 to **50,400
blocks** (26,675,318 → 26,725,718): no weETH provide/redeem/rebalance at all.

The boundary test kills explanation (ii): at this supply a **±1 wei** change of the LP input moves
the quotient by **±2** rate units —

```
half_up(LP−1) = 1,108,586,957,762,390,197
half_up(LP+0) = 1,108,586,957,762,390,199   <- lens
half_up(LP+1) = 1,108,586,957,762,390,201
```

so a lens reading `LP+1` would have returned `…201`, not `…199`. The lens reads exactly
`treasury.getLiquidityPoolBalance()`.

## 3. M-229 (INFERRED) — the formula, and what the S69 "anomaly" actually was

```solidity
rate = IporMath.division(liquidityPoolBalance * 1e18, ipToken.totalSupply());   // (x + y/2)/y
```

- Matches the deployed-source read in S25 §4 (same half-up used for the mint and both redeem legs).
- Explains S69/M-222 row-by-row: weETH had `rem/S = 0.7868 > ½` ⇒ half-up = floor+1; stETH at that
  pin had `rem/S ≈ 0.063 < ½` ⇒ half-up = floor. A same-block contrast between a rounding **up**
  and a rounding **down** case, not a lens inconsistency.
- S69's third exclusion (`floor((LP+1)·1e18/supply)` = +3) was correct but did not test half-up;
  half-up is the missing candidate and it is the one that holds.
- ⇒ the UNKNOWN is **CLOSED as a rounding mode**. Magnitude of every consequence remains ≤ ~1 wei
  (1e-18 weETH / ~1.3e-17 stETH per call).

## 4. M-230 (OBSERVED) — correction to S69 §4: the full-supply gross gap is 0, not +1

S69 quoted `full-supply gross owed = 486,320,372,188,819,782`. Recomputing with the **deployed**
half-up `_redeem` arithmetic (`gross = division(ip·rate, 1e18)`):

```
weETH, rate = half_up = 1,108,586,957,762,390,199
  gross = 486,320,372,188,819,783  ==  treasury LP exactly        exit gap 0 wei
  net   = 483,888,770,327,875,684  (0.5% fee)  -> fee retained 2,431,601,860,944,099 wei
  floor-division of the same product = 486,320,372,188,819,782    <- the S69 figure
```

The `…782` is the **floor** of `supply·rate/1e18`, not what the contract pays; the deployed
half-up pays `…783`, i.e. the whole LP, leaving 0 wei. Same exercise on stETH at head
(`rate = half_up = 1,163,008,318,706,372,211`): `gross = 30,354,354,315,584,248,997 = LP + 13 wei`
— the largest over-shoot the half-up rate can produce is ≈ `supply/2e18` wei (**13 wei** for
stETH's 26.1-token supply, **0 wei** for weETH), absorbed many orders of magnitude over by the 0.5 %
redeem fee. **Not payable** (13 wei vs ≥ 200k gas per redeem).

## 5. Falsification triggers (re-open if any becomes true)

- any pin where `lens == ceil` while `rem < supply/2`, or `lens != half_up(LP·1e18, supply)`
  ⇒ the formula or the LP source changed;
- any change of weETH `LP` or `supply` (flow returning) — the boundary test above must be re-run,
  since a different remainder can hide a ±1 LP offset again;
- any pool where `gross_full_supply > LP + supply/2e18 + 1` ⇒ revisit the fee-coverage argument.

## 6. Method notes (binding)

- **A rate discrepancy must be tested against the rounding modes, not only against LP offsets.**
  S69 spent its remaining candidates on "which LP does the lens read" and missed `IporMath.division`
  (half-up), which S25 had already read in source. Half-up is the default rounding of this codebase
  (mint, both redeem legs, and this valuation lens).
- **Choose pins where the discriminating statistics vary.** stETH's daily rebase randomises the
  remainder; a pool with zero flow (weETH) yields one trial regardless of how many pins are sampled.
- Historical state came from `gateway.tenderly.co/public/mainnet` (archive) and head state from
  `ethereum-rpc.publicnode.com`; 48 `eth_call`s, 0 failures, no retries needed — consistent with
  S66/M-208 and S67/M-211 routing.
