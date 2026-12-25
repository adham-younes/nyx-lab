# S25 — stETH pools service read end-to-end + MEASURED EXIT WALL on its AM vault — CANDIDATE (DoS-shaped, not yet payable)

Stage `s3c_steth_pools_service_static`. **Read-only** (post-window: grant `G-5c3e21e6a836` documented
expiry 2026-12-25T04:45Z has elapsed). No transaction, no fork, no gate-bound wrapper.
Pin: **block 26,705,170 / 26,705,174** (`eth_blockNumber` at 2026-12-25T05:0xZ), RPC
`https://ethereum-rpc.publicnode.com`, `eth_call` + `eth_getStorageAt` only.
Sources: Sourcify v2 bundle already on disk `findings/snapshots/20261225T0125Z/steth-service.json`
(`match` = runtimeMatch = creationMatch = match, solc 0.8.26+commit.8a97fa7a), extracted this tick to
`findings/snapshots/20261225T0505Z/src/` (40 files; `AmmPoolsServiceStEth.sol` 199 lines,
`AmmPoolsServiceBaseV1.sol` 291, `AmmLib.sol` 99, `AssetManagementLogic.sol` 45, `IporMath.sol`).
Harness (new): `findings/harness/steth-pools-nav-probe.py` (imports the pure-python keccak from
`pools-am-nav-probe.py`). Raw: `findings/snapshots/20261225T0505Z/{steth-pools-nav.raw,ammpools-params.raw}`.

Contract under review: `AmmPoolsServiceStEth` `0xcd96BA8995E6e0146df363b80e6f1F2B93fbEbBc` — the
delegatecall target the in-scope router `0x16d10400…26fd` uses for the stETH routes. Second live value
surface (LP 30.334758446188594069 stETH). Viewed end-to-end for the first time this tick; S24 read the
legacy variant, M-023 only probed the weETH variant.

## 1. Static census of the deployed build

**OBSERVED (source) — external state-changing surface = 5 functions:**

| function | gate | notes |
|---|---|---|
| `provideLiquidityStEth(beneficiary, stEthAmount)` | none (permissionless by design) | → `_provideLiquidity` (BaseV1:78) |
| `provideLiquidityWEth(beneficiary, wEthAmount)` | none; `wEthAmount > 0` | pulls WETH to the **router**, `withdraw`, then `_depositEth` |
| `provideLiquidityEth(beneficiary, ethAmount)` | none; `ethAmount > 0 && msg.value > 0` | `_depositEth` (Lido `submit`) |
| `redeemFromAmmPoolStEth(beneficiary, ipTokenAmount)` | none (permissionless by design) | → `_redeem` (BaseV1:108) |
| `rebalanceBetweenAmmTreasuryAndAssetManagementStEth()` | `AmmConfigurationManager.isAppointedToRebalanceInAmm(asset, msg.sender)` → `AmmPoolsErrors.CALLER_NOT_APPOINTED_TO_REBALANCE` | **not** permissionless |

Same gate posture as the legacy build (M-076): nothing unguarded that should be gated, and the only
gated writer is the rebalancer. Inherited immutables are all `public` (`asset`, `ipToken`, `ammTreasury`,
`ammStorage`, `ammAssetManagement`, `iporOracle`, `iporProtocolRouter`, `redeemFeeRate`,
`autoRebalanceThresholdMultiplier`, `stEth`, `wEth`), so the whole wiring is readable by `eth_call`
without a config getter.

**OBSERVED (live, pin 26,705,170) — wiring:**

```
asset                 = 0xae7ab96520de3a18e5e111b5eaab095312d7fe84 (Lido stETH, 18 dec)
ipToken               = 0xc40431b6c510aeb45fbb5e21e40d49f12b0c1f0c (in-scope ipstETH)
ammTreasury           = 0x63395edaf74a80aa1155db7cd9bba976a88dee4e (in-scope AmmTreasuryEthProxy)
ammStorage            = 0x08a8ec037df2e54194b397cd7c761631440197c6  (in-scope AmmStorageEthProxy)
ammAssetManagement    = 0xb8a451107a9f87fde481d4d686247d6e43ed715e (vault asset() == stETH: true)
stEth / wEth          = 0xae7ab9…fe84 / 0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2
redeemFeeRate         = 5000000000000000  (0.5 %)
autoRebalanceThresholdMultiplier = 1     (18-dec asset, 1x)
```

