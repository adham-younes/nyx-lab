# S96 — `_redeem` rounding direction is NEAREST (round-half-up) at every step, symmetric with mint; worst case ≤ ~1 unit of the smallest denomination, not loopable (M-346 … M-349)

Tick s69 · 2026-12-29T05:2xZ (sandbox clock) · read-only: local static pass over the pinned
deployed source + one wei-exact re-derivation of a measured on-chain `Redeem` event. No
transaction, no fork, no gate operation.
Stage: `post_window_readonly` (grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; renewal
operator-held, see `findings/RENEWAL-REQUEST.md`).

This tick closes the unit queued since s67: **the rounding direction of the in-scope
`AmmPoolsService._redeem` arithmetic** ("the redeem side has only been measured at 2 points").
Sources: the pinned bundles already on disk —
`findings/snapshots/20261225T0505Z/src/` (BaseV1 stETH/weETH: `AmmPoolsServiceBaseV1.sol`,
`IporMath.sol`, `AssetManagementLogic.sol`) and `findings/snapshots/20261225T0350Z/src/`
(legacy USDC/USDT `AmmPoolsService.sol`).

---

## M-346 (OBSERVED) — the rounding primitive is round-half-up, named by the authors

`findings/snapshots/20261225T0505Z/src/IporMath.sol`:

```solidity
/// @notice Division with rounding up on last position, x, and y is with MD
function division(uint256 x, uint256 y) internal pure returns (uint256 z) {
    z = (x + (y / 2)) / y;          // ROUND NEAREST (half-up)
}
function divisionWithoutRound(uint256 x, uint256 y) internal pure returns (uint256 z) {
    z = x / y;                       // FLOOR - exists, but is NOT used on the redeem path
}
```

OBSERVED: `division` is **nearest** (`x+y/2` then floor), and `convertWadToAssetDecimals`
(6-dp / <18-dp branch) also calls `division` — so every arithmetic step on the redeem path
rounds to nearest, not toward the pool and not toward the user.

## M-347 (OBSERVED) — every `_redeem` step rounds NEAREST; the pool books exactly what it pays

Two builds, two implementations, same primitive:

**BaseV1 `_redeem` (in-scope stETH/weETH routes, `AmmPoolsServiceBaseV1.sol:108`):**
```
wadAssetAmount = division(ipTokenAmount * exchangeRate, 1e18)                          // nearest
amountToRedeem = convertWadToAssetDecimals(
                   division(wadAssetAmount * (1e18 - redeemFeeRate), 1e18), dec)        // nearest x2
wadAmountToRedeem = convertToWad(amountToRedeem, dec)   // = amountToRedeem*10^k, no lossy step
burn(msg.sender, ipTokenAmount); safeTransferFrom(ammTreasury, beneficiary, amountToRedeem)
```

**Legacy `_calculateRedeemAmount` (in-scope USDC/USDT pools, `AmmPoolsService.sol:383`):**
```
wadAssetAmount  = division(ipTokenAmount * exchangeRate, 1e18)                          // nearest
wadRedeemFee    = division(wadAssetAmount * cfgRedeemFeeRate, 1e18)                     // nearest
redeemAmount    = convertWadToAssetDecimals(wadAssetAmount - wadRedeemFee, dec)         // nearest
wadRedeemAmount = convertToWad(redeemAmount, dec)
transfer redeemAmount; subtractLiquidityInternal(wadRedeemAmount)
```

OBSERVED consequence (accounting consistency): the legacy path calls
`subtractLiquidityInternal(wadRedeemAmount)` with `wadRedeemAmount = convertToWad(redeemAmount,dec)`,
i.e. the **same** rounded value that is transferred — the internal liquidity book and the token
payout agree to the wei. There is no gap between "booked redemption" and "paid assets" for a
rounding to hide in.

## M-348 (OBSERVED, the discriminator) — nearest, proven to the wei against a real event

Re-deriving the decoded legacy `Redeem` event of S25/M-036 case A (ipUSDC: 49,110.222371897724730839
ipUSDC, rate 1.318923456356705923, fee 0.5 %, USDC 6 dp) under both candidate models:

| field | FLOOR model | NEAREST model | measured on chain |
|---|---|---|---|
| `wadAssetAmount` | `64772624233189771580437` | **`64772624233189771580438`** | **`64772624233189771580438`** |
| `wadRedeemFee` | `323863121165948857902` | `323863121165948857902` | `323863121165948857902` |
| net transfer | 64,448.761112 USDC | 64,448.761112 USDC | 64,448.761112 USDC |

The measured gross equals the **nearest** model and is exactly **1 wei larger than the floor**
model ⇒ the deployed operator is round-half-up, NOT floor. (This also revises S25/M-076's phrasing
"mints floor (pool-favourable)": the primitive is nearest on *both* legs — mint and redeem — so it
is not systematically pool-favourable in either direction.)

Harness (offline, deterministic, re-runs both models and asserts the discriminator):

```
python3 findings/harness/redeem-rounding-check.py      # exit 0 => ALL PASS
```

## M-349 (INFERRED + bounding) — the worst case is dust and cannot be looped

Rounding-direction risk is a value leak only if it is (a) systematically in the *user's* favour and
(b) repeatable at a cost below the gain. Neither holds:

- **Not systematic.** `division` is nearest. On the gross amount the redeemer can gain < 1 wad wei
  (only when the fractional part is ≥ ½); the fee term can round the fee *down* by < 0.5 wad wei
  (redeemer gain) or *up* by < 0.5 wad wei (pool gain); the 6-dp conversion can round up by
  < 0.5·10¹² wad wei (≤ 0.5e-6 USDC). Net worst case per redeem: **< ~1 unit of the asset's
  smallest denomination** (≤ 2 wei at 18 dp, ≤ 1e-6 USDC/USDT).
- **Not loopable.** Every redeem pays `redeemFeeRate` (0.5 % = 5e15). On any non-dust size that fee
  is ~10¹⁵ wei, i.e. **≥ 10⁶× the maximum rounding gain**. A mint→redeem round trip returns
  `wad·(1−fee) ± dust`, always a net loss of the fee. Dust-only (1-wei) redeems face the
  `CANNOT_REDEEM_ASSET_AMOUNT_TOO_LOW` / `CANNOT_REDEEM_IP_TOKEN_TOO_LOW` guards and hit the AM
  rebalance/vault-liquidity floor measured in S24/S25, so they cannot be mass-issued for free.

INFERRED: the redeem rounding is correct-by-construction (nearest, symmetric with mint, booked =
paid). It is **not** a finding. The stETH/weETH 18-dp path has no lossy conversion step at all
(`convertWadToAssetDecimals` is the identity for 18 dp), so the only rounding there is the two
nearest divisions.

## Payability

Unchanged: **no finding, not payable.** This tick only characterises the in-scope redeem arithmetic
(`IporProtocolRouter 0x16d10400…26fd` → `AmmPoolsService*`); the rounding is bounded at dust and is
dominated by the 0.5 % fee. No payload candidate; S28 verdict stands. Not a new surface, not a bug.

---

## M-341b (OBSERVED) — standing watch, s69

```
WATCH 0x197ed24 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 float=0.025628328806696185 AM=31.405530135445557800 LP=30.359388204876339793 coverage=1.035303x rate=1.163201189062344263
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90577.737838 LP=92619.306451 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17202.646107 LP=17055.283167 surplus=898.585890 coverage=1.052687x
```

Block `0x197ed24` = **26,733,860**, ts **1798521791**, hash
`0x1a7420742845bb41fb48f261e1e77e48309da7739373213dbc003c2df2716787`. All six drift terms 0; 24
paused / 52 not-paused of 76 with 0 DISAGREE; WIRING GREEN. Coverage byte-identical to
s65/s66/s67/s68 (USDC surplus 708.639481 / USDT 898.585890 unchanged to the wei since M-045).
pycryptodome installed first (seventh tick in a row). Raw `findings/snapshots/watch-s69-20261229T0522Z/`.

## Reproduce from clean state

```bash
python3 -m pip install --quiet pycryptodome
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s69          # M-341b
python3 findings/harness/redeem-rounding-check.py                          # M-346..M-349, exit 0
```
