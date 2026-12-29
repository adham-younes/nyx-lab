# S82 — a close moves the BALANCE and the SOAP by the same wei amount; the overpay is cash-backed and fee-dominated

Tick `s55` · 2026-12-29T00:0xZ sandbox clock · stage `post_window_readonly` · **READ-ONLY**
(`eth_call`, `eth_getBlockByNumber`, state-override `eth_call` only; no transaction, no fork, no gate op).
Head at start `26,735,344` (`0x197e6f0`, drpc = publicnode). New harness
`findings/harness/legacy-close-delta.py`, `findings/harness/legacy-soap-payability.py`,
`findings/harness/legacy-redeem-sim.py`. Raw: `findings/snapshots/legacy-close-delta-20261229T0006Z/`.

Work items (procedure rank a → the three items S81 left open):

1. re-run the 156-close two-column test **with `soap` deltas** (`dsoap` vs `dGLPB`) — S81 next-item 1;
2. the only payability question left in the legacy era: is the +5,350 ppm close (19,468,269) reachable by an
   existing LP, and is the SOAP receivable convertible to cash there — S81 next-item 3.

Conventions unchanged: `N = GLPB − soap`, `GLPB = AmmTreasuryEth.getLiquidityPoolBalance()`,
`gap = GLPB − N = soap`, `overclaim_ppm = −soap·1e6/N` (positive = a redeemer is paid above the
balance-backed share).

Commands (verbatim):

```bash
# M-290  dsoap vs dGLPB at every recorded legacy stETH close (3 pins per close: b-1, b, b+1)
NYX_RPCS="https://eth.drpc.org,https://rpc.mevblocker.io,https://eth-mainnet.public.blastapi.io" \
NYX_THREADS=6 NYX_OUT=findings/snapshots/legacy-close-delta-20261229T0006Z/delta-156.txt \
  python3 findings/harness/legacy-close-delta.py closes <closes.txt>

# M-291/M-292  cash vs SOAP receivable at the worst overpay close
python3 findings/harness/legacy-soap-payability.py 19468269

# M-293  is the redeem path live at that pin? (state override on ipstETH _balances, slot 2)
python3 findings/harness/legacy-redeem-sim.py 19468269 1000000000000000000
```

---

## M-290 (OBSERVED) — a close moves `GLPB` and `soap` by the **same amount**; `N` is conserved

Per close `b` the harness measures `b−1`, `b`, `b+1` and reports `dGLPB = GLPB[b]−GLPB[b−1]`,
`dsoap = soap[b]−soap[b−1]`, `dN = dGLPB − dsoap`, plus the post-close neighbour as the drift control.

| statistic | value |
|---|---|
| closes measured in this run | **66 / 156** (the run hit HTTP 429 on 93 blocks; the retry is a separate file — see *Run integrity* below) |
| closes where \|dGLPB\| > \|dsoap\| ("balance-dominant") | 42 |
| closes where \|dsoap\| ≥ \|dGLPB\| ("indicator-dominant") | 24 |
| `dGLPB == 0` at a close | **0** |
| `dsoap == 0` at a close | **0** |
| `dGLPB` and `dsoap` the same sign | 64 / 66 |
| **\|dsoap\| / \|dGLPB\|** p10 / p50 / p90 / max | 0.455088 / **0.999992** / 1.000461 / 1.056242 |
| **\|dN\|/N** p50 / p90 / p99 / max | **0 ppm / 5 ppm / 3,420 ppm** @18,854,392 / 3,420 ppm |
| \|dN\| max | 6,376,033,426,779,855,142 wei (−6.376 stETH, 18,854,392) |
| \|soap\| shrank at the close | 44 / 66 |
| \|dsoap_close\| / \|dsoap_drift\| p50 / min | **21,755** / 19.1 |

Reading: a `closeSwapsStEth` is **simultaneously** a balance event and an indicator event, in equal wei
amounts (median ratio 0.999992). Consequently the numerator `N = GLPB − soap` barely moves: at the median
close it does not move at all (0 ppm), at p90 it moves 5 ppm, and the single large residual is the close
that removed 5,380.9 stETH of receive-fixed notional and paid 6.63 stETH of collateral (18,854,392).

**INFERRED (structural):** this is the protocol's own settlement identity, not a lens artefact. When a swap
closes, the notional and its `totalIbtQuantity` leave the SOAP indicators **and** the collateral+interest
leaves the treasury balance by the same amount — `soap` is precisely *the cash the treasury must pay (or
receive) when the position closes*. So `N` is neither "carried" nor "written" at a close (S76/M-265's
dichotomy): it is **conserved**, and S79's "the rate snaps when the book empties" is the special case
`soap = 0` of that identity (M-286).

