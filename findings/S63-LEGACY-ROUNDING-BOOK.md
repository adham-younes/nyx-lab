# S63 — legacy 6-decimal rounding/fee book, measured end-to-end on a fork (M-199)

Stage `s3c_rounding_book`. **Read-only with respect to mainnet**: every state change below happens
inside a local anvil fork; no transaction was broadcast.
Pin: **block 26,719,736** (`https://ethereum-rpc.publicnode.com`, 2026-12-27T05:55Z), fork block from
the harness header (`# fork block 26719736`).
Harness: `findings/harness/legacy-rounding-book.sh` (+ `findings/harness/legacy-rounding-row.py`).
Raw: `findings/snapshots/20261227T0555Z/rounding-book.raw`.
Source: Sourcify `exact_match` bundle already on disk (`findings/snapshots/20261225T0350Z/`,
`AmmPoolsService.sol`, `IporMath.sol`, solc 0.8.26).

This closes the last value-bearing class the brief left unmeasured (S61 §4c): the 6-decimal
fee/truncation book on the legacy USDC/USDT route, which until now was bounded only by the *static*
argument in S12/M-021 and S24.

## Why this measurement was missing

S24 concluded "the pool books exactly what it pays out; the only slack is the half-up conversion,
≤ 0.5 asset unit per redeem (direction: redeemer-favourable but debited in full ⇒ **net-zero for the
pool**)". Two things had never been measured: (a) whether the debit really equals the payout, and
(b) what the half-up conversion is worth *to a round-tripper* rather than to the pool's books.

## What was measured

For each size x (asset units): `provideLiquidityUsdc(BEN, x)` from an impersonated EOA, then
`redeemFromAmmPoolUsdc(BEN, minted)` with **exactly** the ipToken amount the provide minted, in the
same fork. Balances of the EOA and of the treasury, and the AmmStorage `liquidityPool` bucket, are
read before/after each leg, so the deltas are direct observations, not a model.

Deployed configuration read at the pin (`getAmmPoolServiceConfiguration`):

| field | USDC | USDT |
|---|---|---|
| ipToken | `0x7c0e72f431FD69560D951e4C04A4de3657621a88` | (config) |
| ammStorage | `0xB3d1c1aB4D30800162da40eb18B3024154924ba5` | (config) |
| ammTreasury | `0x137000352B4ed784e8fa8815d225c713AB2e7Dc9` | (config) |
| decimals | 6 | 6 |
| redeemFeeRate | `5e15` (0.5 %) | `5e15` |
| redeemLpMaxCollateralRatio | `1e18` | `1e18` |

## M-199 — results (OBSERVED)

USDC, rate at the pin ≈ `1.319223e18`:

| x (units) | ipToken minted (wad) | gross (wad) | fee (wad) | net = gross−fee | payout (units) | LP debit (wad) | delta = payout_wad − net | round-trip net |
|---|---|---|---|---|---|---|---|---|
| 1 | 758,021,964,676 | 999,999,999,999 | 4,999,999,999 | 995,000,000,000 | **1** | 1,000,000,000,000 | **+5,000,000,000** | **0** |
| 2 | 1,516,043,930,302 | 1,999,999,999,999 | 9,999,999,999 | 1,990,000,000,000 | **2** | 2,000,000,000,000 | **+10,000,000,000** | **0** |
| 3 | 2,274,065,896,853 | 2,999,999,999,999 | 14,999,999,999 | 2,985,000,000,000 | **3** | 3,000,000,000,000 | **+15,000,000,000** | **0** |
| 6 | 4,548,131,796,554 | 5,999,999,999,999 | 29,999,999,999 | 5,970,000,000,000 | **6** | 6,000,000,000,000 | **+30,000,000,000** | **0** |
| 1,000,000 (1 USDC) | 758,021,966,558,949,689 | 1e18 | 5e15 | 9.95e17 | 995,000 | 995,000e12 | 0 | **−5,000 units** |
| 100,000,000 (100 USDC) | 75,802,192,610,592,825,963 | 1e20 | 5e17 | 9.95e19 | 99,500,000 | 9.95e19 | 0 | **−500,000 units** |

USDT (rate ≈ `1.328229e18`) reproduces the same shape at x = 1 and x = 1,000,000.

**OBSERVED (debit):** in every row `lp_debit == payout_wad` exactly and `treasury_debit == payout`.
S24's bookkeeping statement is confirmed: `subtractLiquidityInternal(convertToWad(redeemAmount))`
debits the bucket by exactly the units paid out (`AmmPoolsService.sol:391-398` builds
`wadRedeemAmount = convertToWad(redeemAmountLocal, decimals)`), and the ERC-20 transfer is that same
`redeemAmountLocal`.

**OBSERVED (the conversion):** `delta = payout_wad − net_wad` is the value the redeemer receives over
what the burned ipToken was worth. It is `+5e9 … +3e10` wad in the sub-unit rows and `0` in the
1- and 100-USDC rows. All measured deltas are inside the source bound (see M-200).

