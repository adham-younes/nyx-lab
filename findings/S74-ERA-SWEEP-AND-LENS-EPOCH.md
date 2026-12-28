# S74 — ERA-WIDE EXIT-GAP SWEEP + LENS-EPOCH BOUNDARY (M-246..M-252)

Tick 2026-12-28T03:40Z–04:45Z · stage `post_window_readonly` · **READ-ONLY**
(`eth_call` / `eth_getStorageAt` / `eth_getCode` / `eth_blockNumber` only; no transaction, no fork,
no gate operation, no grant action) · head pin **26,726,203** = `0x197cf3b`, read at 03:45Z.

Work item (procedure rank a, the S73 queue item 1): extend the exit-gap sweep **backwards across the whole
deployed era** instead of 20 days, and record where the archive/answer stops. Harnesses:
`findings/harness/exit-gap-sweep.py` (unchanged), **new** `findings/harness/legacy-era-lp-decompose.py`
(per-pin decomposition of the legacy lanes). Raw:
`findings/snapshots/era-sweep-20261228T0345Z/` (`era-sweep.txt`, `era-sweep-14x600k.json`,
`switch-7x100k.*`, `identity-from-sweep.txt`, `lane-first-readable.txt`, `decompose-20126190.txt`,
`impl-at-epoch-boundary.txt`, `steth-am-at-24726190.txt`).

---

## M-246 (OBSERVED) — head is self-consistent: 26,726,203 on 3/3 providers

`eth_blockNumber` at 03:45Z: `eth.drpc.org` = `ethereum-rpc.publicnode.com` =
`gateway.tenderly.co/public/mainnet` = `0x197cf3b` = **26,726,203**. The S73/M-242 6-block head anomaly
(pin above head) **did not reproduce**. Archive `eth_call` answers at 20,000,000 and 18,400,000 on both drpc
and tenderly (byte-equal), so the historical read is available on two independent providers.

## M-247 (OBSERVED) — 14-pin era sweep, step 600,000 blocks (26,726,190 → 18,926,190 ≈ 3 years)

```
NYX_RPC=https://eth.drpc.org NYX_DUMP=findings/snapshots/era-sweep-20261228T0345Z/era-sweep-14x600k.json \
  python3 findings/harness/exit-gap-sweep.py 26726190 600000 14
```

`( = )` = `rate == half_up(lp·1e18/supply)` at that pin; gap/bound in wad (18 dec) for every lane.

| block | stETH gap/bound (id) | weETH gap/bound (id) | USDC gap/bound (id) | USDT gap/bound (id) |
|---|---|---|---|---|
| 26,726,190 | 11/14 (=) | 0/1 (=) | 24,227/35,099 (=) | -5,443/6,420 (=) |
| 26,126,190 | -11/14 (=) | 0/1 (=) | -13,544/35,131 (=) | -3,408/6,427 (=) |
| 25,526,190 | -60/87 (=) | -4/8 (=) | 25,884/65,300 (=) | -18,303/34,972 (=) |
| 24,926,190 | -74/92 (=) | 19/30 (=) | 7,437/76,677 (=) | 31,778/51,198 (=) |
| 24,326,190 | 92/100 (=) | -35/44 (=) | -19,038,022,652,895,452,649/91,101 (≠) | 141,489,183,828,465,571,787/59,075 (≠) |
| 23,726,190 | IPOR_017 | IPOR_017 | -284,572,111,436,287,776,156/114,837 (≠) | -184,056,010,188,661,993,508/86,374 (≠) |
| 23,126,190 | IPOR_017 | IPOR_017 | -143,362,274,155,518,754,754/104,524 (≠) | 6,749,769,141,946,356,415/83,038 (≠) |
| 22,526,190 | IPOR_017 | IPOR_017 | -32,357,124,180,639,398,284/205,466 (≠) | 65,464,528,394,487,145,301/89,137 (≠) |
| 21,926,190 | IPOR_017 | IPOR_017 | 47,150,892,487,143,916,642/847,517 (≠) | 1,575,499,278,340,756,561,498/323,872 (≠) |
| 21,326,190 | IPOR_017 | IPOR_017 | -407,378,237,199,080,005,783/405,620 (≠) | -393,336,580,174,450,802,079/306,873 (≠) |
| 20,726,190 | IPOR_017 | IPOR_017 | -512,049,257,266,032,301,489/580,428 (≠) | -3,323,983,105,708,106,353,388/438,561 (≠) |
| 20,126,190 | IPOR_017 | IPOR_017 | -1,608,013,958,375,067,553,369/615,391 (≠) | -9,404,759,889,597,793,926/493,407 (≠) |
| 19,526,190 | IPOR_017 | IPOR_017 | -118,430,599,184,158,997,642/728,270 (≠) | -2,891,092,510,766,793,344,858/583,038 (≠) |
| 18,926,190 | IPOR_017 | IPOR_017 | -144,753,395,832,142,225,502/1,243,281 (≠) | 1,863,873,246,900,686,936,142/1,077,267 (≠) |

