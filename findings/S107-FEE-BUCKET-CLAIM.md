# S107 — the protocol fee buckets: booked ≠ claimable, and which limit binds (M-387 … M-390)

Tick `s80`, 2026-12-30T03:0xZ (sandbox clock). Stage `post_window_readonly` (grant `G-5c3e21e6a836`
expired 2026-12-25T04:45Z).
**Read-only: `eth_call` / `eth_getBlockByNumber` + Sourcify v2 sources. No transaction, no fork, no gate.**
Pins: 26,740,326 / 331 / 335 / 336 (RPC `https://eth.drpc.org`; every number below is bit-identical across
the pins except the stETH float, which moves with the Lido rebase).
Harness (new, one command): `RPC=https://eth.drpc.org python3 findings/harness/fee-bucket-claim.py [blk]`.
Raw: `findings/snapshots/s80-20261230T03xZ/{fee-bucket-claim-final.raw, steth-edge-direct.raw,
usdt-bucket-bisect.raw, gov-service-locate.txt, gov-service-abi.txt, gov-service-source.txt,
legacy-storage-source.txt, legacy-balance-layout.txt}`.

Per-tick watch (first command of the tick):

```
WATCH 0x1980659 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025630026264454309 AM=31.413675929546492300 LP=30.367535696435032404 coverage=1.035293x rate=1.163513355164144181
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90582.293657 LP=92623.862270 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17203.349656 LP=17055.986716 surplus=898.585890 coverage=1.052684x

# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

(OBSERVED: coverage / surplus identical to s65–s79. stETH `AM` −3.8e-9 vs the s79 pin = the vault accrual.)
Per-tick fee (`fee-update-watch.py`): `getWithdrawFee()` = **10,831,954,427,582,520** at pins 26,739,817 /
26,739,885 / 26,739,935 / 26,740,312 (the s76 plateau), `idle` bit-identical `2,251,443,348,425,784,830`,
`bound` `2,276,097,937,558,129,049` ⇒ **no re-bisect**.

---

## M-387 (OBSERVED) — the claim path, its gate, and the two independent limits

The LP claim of every in-scope treasury excludes the protocol's own buckets
(`AmmTreasuryBaseV2.sol:85-97`, re-derived in S98/M-355b):

    LP = wad(float) + wad(AM.maxWithdraw(treasury)) − collatPF − collatRF
         − iporPublicationFee − treasuryBucket − liqDeposits

The tokens behind those buckets leave only through
`AmmGovernanceServiceBaseV1.transferToTreasury` / `transferToCharlieTreasury`
(address `0xb64f7130…0470`, delegatecalled by the router; source pulled from Sourcify this tick):

```solidity
require(msg.sender == poolConfig.ammPoolsTreasuryManager,  CALLER_NOT_TREASURY_MANAGER);   // IPOR_404
amount = IporMath.convertWadToAssetDecimals(wadAssetAmountInput, poolConfig.decimals);      // half-up
wad    = IporMath.convertToWad(amount, poolConfig.decimals);
IAmmStorage(...).updateStorageWhenTransferToTreasuryInternal(wad);   // BOOK: reverts IPOR_326
IERC20Upgradeable(asset).safeTransferFrom(poolConfig.ammTreasury, poolConfig.ammPoolsTreasury, amount); // CASH
```

So each path has **two independent limits** — the BOOK (the bucket the storage mutator debits, from the
2023 `AmmStorage.sol`: `require(transferredAmount <= _balances.treasury, "IPOR_326")` /
`… iporPublicationFee, "IPOR_322"` / `require(transferredAmount > 0, "IPOR_006")`) and the **CASH** (the
treasury balance `safeTransferFrom` can pull). The path never touches the AM vault.

Role holders (OBSERVED, `router.getAmmGovernancePoolConfiguration(asset)`, 9 words × 4 assets):
`poolsTreasury 0x558c8eb9…b7e0`, `charlieTreasury 0x75dc1059…299f`, and **the same address
`0xb7be8279…3459` holds both manager roles on all four assets**. EOA control at every pin:
`IPOR_404` / `IPOR_406` (S2e/S13 re-confirmed, now per path).

## M-388 (OBSERVED, wei-exact) — the stETH fee claim is CASH-bound at 2.39 % of what is booked

At pins 26,740,332–336:

| term | value (stETH) |
|---|---|
| treasury float (`stETH.balanceOf(0x6339…)`) | **25,630,026,264,454,309 wei** = 0.025630026 |
| `treasuryBucket` | 711,770,259,375,914,196 = 0.711770259 |
| `iporPublicationFee` | 360,000,000,000,000,000 = 0.360000000 |
| booked claim (pub + treasury) | **1,071,770,259,375,914,196 = 1.071770259 = 3.529329 % of the pool's LP claim** |
| cash cover | **0.023914×** |

Claim simulation from the role holder (eth_call, nothing broadcast):

```
transferToTreasury(stETH, 25630026264454308) = OK      (-1)
transferToTreasury(stETH, 25630026264454309) = OK      (float)
transferToTreasury(stETH, 25630026264454310) = OK      (float+1)   <- edge
transferToTreasury(stETH, 25630026264454311) = REVERT BALANCE_EXCEEDED   (float+2)
transferToCharlieTreasury(stETH, …same four amounts) = same pattern
```

`BALANCE_EXCEEDED` is **Lido's** message, not IPOR's: `transferFrom` converts the wei amount to *shares*
(`getSharesByPooledEth`, floor) and compares against `sharesOf`. Measured at the same pin:

```
stETH.balanceOf(treasury)=25630026264454309   sharesOf(treasury)=20450118870131425
getSharesByPooledEth(balance+0) = 20450118870131424   (-1 share, transferable)
getSharesByPooledEth(balance+1) = 20450118870131425   ( 0, transferable)   <- the +1 wei
getSharesByPooledEth(balance+2) = 20450118870131426   (+1, BALANCE_EXCEEDED)
```

OBSERVED: the maximum the protocol can claim on the stETH pool today is the treasury's **float (+1 wei,
share flooring)** = **97.6 % of its booked fee revenue is not claimable in cash**; it needs a separate
`withdrawFromAssetManagement` first. INFERRED: this is revenue *liveness*, not a loss — the booking is
already excluded from the LP claim, and paying it out later reduces `maxWithdraw` by the same amount.

## M-389 (OBSERVED, wei-exact) — legacy pools are BOOK-bound, and the wad→asset conversion is half-up

`AmmStorage.getExtendedBalance()` = `(collatPF, collatRF, liquidityPool, vault, iporPublicationFee, treasury)`
(source read this tick; the BaseV1 `getBalance()` is a **different 5-word layout** — rule 54). Buckets are
stored in **wad** on both builds. Bisected maxima from the role holder (block 26,740,336):

| pool | float (cash) | `treasury` book | `pubFee` book | claim | max `toTreasury` | max `toCharlie` | binds |
|---|---|---|---|---|---|---|---|
| USDC | 2,750.208094 | 323.624163078 | 380.000000000 | 703.624163078 | **323.6241635** | **380.0000005** | BOOK (3.909× cover) |
| USDT | 751.222950 | 435.560885666 | 460.000000000 | 895.560885666 | **435.5608855** | **460.0000005** | BOOK per path (**0.839× cover**) |

OBSERVED: the boundary is not the bucket itself but
`unit*1e12 + 5e11 − 1` with `unit = floor(bucket/1e12)` — i.e. `IporMath.division` rounds **half-up** on
`convertWadToAssetDecimals`, so each claim leaves ≤ 1 asset unit of dust in the bucket (USDC: 0.078294877047
stays booked; USDT: 0.165680743737). Verified both sides: `435560885499999999999` OK /
`435560885500000000000` → `IPOR_326`; `460000000499999999999` OK / `460000000500000000000` → `IPOR_322`.

INFERRED (arithmetic on two measured numbers, not a sequence): USDT's two buckets total **895.560885666**
against **751.222950** of cash, so a *full* revenue sweep is cash-blocked even though each path is
individually book-bound; USDC's claim is covered 3.9×.

## M-390 (OBSERVED) — weETH books no fees at all, and `liqDeposits` is 0 on all four pools

`weETH` treasury: `collatPF=0 collatRF=0 iporPublicationFee=0 treasuryBucket=0 liqDeposits=0` ⇒ every claim
reverts on amount alone: `0` → `IPOR_006` (NOT_ENOUGH_AMOUNT_TO_TRANSFER), `1` → `IPOR_326` / `IPOR_322`.
The whole 0.486320372 weETH float is LP money; the protocol has nothing to take, and the pool's
`liquidityPool` is not reduced by any fee bucket. `liqDeposits = 0` on stETH, weETH, USDC and USDT, so the
sixth term of the LP identity is inert at this pin (no stale deposit book).

---

## Payability

**No payable candidate; S28 verdict unchanged.** Every term above is reachable only by the role holder
`0xb7be8279…3459` (an EOA gets `IPOR_404` / `IPOR_406` at every pin), no third party can touch the
treasury, the AM vault or any LP balance through this path, and the observations are protocol-revenue
liveness (book > cash) — the same shape as the AM exit wall (S26/S94), not a fund loss.

## Method (binding, extends the set)

- **71. "booked" is not "claimable":** the claim bound is `min(book, cash)` and the two live in different
  units (wad book, asset-decimal cash). Measure both and *name which binds* — here the stETH book is 42×
  its cash cover while USDC's cash cover is 3.9×, on the same code shape.
- **72. a role-gated value path is measurable read-only with `eth_call` under `from=<role>`** — no
  impersonation, no transaction, and the EOA control in the same run proves the gate is real.
- **73. `BALANCE_EXCEEDED` at `balanceOf+2` is Lido share flooring, not an off-by-one bug:** stETH
  `transferFrom` checks *shares*, so the last transferable wei is `balanceOf+1` whenever
  `getSharesByPooledEth(balance) = sharesOf − 1`.