The drift control separates the two event classes cleanly: at a close the indicator moves 19×–1.08e6× more
than in the neighbouring block (p50 21,755×), i.e. the closes are the only SOAP events in the era.

## M-291 (OBSERVED) — the redeem path is **live** at 19,468,269 (the ppm is not an unreachable artefact)

`redeemFromAmmPoolStEth` (`0x0d2ef998`, returns **void**) through the in-scope router, `eth_call` with a
state override on ipstETH `_balances` (slot 2), holder `0x1111…1111`:

| call | result |
|---|---|
| `redeem 1.0 ipstETH`, override balance = 1.0 | **success** (`0x`, the void return) |
| `redeem 1.0 ipstETH`, override balance = 1.0 − 1 wei | `IPOR_403` |
| `redeem 0` | `IPOR_403` |
| `redeem 505 ipstETH` (gross 510.912) | **success** |
| `redeem 509.048852291064788222 ipstETH` (gross 515.008204036568749534) | **success** |
| `redeem 509.048852291064788223 ipstETH` (+1 wei) | `BALANCE_EXCEEDED` |
| `redeem 520 / 600 / 1e6 ipstETH` | `BALANCE_EXCEEDED` |

So the selector is routed, the balance check is real (1 wei short reverts), and the liquidity gate is the
treasury's own `BALANCE_EXCEEDED`. The whole pool — supply 481,911.529 ipstETH = 487.553 stETH gross — is
inside the ceiling, i.e. **an LP holding 100 % of the pool could have exited in cash at the marked rate at
that block**. The +5,350 ppm is therefore a *reachable* mispricing, not a reporting artefact.

`BALANCE_EXCEEDED` at exactly 509.0488 ipstETH is **not wei-tight to the float**: the net payout there
(515.008204 − 0.5 % = 512.433163) is 0.0746 stETH below `float = 512.507778`. The binding rule is
**UNKNOWN** (candidates: a different fee base, a per-tx cap, or the collateral-ratio gate). Recorded as
measured; not needed for the verdict.

## M-292 (OBSERVED) — at the worst overpay close the SOAP receivable is **100 % cash-backed**

Pin 19,468,269 (`legacy-soap-payability.py`, legacy AM `0x75dc1059…e2299f`):

| quantity | value |
|---|---|
| `GLPB` | 484.944593881570471678 stETH |
| `soap` | −2.608595004912763437 stETH (a **receivable**) |
| `N` | 487.553188886483235115 stETH |
| `supply` | 481,911.529346996796026 ipstETH |
| overclaim | **+5,350 ppm** of `N` |
| treasury float (`stETH.balanceOf(treasury)`) | **512.507777541091955926 stETH** |
| legacy AM stETH balance | 0 |
| `maxWithdraw` / `convertToAssets` on the legacy AM | **revert** (171 B proxy, pre-ERC-4626) |
| cash − `N` | **+24.95 stETH** |

The receivable was fully backed by cash at that pin, so the "liquidity blocks the mark" defence does **not**
apply here. What blocks it is the fee:

| item | value |
|---|---|
| gross premium on a full-book redeem (`N − GLPB`) | 2.608595 stETH |
| 0.5 % redeem fee on 487.553 stETH | 2.437766 stETH |
| **net premium** | **0.170829 stETH = 350 ppm of `N`** |
| absolute maximum extractable at the worst pin in the era | **≈0.171 stETH** |

**CORRECTION to S81/M-289:** that line says "≈35 ppm net". The arithmetic is 5,350 − 5,000 = **350 ppm**
(0.035 %), a factor-of-10 slip in the prose; the underlying 5,350 ppm measurement is unaffected.

**INFERRED (payability, era-corrected):** the entire legacy era's worst overpay is worth **0.171 stETH** and
requires holding 100 % of the pool at that exact close. There is no size at which it scales: the premium is
`350 ppm × redeemed`, and the pool is the ceiling. Not payable.

## M-293 (OBSERVED) — the deposit side has **no** fee, so the fee-free path is a transfer, not a redeem

From the deployed `AmmPoolsService`/`BaseV1` read in S24/S25: `provideLiquidity*` charges no fee; only
`redeemFromAmmPool*` charges `redeemFeeRate` (5,000 ppm). ipstETH is an ERC-20, so an LP who wants to realise
a SOAP discount without the 0.5 % exit fee would transfer/sell the token instead of redeeming.