Observed facts in that table, taken literally:

1. **The 18-decimal lanes do not exist below block 23,876,361** — `getIpTokenExchangeRate(asset)` reverts
   `IPOR_017` at every pin ≤ 23,726,190 (see M-248).
2. **The 6-decimal lanes answer at all 14 pins**, but the naive trigger-3 test reports 14 "violations" of
   up to `-1.6e21` wad, and
3. **the `rate == half_up(lp·1e18/supply)` identity — the one M-229/M-234/M-244 established at head — is
   FALSE at every pin ≤ 24,326,190 for USDC/USDT**, i.e. exactly where the "violations" appear.

Supply trajectory over the sweep (OBSERVED, wad): USDC 2,486,560.6 (18.9M) → 70,196.5 (head);
USDT 2,154,533.0 → 12,839.6; stETH 198.864 (24.3M) → 26.100 (head); weETH 87.865 (24.3M) → 0.4387 (head).
Every "violation" row above is therefore in an epoch where the pool held 10–30× today's supply.

## M-248 (OBSERVED) — first readable block for the stETH and weETH lanes: 23,876,361

Binary search on `getIpTokenExchangeRate(asset)` (last reverting = **23,876,360**, first answering =
**23,876,361**, for both lanes; `findings/snapshots/era-sweep-20261228T0345Z/lane-first-readable.txt`):

| lane | first live block | rate at that block |
|---|---|---|
| stETH | 23,876,361 | 1,086,010,475,553,977,821 |
| weETH | 23,876,361 | 1,005,987,488,937,790,972 |

**INFERRED:** the two BaseV1 lanes were configured in the router at that block (both at once, one
configuration write). **Binding for this engagement:** no era-wide statement about the stETH/weETH lanes can
be pinned below **23,876,361**; a revert `IPOR_017` there is "asset not configured", not "pool broken".

## M-249 (OBSERVED) — the lens identity is state-contingent, not a code invariant

`rate == half_up(lp·1e18/supply)` per pin:

| lane | 26,726,190 | 26,126,190 | 25,526,190 | 24,926,190 | 24,326,190 | ≤23,726,190 |
|---|---|---|---|---|---|---|
| stETH | = | = | = | = | **=** | n/a (IPOR_017) |
| weETH | = | = | = | = | **=** | n/a (IPOR_017) |
| USDC | = | = | = | = | **≠** | **≠** |
| USDT | = | = | = | = | **≠** | **≠** |

But a 7-pin zoom into the 24.3M–24.9M window (`switch-7x100k.*`) shows the **stETH** lane flipping inside
it, with both signs:

| block | stETH gap (wad) | identity | USDC gap | identity |
|---|---|---|---|---|
| 24,926,190 | -74 | = | 7,437 | = |
| 24,826,190 | -42,451,718,646,855,297 | ≠ | -74,744 | = |
| 24,726,190 | -54,131,312,252,159,337 | ≠ | -71,580 | = |
| 24,626,190 | -499,847,444,820,552 | ≠ | 71,188 | = |
| 24,526,190 | +65,412,526,433,794,868 | ≠ | 71,264 | = |
| 24,426,190 | -24,637,315,030,111,054 | ≠ | -23,054,963,777,084,515,237 | ≠ |
| 24,326,190 | +92 | = | -19,038,022,652,895,452,649 | ≠ |