`findings/harness/steth-pools-nav-probe.py` reproduces every line (command at the end of this file).

**OBSERVED — order of operations, `_provideLiquidity` (BaseV1:78-106):**
cap check on `IAmmTreasuryBaseV2.getLiquidityPoolBalance() + wadAssetAmount` → `_getExchangeRate(actualLiquidityPoolBalance)`
→ `asset.safeTransferFrom(msg.sender → ammTreasury)` → `mint(beneficiary, wadAssetAmount*1e18/rate)` →
`_rebalanceIfNeededAfterProvideLiquidity` → event. Rate is read **before** the deposit is booked.

**OBSERVED — order of operations, `_redeem` (BaseV1:108-137):** `balanceOf(msg.sender)` check →
rate from the treasury's liquidity pool balance → `wadAssetAmount = ipAmount*rate/1e18` →
`amountToRedeem = convertWadToAssetDecimals(wadAssetAmount*(1e18-redeemFeeRate)/1e18)` →
`_rebalanceIfNeededBeforeRedeem(wadAmountToRedeem)` → `burn(msg.sender)` →
`asset.safeTransferFrom(ammTreasury → beneficiary)` → event. **No liquidity `require` and no storage
debit** — unlike the legacy build (S24) this lane never touches `AmmStorage` LP bookkeeping, because the
BaseV2 treasury derives its liquidity pool balance dynamically (see §3). An unreachable treasury float
therefore surfaces as a `safeTransferFrom` revert, not a bookkeeping hole: the tx is atomic.

## 2. Whole-balance credit: the source root cause of M-022/M-029/M-030 (new: read, not inferred)

**OBSERVED (source, `AmmPoolsServiceStEth.sol:170-198`)** — `_depositEth` does:

```solidity
try IStETH(stEth).submit{value: ethAmount}(address(0)) {
    uint256 stEthAmount = IStETH(stEth).balanceOf(address(this));   // <-- whole router balance
    if (stEthAmount > 0) {
        uint256 exchangeRate = _getExchangeRate(actualLiquidityPoolBalance);
        IStETH(stEth).safeTransfer(ammTreasury, stEthAmount);      // <-- whole balance moved
        uint256 ipTokenAmount = IporMath.division(stEthAmount * 1e18, exchangeRate);
        IIpToken(ipToken).mint(beneficiary, ipTokenAmount);
        ...
```

plus `provideLiquidityEth` requires only `msg.value > 0` — **there is no `msg.value >= ethAmount`
check** (compare `provideLiquidityWEth`, which is exact). So both fork results are now explained in code:
a donated/router-stranded stETH balance is credited (and transferred) in full to the next ETH/WETH
provider (M-029), and a 1-wei `msg.value` mints the whole `ethAmount` as long as somebody else's ETH sits
on the router (M-030). The router's `_returnBackRemainingEth` then refunds the router's whole ETH balance
to `msg.sender` (M-017/M-030). Direction of the defect: **donor-funded, never in-protocol** — no IPOR flow
strands stETH on the router (the 1 wei is the Lido share-rounding invariant, M-032), so it stays
informational. Recorded because the source line is the reproducible root cause a report would cite.

## 3. The valuation input, and why the S24 rate formula does NOT apply here

`_getExchangeRate(actualLiquidityPoolBalance)` (`BaseV1:180-191`) builds the model with
`assetDecimals: 18` and calls `AmmLib.getExchangeRate(model, liquidityPoolBalance)` — i.e. it passes the
**treasury's dynamic** `getLiquidityPoolBalance()`, *not* `AmmLib.getAccruedBalance()`. `AmmLib:39-48`
then prices `(liquidityPoolBalance - soap) / ipToken.totalSupply()` with `IporMath.division`
(round-half-up). `soap = 0` today (no open swaps, M-071).

