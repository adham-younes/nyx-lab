# S17 — LEGACY LP EXIT (USDC / USDT) — first live redemption, and a full-holder drain

Stage: s2t_legacy_redeem · tick 2026-12-25T02:21Z–03:15Z · **READ-ONLY** (eth_call on
`https://ethereum-rpc.publicnode.com` + local `anvil` fork; no transaction was signed for mainnet)
Pin: **26,704,379** (live) · fork pin 26,704,379 · foundry 1.5.1 rebuilt from the release tarball.
Harnesses: `findings/harness/legacy-redeem-probe.sh`, `findings/harness/legacy-full-exit-probe.sh`
Raw: `findings/snapshots/20261225T0221Z/` (holder lists, anvil logs), `/tmp/redeem_full.json` (receipt).

Prior state that this tick does **not** re-litigate: S6/M-010..M-013 (balances, deposit cap, inert
collateral gate), S12/M-020/M-021 (stored vs accrued LP, `convertWadToAssetDecimals` round-half-up).
What had never been done: **an actual redemption** — S6/S12 measured the redeem *gate*, never a payout.

---

## M-036 — the legacy redeem is paid at the ACCRUED rate, and the fee is 0.5% (OBSERVED)

Case A: whole position of the largest ipUSDC holder `0x9c76…6005` (49,110.222371897724730839 ipUSDC),
`redeemFromAmmPoolUsdc(beneficiary, ipTokenAmount)` through the in-scope router, fork, status `0x1`
(`0x5fc88d1f6d1bb371417a59d540eb76f3eef6259db7a88f6a08b6a06d98d770cc`, gas 1,192,012).

Router event `0xdb6c8641` (topics `[treasury, beneficiary, caller]`) decoded:
`rate = 1,318,923,456,356,705,923` · `grossWad = 64,772.624233189771580438` ·
`ipTokenAmount = 49,110.222371897724730839` · `feeWad = 323.863121165948857902` ·
`netWad = 64,448.761112`.

Cross-check (exact integer arithmetic):

| quantity | value | identity |
|---|---|---|
| rate used | 1.318923456356705923 | = accrued LP / supply = 92,583.784190726717683080 / 70,196.480103912275467038 = 1.318923456755586322 (agrees to 9 s.f.; the last digits are the AM vault fee accrued between my read block and the tx block) |
| gross | 64,772.624233189771580438 | = floor(ip × rate / 1e18) |
| fee | 323.863121165948857902 | = floor(gross × 5e15 / 1e18), redeemFeeRate 0.5% |
| net | 64,448.761112 | = convertWadToAssetDecimals(gross − fee), round-half-up (M-021 confirmed) |
| USDC Transfer | treasury → beneficiary 64,448,761,112 | = net, from the treasury's own balance (allowance pull, not a mint) |

**INFERRED**: the redeemer is paid on the **accrued** LP (AM marked at `maxWithdraw`), not on the
stored bucket. Stored-only would have paid 1.301460863 × ip = 63,920.6 — 528.1 USDC less.

## M-037 — an AM-touching redeem BOOKS the unbooked interest; a float-only redeem does not (OBSERVED)

| | stored LP | lens (accrued) LP | gap |
|---|---|---|---|
| before A | 91,357.971575726717683080 | 92,583.784190726717683080 | 1,225.812615 |
| after A | 28,135.894477726717683080 | 28,135.894477726717683080 | **0** |

Case B (float-only): `0xd320…08ce`, 998.860176324206402730 ipUSDC → paid 1,310.833014 USDC.
Treasury float 2,750.208094 → 1,439.375080 (Δ = −1,310.833014 = payout exactly), `AM.maxWithdraw`
unchanged, stored LP 91,357.971576 → 90,047.138562 (Δ = −1,310.833014 = payout), **gap stays 1,225.8125**.

**INFERRED**: when the treasury has to pull from the AM, the legacy treasury reconciles the storage
bucket to the accrued value (interest booked); when the float covers the payout, nothing is booked.
Neither direction creates a claim: post-A the pool is still over-collateralised by the same standing
surplus (+5.015318 USDC), and the accrued rate is the fair rate for both redeemer and remaining LPs.

## M-038 — full LP exit is SOLVENT, and the residual is exactly the non-LP buckets (OBSERVED)

Every ipToken holder (Ethplorer `getTopTokenHolders`, 77 USDC / 18 USDT addresses, sums equal
`totalSupply()` exactly) redeemed its whole balance, largest first, in one uninterrupted fork.