**OBSERVED (fee cancellation):** for a round trip of an exact whole number of asset units, the
half-up conversion returns exactly the 0.5 % fee (`delta == fee` in all four sub-unit rows) ⇒
**round-trip net = 0**. A round trip of ≤ 100 USDC therefore pays no fee at all, because 0.5 % of
100 USDC = 0.5 unit is exactly the maximum rounding gain. Above that the fee is paid normally
(1 USDC → −5,000 units, 100 USDC → −500,000 units).

## M-200 — the bound, from source (OBSERVED source, arithmetic)

```solidity
// IporMath.sol:50-58
function convertWadToAssetDecimals(uint256 value, uint256 assetDecimals) internal pure returns (uint256) {
    if (assetDecimals == 18) { return value; }            // identity  <-- stETH / weETH / DAI
    else if (assetDecimals > 18) { return value * 10 ** (assetDecimals - 18); }
    else { return division(value, 10 ** (18 - assetDecimals)); }   // division = (x + y/2)/y
}
```

For a 6-decimal asset `payout = (net + 5e11) / 1e12` (integer), so
`delta = payout·1e12 − net = (5e11 − (net mod 1e12)) mod 1e12 ∈ [0, 5e11)` **wad = at most 0.5 asset
unit = 5e-7 USDC/USDT per redeem**, independent of notional. For an 18-decimal asset the branch is
identity ⇒ delta ≡ 0 ⇒ the BaseV1 pools (stETH, weETH) and the DAI pool have **no** rounding book.
The whole class is therefore confined to USDC/USDT and bounded at half a micro-dollar per call.

**INFERRED:** the delta is paid out of the LP bucket, not out of thin air — the bucket drops by
`payout_wad` while the burned ipToken was worth `net_wad`, so the exchange rate of the remaining
holders falls by `delta / supply`. When the 0.5 % fee ≥ 0.5 unit (notional ≥ 100 units) the delta is
fee-funded and the pool still earns; below that the pool earns nothing and can lose up to
`0.5 unit − fee` (≈ 4.975e-7 USDC) per redeem.

## Payability (M-201)

- Best attacker cycle: `provide(x)` then `redeem(minted)`. The provide leg mints with **floor**
  (`AmmPoolsService.sol:239`, pool-favourable), so the only gain is the redeem delta.
- **Max gain per cycle = 5e11 wad = 5e-7 USDC.** Measured round-trip net is `0` for x ≤ 100 units and
  negative above — there is no positive-value cycle at any size.
- Measured gas per cycle at this pin: provide 222,744–222,954; redeem 201,600–207,454 (OBSERVED,
  receipts of the fork txs). ≈ 4.3e5 gas ⇒ ≥ 4.3e14 wei ≈ 4.3e-4 ETH **at 1 gwei**. The cost exceeds
  the maximum gain by > 10^5 for any ETH price above a cent.
- `batchExecutor` can stack N redeems in one tx, which multiplies the bound by N, but per-item gas
  (≈ 2e5) scales faster than the 5e-7-USDC item gain.
- **Verdict: NOT PAYABLE.** Informational at most: the 0.5 % redeem fee is not enforced below a
  ~100-unit notional (it is exactly cancelled by the half-up conversion), and each redeem moves at
  most 0.5 micro-unit of value from the remaining LPs to the redeemer.

## Corrections to earlier notes

- S24 §"the only slack … ⇒ net-zero for the pool": the **bookkeeping** is net-zero (debit == payout,
  re-confirmed here), but the **economics** are not — the redeemer's delta comes out of the LP
  bucket's value. Bound unchanged, wording corrected.
- S12/M-021 (the `depositToAssetManagementInternal` / `withdrawFromAssetManagementInternal`
  half-up) remains as measured: router-only, amount not attacker-chosen, ≤ 0.5 unit per rebalance.

## Exact commands

```bash
# install (this sandbox was ephemeral again): foundry 1.11.0 release tarball, sha256 verified
curl -sL -o foundry.tar.gz https://github.com/foundry-rs/foundry/releases/download/v1.11.0/foundry_v1.11.0_linux_amd64.tar.gz
sha256sum foundry.tar.gz   # efd0d8fedb6d8d07c33a66ce3743fe146b63d5f7f673f3e5b77538a0e9088b99
tar xzf foundry.tar.gz -C ~/.foundry/bin

RPC=https://ethereum-rpc.publicnode.com bash findings/harness/legacy-rounding-book.sh
```

Harness mechanics (worth keeping): the spender of the `transferFrom` is the **router** (the pools
service runs as a delegatecall, so `msg.sender` stays the EOA but the ERC-20 caller is the router) —
an allowance to the treasury is the wrong thing to set. Balance/allowance storage slots measured on
this build: USDC 9 / 10, USDT 2 / 5, ipUSDC `_balances` 2. All state was injected with
`anvil_setStorageAt`; nothing left the machine.