**OBSERVED (pin 26,705,170):**

| quantity | value (wad) |
|---|---|
| `ipstETH.totalSupply()` | 26.099860015917819567 |
| treasury float `stETH.balanceOf(treasury)` | 0.025622013893001176 (**0.0845 % of LP**) |
| `treasury.getLiquidityPoolBalance()` | 30.334758446188594069 |
| `storage.getBalance()` | collatPF 0, collatRF 0, `liquidityPool` 0.36, `vault` 0.711770259375914196 |
| AM `balanceOf(treasury)` (shares) | 2,844,611,436,591,447,877,984 |
| AM `convertToAssets(shares)` (NAV) | 31.380906691671505371 |
| AM `maxWithdraw(treasury)` | 31.380906691671505371 → **NAV − maxWithdraw = 0 wei** |
| AM `totalAssets` / `totalSupply` / idle stETH | 1,973.197908309107333480 / 178,866.130025621427589414 / 2.249785440619148869 (0.114 % of totalAssets) |
| AM `maxDeposit(treasury)` | 2,176.844403810498330862 |
| router `getIpTokenExchangeRate(stETH)` | 1.162257515085827780 |
| treasury LP / supply (floor / half-up) | 1.162257515085827779 / **1.162257515085827780** |

**OBSERVED identity:** `treasury.getLiquidityPoolBalance() == float + maxWithdraw − storage.vault − storage.liquidityPool`
(31,406,528,705,564,509,265 − 711,770,259,375,914,196 − 360,000,000,000,000,000 = 30,334,758,446,188,595,069,
exact). Consequence: **the S24 storage-derived rate `(storage.liquidityPool + AM − storage.vault)/supply`
is wrong for this lane** — it returns 1.188862178317106277 vs the protocol's 1.162257515085827780, a
+2.29 % error, because the stETH lane never books LP into `AmmStorage` (0.36 stETH is a historical
residue) and prices from the treasury aggregation. Anyone re-deriving this pool's rate must use
`treasury.getLiquidityPoolBalance()`. (The BaseV2 treasury source is not in this snapshot; the identity is
OBSERVED arithmetic at one pin, not a code read — flagged so the next tick can pin the treasury build.)

**M-077 (OBSERVED) — H1 (as first framed) REFUTED on the stETH AM leg:** `maxWithdraw(treasury) == convertToAssets(shares)`
to the wei (31.380906691671505371 both, gap **0**). So no depositor mints below NAV and no redeemer is
priced below NAV through this vault, at this pin.
**CORRECTION (same tick, §7):** the sentence that followed in the first draft — "the vault sources liquidity
synchronously rather than from idle" — is **WRONG** and is withdrawn. Simulated `withdraw` proves the vault
pays **only its idle balance** (2.249785440619148869 stETH) and reverts `BALANCE_EXCEEDED` above it. The gap
between `maxWithdraw` and reality is therefore 100 % of the position minus idle (≈ 29.13 stETH), which is the
whole point of §7.

## 4. Rounding: the mint is half-up, not floor (corrects S24's phrasing)

**OBSERVED (source)** — `IporMath.division(x, y) = (x + y/2)/y` (half-up), and both builds use it:
`AmmPoolsServiceStEth.sol`→`BaseV1:98` `ipTokenAmount = division(wadAssetAmount*1e18, exchangeRate)` and the
legacy `AmmPoolsService.sol:240` are the *same expression*. S24/M-076's "mints floor (pool-favourable)" is
therefore imprecise: a depositor can receive up to **+0.5 ipToken wei** more than exact. The redeem leg is
half-up twice (`gross = division(ip*rate,1e18)`, `net = division(gross*(1e18−fee),1e18)`), and
`convertWadToAssetDecimals` is the identity for an 18-dec asset, so a redeemer can be over-paid by ≤ ~1 wei
per call while the pool's rate is recomputed from actual balances. Bound: ~1 wei/call ⇒ ~1e18 calls to move
one stETH of value, each paying gas and a 0.5 % fee ⇒ **not payable**. Recorded as a documentation
correction, not a vulnerability.