**OBSERVED:** the stETH lane deviates from the identity in *both directions* (up to ±6.5e16 wad = ±0.065
stETH on 183.6 ipstETH ≈ 0.03 %) at 24.4M–24.8M, and returns to exact equality from 24,926,190 onward.
**OBSERVED:** the router / treasuries / storage proxies keep the **same EIP-1967 implementation** at every pin
from 24,426,190 to head (router `0xcc735caf…`, treasEth `0x30ae182c…`, treasUsdc `0x866d6c95…`,
storUsdc `0x91c35e8e…`) — so the flip is **not an upgrade** (`impl-at-epoch-boundary.txt`).
**HYPOTHESIS (not proven):** in that window the mint/redeem rate carried a term that is not
`treasury.getLiquidityPoolBalance()` (a stored/snapshotted or differently-accrued numerator), and the code
path was later switched to the live `IporMath.division(GLPB, supply)`. Cause **UNKNOWN**; a stored rate is the
shape that fits a two-sided ±0.03 % deviation.
**Consequence (this is the point):** M-244's "80/80" and M-234/M-238's legacy-lane identities are **not**
era-wide; their valid window is **[24,926,190 → head]**, which is where every post-migration measurement in
this engagement already sits.

## M-250 (OBSERVED) — decomposition of a stETH identity failure: it is not the AM NAV

At 24,726,190 (`steth-am-at-24726190.txt`), stETH treasury `0x6339…eE4E`, AM = Fusion vault
`0xB8a451107A9f87FDe481D4D686247D6e43Ed715e`:

| quantity | value (wad) |
|---|---|
| `ipstETH.totalSupply` | 183,647,439,105,612,988,562 |
| `treasury.getLiquidityPoolBalance()` (GLPB) | 203,695,593,185,533,788,045 |
| AM `balanceOf(treasury)` / `convertToAssets` / `maxWithdraw` | 19,418.07 shares / 205,338,221,777,529,338,165 / **same** |
| lens `getIpTokenExchangeRate(stETH)` | 1,109,461,288,924,439,752 |
| `half_up(GLPB·1e18/supply)` | 1,109,166,532,229,133,866 |
| `supply·rate/1e18` | 203,749,724,497,785,947,381 (GLPB **+ 5.41e16**) |

**OBSERVED:** `NAV == maxWithdraw` at that pin (so the S24/M-074 NAV-vs-maxWithdraw channel is 0), the AM NAV
is **above** GLPB by 1.6426 stETH, and the rate numerator is **neither** GLPB **nor** GLPB+NAV−vault:
it sits 0.0541 stETH above GLPB. The treasury's own idle stETH (0.682 stETH) does not close it either
(**≠**, measured). At 24,926,190 the same call sequence returns `supply·rate/1e18 − GLPB = +73` wei
(pure division remainder) ⇒ exact identity. **UNKNOWN:** the third term.

## M-251 (OBSERVED) — decomposition of a 6-decimal "violation": three distinct quantities at one pin

Block 20,126,190, USDC (`decompose-20126190.txt`), treasury `0x1370…7Dc9`, AM `0x7aa7b0b7…f260`
(pre-migration vault, 680 B):

| quantity | value |
|---|---|
| `ipUSDC.totalSupply` | 1,230,781,940,322,885,727,353,459 (wad) |
| `AmmStorage.getBalance()` | collatPF 7,410.222478920795004149 · collatRF 5,400.060121008769550519 · **liquidityPool 1,377,597.723293623371094269** · **vault 1,382,143.080418122068124258** |
| lens `getAmmBalance(USDC)` words 2/3 | 1,381,386.287909624 · 1,385,931.645034122 |
| lens word2 − storage.liquidityPool | **+3,788.564616000219998970** |
| lens word3 − storage.vault | **+3,788.564616000219998970** (the same delta) |
| `getIpTokenExchangeRate(USDC)` | 1,123,671,266,662,542,387 |
| `half_up(lens_word2·1e18/supply)` | 1,122,364,768,812,928,817 |
| `half_up(storage.liquidityPool·1e18/supply)` | 1,119,286,591,849,261,053 |
| `supply·rate/1e18` | 1,382,994.301867999 (lens claim **− 1,608.01 USDC**) |