| | USDC | USDT |
|---|---|---|
| holders / successes | 77 / 74 | 18 / 16 |
| initial accrued LP | 92,583.784190726717683080 | 17,052.773818555879086551 |
| **total paid out** | **92,584.655535** | **17,053.080363** |
| paid − initial LP | +0.871344 | +0.306544 |
| AM `maxWithdraw` start → end | 90,542.215578 → 674.624886 | 17,200.136759 → 859.546327 |
| treasury float start → end | 2,750.208094 → 34.014596 | 751.222950 → 39.039573 |
| residual assets (float + AM) | 708.639482 | 898.585900 |
| non-LP buckets (pubFee + treasuryBucket + standing surplus) | 380 + 323.624163078294877047 + 5.015318 = **708.639481** | 460 + 435.560885665680743737 + 3.025005 = **898.585891** |
| residual supply | 518,927,870,229 wei (5.2e-7 ipUSDC) | 199,588,472,440 wei (2.0e-7 ipUSDT) |

**OBSERVED**: the pool paid out its whole LP claim to within 0.0002 USDC / 0.00001 USDT, and what is
left is *exactly* `pubFee + treasuryBucket + standing surplus` — i.e. protocol money, not stranded LP
money. No exit DoS, no shortfall, no last-redeemer advantage beyond the 0.5% fee retained for the LPs
who left later.

**OBSERVED** — the "+0.8713 / +0.3065 above the initial LP" is a gain, not a leak: the vault leg
(0x43ee…7cA2 / 0xAbAb…8E3e, both **out of scope**) realises previously unrealised Aave interest when
shares are withdrawn. Case A: the vault paid the treasury **63,140.736145** USDC for 5,605,927,109,420
shares while `maxWithdraw(treasury)` fell only **63,139.864629** → +0.871516 appears in the remaining
position. Pool-favourable, out-of-scope origin. (M-034's drift control on this pool: −115 units per
empty block, so this is 4 orders of magnitude larger than drift.)

## M-039 — the fee makes the effective rate RISE for later redeemers (OBSERVED, benign)

Sequential drain, paid/ip per holder (net of the 0.5% fee): USDC 1.3123 → 1.3277 → 1.3939 → … → 1.51;
USDT 1.3215 → 1.3514 → 1.3586 → 1.4097 → … → 1.58. **INFERRED**: each redemption burns the full
`rate × ip` claim but pays only 99.5% of it, so the retained fee lifts every remaining LP's rate
(+0.5% per full exit, compounding) — the first redeemer is paid the pre-state accrued rate
(1.318923 × 0.995 = 1.312328), the last ones inherit the accumulated fees. Expected behaviour of a
redeem fee, not an ordering bug. **No redeemer can be paid above the accrued rate**: verified by the
aggregate closure in M-038 (total paid = initial LP + out-of-scope harvest).

## M-040 — dust below 0.5 asset units cannot exit (`IPOR_405`), and round-half-up pays 1 unit for 0.59 (OBSERVED)

Three USDC holders and two USDT holders reverted. Reproduced individually on a clean fork:

```
cast call 0x16d104…26fd "redeemFromAmmPoolUsdc(address,uint256)" 0x5af58977…e15a 284051745572 --from 0x5af5…e15a
-> execution reverted: IPOR_405
```

| holder | ipToken wei | gross in asset units | outcome |
|---|---|---|---|
| 0x5af58977…e15a | 284,051,745,572 | 0.3747 | `IPOR_405` (payout floors to 0) |
| 0x22b908c2…6961 | 234,876,124,653 | 0.3097 | `IPOR_405` |
| 0x041c677f…d667 | 4 | 5e-12 | `IPOR_405` |
| 0x5949…/0x5254…/0x5073…/0x4637…/0x4496… | 0.45e12–0.69e12 | 0.59–0.91 | **paid 1 unit** (round-half-up) |
| 0xa53f1a5c…589f (USDT) | 199,588,472,439 | 0.265 | `IPOR_405` |
| 0x000000000004444c5dc75cb358380d2e3de08a90 (USDT) | 1 | 1e-12 | `IPOR_405` |

**OBSERVED**: the payout rounds half-up (M-021 corroborated live: a 0.59-unit claim is paid 1 unit, a
0.37-unit claim reverts), so the pool over-pays ≤ 0.5 unit per redemption and the sub-0.5-unit claims
are unpayable dust. Total exposure across every holder of both pools: **< 1 USDC unit**, and each
attempt costs > $0.10 of gas. **Not payable, not reportable.**

---

## Verdict

**No finding.** The legacy exit path is value-conserving to the wei: paid at the accrued rate, 0.5%
fee retained for remaining LPs, AM interest booked when the AM leg is used, dust handled by
`IPOR_405`/round-half-up at sub-cent scale, and a complete 74-holder drain leaves exactly the protocol
buckets behind. Class **CLOSED**. This was the last unmeasured value path on the legacy pools.

Open items that remain (unchanged by this tick): `s2d_reconstruct` (needs archive RPC),
`s2t_router_lock_release_poc` (M-022b, secondary), and the EIP-712-gated swap open/close surface
(M-009: no reachable signer).