## 5. Live configuration (new: read out of router storage)

`AmmConfigurationManager` is an internal library over `StorageLibBaseV1`, `StorageId.AmmPoolsParams = 8`
⇒ slot `1_000_008`, mapping key `keccak256(abi.encode(asset, 1_000_008))`, packed
`{uint32 maxLiquidityPoolBalance, uint32 autoRebalanceThreshold, uint16 ratio}`.

**OBSERVED (pin 26,705,174, `eth_getStorageAt` on the in-scope router `0x16d10400…26fd`):**

| pool | maxLiquidityPoolBalance | autoRebalanceThreshold | ratio | raw |
|---|---|---|---|---|
| stETH | 4,294,967,295 (uint32 max) | 1 (1 stETH) | 10 = 0.10 % | `0x…0a00000001ffffffff` |
| USDC | 500,000,000 | 50 (thousands ⇒ 50k) | 500 = 5.00 % | `0x…01f4000000321dcd6500` |
| weETH | 4,294,967,295 | 0 | 0 = 0.00 % | `0x…ffffffff` |

Read at the **service** address instead, all three slots are **zero**: the params live only in the router
(delegatecall context). Consequences, OBSERVED-by-construction: a **direct** call to
`AmmPoolsServiceStEth` sees `maxLiquidityPoolBalance = 0`, so `provideLiquidity*` reverts
`LIQUIDITY_POOL_BALANCE_IS_TOO_HIGH`; and `_rebalanceIfNeededBeforeRedeem` sees ratio 0 ⇒
`calculateRebalanceAmountBeforeWithdraw` returns 0 ⇒ no vault withdrawal ⇒ a direct redeem larger than the
0.0256 stETH float reverts at `safeTransferFrom`. The router path is unaffected. Not a bug (the service is
documented "use only through the router"), but it means **a zero param read from service context is not
evidence that the router path is uncapped/frozen** — method note for future ticks.

Also OBSERVED: the stETH pool's `maxLiquidityPoolBalance` is uint32 max, so the pool-level deposit cap is
effectively unreachable (4.29e9 stETH); the binding constraint on the provide side is the **vault's**
`maxDeposit` (2,176.84 stETH at this pin), which is exactly the M-016 grief surface and is *not* a pool cap.

## 6. Asset-management rebalance maths (static, no new defect)