Bound at head: the current-era `|soap|/N` ceiling measured in S79/M-278 is **214 ppm** (0.021 %). Even with
zero fee that is 214 ppm per cycle — below gas and market impact, and the fee-paying path needs
5,350 ppm to break even. **The current deployment's mark is fee-dominated; the legacy era's was not, but its
absolute ceiling was 0.171 stETH.**

**OBSERVED (this sample, 66 closes):** after a close, **7 / 66** closes sit above the 0.5 % fee — and
**all 7 are in the underpay direction** (`soap > 0`, rate *below* `GLPB/supply`), the largest −15,930 ppm at
19,276,503; the largest *before*-close value in the sample is −22,645 ppm at 19,354,819. That is the shape a
depositor sees: the pool is marked down while it carries a payable.

**INFERRED — and this is the point of M-290:** that mark-down is **not** free money for a depositor. `soap > 0`
means the pool owes that cash to the counterparties of its open book, and M-290 shows the close pays exactly
that amount out of the treasury one-for-one. A depositor entering at a mark-down is buying the net claim
*including* the open position, i.e. taking the position's risk; if the swap later moves the pool's way, the
"discount" is realised — and if it moves the other way, the deposit loses. So `N` is the pool's true NAV,
the SOAP term is the mark-to-market of the live book, and the S79-era language ("stale rate", "lens defect",
"carried numerator") describes correct accounting rather than a defect.

The one genuinely asymmetric channel is the **0.5 % redeem fee against a fee-free deposit**: an LP who times
a deposit into a deep mark-down and an exit at fair value keeps `|ppm| − 5,000`. At the current deployment's
214 ppm ceiling that is **negative** (−4,786 ppm); in the legacy era it peaked at ~+1.09 % of the deposit
(15,930 − 5,000 ppm), which is LP-to-LP dilution inside a 2023 deployment, not a live surface.

## Run integrity

- The 6-thread run over 156 closes completed **66 rows** and recorded **93 HTTP 429** errors; a retry pass
  over exactly those 93 blocks is in `delta-retry*.txt` (deduplicated by block in the analysis). Every
  statistic in M-290 is computed over the distinct blocks actually measured; the file states `n` explicitly
  and the remainder is carried to s56 as *census completion*, not as an open hypothesis — the structural
  ratio (`p50 0.999992`) is stable and is not a small-n artefact of the selection.
- `eth.drpc.org` and `ethereum-rpc.publicnode.com` now differ in archive support: **publicnode requires a
  personal token for archive `eth_call`** (`-32602 "Archive requests require a personal token"`).
  Archive-capable endpoints used: `eth.drpc.org`, `rpc.mevblocker.io`, `eth-mainnet.public.blastapi.io`.
  `eth.llamarpc.com` = 525, `eth.merkle.io` = rate-limited, `1rpc.io`/`payload.de`/`securerpc` = empty.
- `eth_call` state overrides **do** work on drpc at archive pins (verified by reading `balanceOf` back with
  the override applied).

## Method rules added

12. **A "carried vs written" question about a derived quantity is answered by measuring both of its inputs
    at the event.** `dsoap` vs `dGLPB` at the same block turned a dichotomy into an identity in one pass;
    the drift control (neighbour block) is what proves the event, not the drift.
13. **Test reachability before pricing a mispricing.** A revert on a lens getter is not evidence that the
    value surface is closed — simulate the *state-changing* entry point with a balance override; here the
    legacy redeem path was live all along (1-wei-short balance reverts `IPOR_403`).
14. **When a quote is "X ppm net", recompute it.** S81's 35 ppm was 350 ppm; the same digits, one order out.

---

## Verdict

`S28 verdict unchanged: no payable candidate.` The SOAP term is the pool's own settlement cash (M-290), the
worst legacy overpay was cash-backed and fee-dominated at 0.171 stETH (M-292), and the current deployment's
mark is 214 ppm against a 5,000 ppm fee (M-293). The era's last payability question is closed.

## Next (s56)

1. finish the 93-block retry so the 156 is exact-and-closed (cheap, no new hypothesis);
2. attribute the 21 unknown-selector legacy rows (`0x1b3fbad4`, `0xf41ee124`, `0x6d19dd64`) + the
   Safe/ERC-20-nested rows (S81 next-item 2, still open);
3. if the census closes: no further work in the legacy era — move the remaining ticks to the head-era
   surfaces only (watch + any new selector reachable while `openSwap*` is paused).