**OBSERVED:** at that pin the rate, the lens claim and the storage LP are **three different numbers**
(1.1236713 / 1.1223648 / 1.1192866) and the old lens applied one and the same delta (3,788.5646) to both its
`liquidityPool` and `vault` words — the signature of a lens generation whose word3 is the AM balance and whose
word2 is `lp + AM − vault`, not the head-era relation M-238 pinned.
**OBSERVED:** every ERC4626 view on that AM returns an empty revert (`code 3, data 0x`) with 680 B of code —
independently reproducing S39/M-139 ("the pre-migration vault is unreadable from its own ABI").
**INFERRED:** the era-sweep "violations" on the 6-decimal lanes are a **comparison-epoch artifact**:
applying the head-era `lp` definition to a lens generation that meant something else.

## M-252 (INFERRED) — the 14 "violations" are artifacts; the trigger-3 window is [24,926,190, head]

Reasons, each measured above:

1. Every violation row coincides with `identity = ≠` (M-247 table); no violation exists at any pin where the
   identity holds.
2. The violation magnitudes are 0.01 %–0.12 % of the lane's gross (`-1,608.01 / 1,382,994.30` = 0.116 % at
   the worst USDC pin; `-0.0541 / 203.75` = 0.027 % for the worst stETH pin), and the stETH deviations have
   **both signs** — an accounting-view mismatch, not a one-directional over-payment.
3. Where the identity does hold (24,926,190 · 25,526,190 · 26,126,190 · 26,726,190 plus the 20 dense pins of
   M-244 and 5 pins of M-234/M-240), **zero** trigger-3 violations in 4 + 20 per-lane samples,
   worst stETH −74/92, weETH −35/44, USDC −33,763/35,099, USDT −5,953/6,420.

**Label on payability:** nothing here is a payable candidate. The era sweep did **not** find an insolvency;
it found the boundary of the measurement's validity, which is a strict improvement in what the engagement can
claim: the half-up exit bound is verified on **24 distinct blocks inside [24,926,190, head]** and is
**undefined** outside it (different pricing generation, unreadable pre-migration vault).

---

## Method rules (binding, added this tick)

1. **A 20-day identity is not an invariant.** Before extending a lens/rate relation across epochs, test the
   identity **per pin** and treat a failure as a *definition* question first (which generation am I reading?),
   never as an insolvency claim. The S73 sweep used the head-era `lp` for every pin; the era sweep shows that
   assumption breaks below block 24,926,190 on all four lanes.
2. **An unchanged implementation slot does not fix the formula.** M-249: router/treasury/storage impls are
   identical from 24,426,190 to head while the stETH identity flips inside that range ⇒ state or configuration
   drives it. Never infer "same code ⇒ same semantics" from `eth_getStorageAt` alone.
3. **A raw storage read that returns zeros may be a wrong slot, not a zero value.** The first pass of the
   impl-slot check hashed the slot string wrongly and got `0x0` for all 8 proxies at all pins; it looked like
   "no implementation". Verify a storage probe against a known non-zero reference (here: the S29/S53 baseline)
   before believing a zero.
4. **`IPOR_017` at a historical pin means "asset not configured then"** — the stETH/weETH lanes do not exist
   before block 23,876,361 (M-248). Do not record it as a pool failure.

## Verdict

**OBSERVED:** no payable candidate at 26,726,203 or at any of the 33 historical pins measured this tick.
**S28 verdict unchanged.** Execution stays paused (post-window); renewal is operator-held
(`findings/RENEWAL-REQUEST.md`); the agent never issues, edits or extends a grant.

## Next (s48)

1. Routine: keep `exit-gap-sweep.py` as the per-tick watch **inside** the valid window (pin ≥ 24,926,190 by
   construction; step 7,200 × 20), and always re-read `eth_blockNumber` before pinning.
2. The one open question this tick created: **what is the third term in the mint/redeem rate at
   24.4M–24.8M?** It is answerable statically from the deployed-era source of `AmmTreasuryBaseV2` +
   `AmmPoolsServiceBaseV1` at the pinned commit (`/tmp/ipor` shallow clone, or Sourcify runtime for
   `0x30ae182c…`), looking for a stored rate / snapshot field. Only worth doing if it changes a *current*
   claim — it does not (identity is exact today), so it ranks below any new reachable surface.
3. Re-run the M-228 weETH boundary test **only** if the flow detector reports >1 distinct (supply, lp) pair.
4. Re-open static review **only** if an impl slot or an ipToken keccak changes.
5. Do not re-open: approval class, transfer/ledger census, rebase-vs-flow, the head-era rounding/lens formula,
   the legacy bucket-vs-lens relation, the identities, or the freeze class.