`AssetManagementLogic.calculateRebalanceAmountBeforeWithdraw(T, V, X, r) = roundHalfUp((T + V − X)(1 − r)) − V`;
withdrawing `−result` **before** the payout leaves `T' = r(T + V − X)` after the payout — i.e. the target
ratio is applied to the post-withdrawal total, which is correct. `divisionInt` rounds half away from zero
only when the remainder is strictly greater than half (so an exact .5 negative rounds *toward* zero, ≤1 wei
in the pool's favour). If `X > T + V` the expression goes negative and the vault withdrawal reverts
atomically — no state advantage. `calculateRebalanceAmountAfterProvideLiquidity` returns 0 when
`r == 0`, which is why the weETH pool (ratio 0) never auto-rebalances.

## 7. EXIT LIVENESS — measured, and it is NOT "no finding" (H2 answered the hard way)

The AM vault behind this pool is **`Fusion stETH looping Ethereum` (`fusnstETH`)** at
`0xb8a451107a9f87fde481d4d686247d6e43ed715e` — an IPOR Fusion **looping** strategy, not a plain
lending vault. That difference matters: M-075 measured the *USDC* vault and found it sources liquidity
synchronously (instant-withdraw fuses), and S24 concluded "no instant-liquidity wall". **That conclusion
must not be generalised to this vault.**

**M-081 (OBSERVED, pin 26,705,179–26,705,182, `eth_call` only)** — `IERC4626.withdraw` on `fusnstETH`
succeeds only up to the vault's **idle** stETH and reverts above it, while `maxWithdraw(treasury)`
still reports the full position:

| call (from = treasury `0x6339…eE4E`, owner = treasury) | result |
|---|---|
| `withdraw(0.001 stETH, T, T)` | OK, 89,866,139,252,517,144 shares |
| `withdraw(1 stETH, T, T)` | OK |
| `withdraw(2 stETH, T, T)` | OK |
| `withdraw(2.249785440619149175 stETH, T, T)` (= idle to the wei) | OK |
| `withdraw(2.3 stETH, T, T)` | **revert `Error("BALANCE_EXCEEDED")`** |
| `withdraw(3 / 5 / 31.380906369263014234 stETH)` | **revert `Error("BALANCE_EXCEEDED")`** (the full-position call returns custom error `0xfe9cceec`) |
| `maxWithdraw(T)` / `maxRedeem(T)` | 31,380,906,333,439,848,250 / 2,844,611,436,591,447,877,984 (100 % of NAV) |
| vault `totalAssets` / idle stETH / `previewWithdraw(5)` | 1,973.197885783882913861 / 2.249785440619148869 / 52,558.547063520004451462 shares (preview succeeds — the revert is at execution, not pricing) |

**M-082 (OBSERVED, the same call the pool itself makes)** — on the redeem path `_redeem` calls
`IAmmTreasuryBaseV2(ammTreasury).withdrawFromAssetManagementInternal(W)` with
`W = V − round((T + V − X)(1 − r))` (`T` = treasury float 0.025622013893001176, `V` = `maxWithdraw`
31.380906333439848250, `r` = 0.001). Simulated from the router (`from = 0x16d10400…26fd`, the real caller):

| redeem size X | AM withdrawal W | result |
|---|---|---|
| 1.000000 stETH | 1,004,784,514,454,331,392 | OK |
| 2.000000 stETH | 2,003,784,514,454,331,392 | OK |
| 2.240000 stETH | 2,243,544,514,454,331,392 | OK |
| 2.250000 stETH | 2,253,534,514,454,331,392 | OK |
| 2.500000 stETH | 2,503,284,514,454,331,392 | **`Error("BALANCE_EXCEEDED")`** |
| 5.000000 stETH | 5,000,784,514,454,331,392 | **`Error("BALANCE_EXCEEDED")`** |
| 31.000000 stETH | 30,974,784,514,454,331,392 | **`Error("BALANCE_EXCEEDED")`** |
| control: same call from an EOA | — | `IPOR_008` (router-only) — proves the simulated caller is the privileged one |

**INFERRED (arithmetic, from the measured idle):** the largest single redeem the pool can serve at this
pin is `X_max = (idle − (V − (T+V)(1−r)))/(1−r) ≈ 2.2462 stETH`, i.e. **≈ 7.4 % of the 30.3348 stETH LP**
(measured bracket: 2.25 OK, 2.30 reverts). Each successful redeem consumes the vault's idle, so the total
exitable amount without an external unwind is ~2.25 stETH, after which further redeems revert.

**Impact, stated honestly:**
- OBSERVED: redeems above ~2.246 stETH revert atomically. No value is lost, no unit is mispriced —
  the ipToken rate (1.162257515085827780) is unchanged and the AM position's *accounted* value is intact.
- INFERRED: the pool's exit capacity is governed by a getter (`maxWithdraw`) that reports 100 % of NAV
  while the vault pays only its idle balance. Any LP whose position exceeds ~7 % of the pool cannot exit
  while the looping fuse holds no instant liquidity.
- UNKNOWN (must be read before any claim): (a) the vault's `getInstantWithdrawalFuses` /
  `instantWithdrawalFusesLength` configuration and whether a fuse is expected to cover this asset;
  (b) whether `BALANCE_EXCEEDED` is a *transient* strategy state (looping fuse mid-rebalance) or the
  designed behaviour of a looping vault; (c) whether the same wall exists on the weETH pool's vault.
- Not payable as it stands: no theft, no mispricing, no permanent loss — it is an exit-DoS *candidate*
  whose severity depends on (a)/(b). Recorded because it contradicts S24/M-075's generalisation and because
  it is the first measured path where `maxWithdraw` overstates what the protocol can actually convert.

## Verdict

**NO VALUE FINDING; ONE OPEN CANDIDATE (exit wall, §7).** The stETH value surface itself is clean: 5 entry
points (4 permissionless by design, 1 rebalancer-gated), rate read before booking, half-up rounding bounded
at ~1 wei per call, whole-balance credit/refund explained in source (donor-only), AM leg valued at NAV
(gap 0 wei). What the tick *did* find is a liveness asymmetry: the vault's `maxWithdraw` reports the whole
31.38 stETH position as withdrawable, the realized AM withdrawal reverts `BALANCE_EXCEEDED` above
2.249785440619148869 stETH (the vault's idle), and the pool's own redeem path inherits that bound
(≈2.2462 stETH per redeem, ≈7.4 % of LP).

**Next (s3d_steth_vault_fuse_config):** read the vault's instant-withdrawal configuration
(`instantWithdrawalFusesLength()`, `getInstantWithdrawalFuses()`, fuse addresses + markets, `getPriceOracleMiddleware`)
to decide whether the wall is by design (⇒ informational) or a misconfigured/absent fuse on a pool the AMM
treats as liquid (⇒ reportable DoS). Then repeat the withdrawal bracket on the weETH pool's vault. Read-only
`eth_call`, no tx.

## Exact commands

```bash
# 1. NAV / wiring / rate probe (read-only, eth_call only)
python3 findings/harness/steth-pools-nav-probe.py 26705170   # -> findings/snapshots/20261225T0505Z/steth-pools-nav.raw
# 2. AmmPoolsParams out of router storage (eth_getStorageAt at keccak(asset,1_000_008))
python3 - <<'PY'   # -> findings/snapshots/20261225T0505Z/ammpools-params.raw
import importlib.util
spec=importlib.util.spec_from_file_location("nav","findings/harness/pools-am-nav-probe.py")
nav=importlib.util.module_from_spec(spec); spec.loader.exec_module(nav)
head=int(nav.rpc("eth_blockNumber",[]),16); SLOT=1_000_008
for name,a in (("stETH","0xae7ab96520de3a18e5e111b5eaab095312d7fe84"),):
    k="0x"+nav.keccak256(bytes.fromhex(a[2:].rjust(64,"0"))+SLOT.to_bytes(32,"big")).hex()
    x=int(nav.rpc("eth_getStorageAt",["0x16d104009964e694761C0bf09d7Be49B7E3C26fd",k,hex(head)]),16)
    print(name, x&0xffffffff, (x>>32)&0xffffffff, (x>>64)&0xffff)
PY
```

### Exit-wall commands (§7)

```bash
# 3. IERC4626.withdraw on the stETH vault, from = treasury (read-only eth_call)
#    withdraw(uint256,address,address) = 0xb460af94
#    -> findings/snapshots/20261225T0505Z/steth-vault-withdraw-map.raw
#    OK: 1e15, 1e18, 2e18, 2249785440619149175 (idle to the wei)
#    revert Error("BALANCE_EXCEEDED"): 2.3e18, 3e18, 5e18 ; 31.380906369263014234e18 -> custom 0xfe9cceec
#    while maxWithdraw(T) = 31380906333439848250  (vault name() = "Fusion stETH looping Ethereum")
# 4. the pool's own call: treasury.withdrawFromAssetManagementInternal(uint256) = 0x666ffbe5
#    from = router 0x16d10400.. (the real caller) -> findings/snapshots/20261225T0505Z/steth-redeem-rebalance-sim.raw
#      redeem 2.250000 stETH -> withdraw 2253534514454331392 -> OK
#      redeem 2.500000 stETH -> withdraw 2503284514454331392 -> Error(BALANCE_EXCEEDED)
#      control: same call from an EOA -> IPOR_008 (router-only)
```
