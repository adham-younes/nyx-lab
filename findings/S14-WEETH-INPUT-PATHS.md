# S14 — weETH provide input paths (M-025), fresh 4-pool pin (M-026), fork-account method rule (M-027)

Tick: 2026-12-25T01:2xZ · read-only (eth_call + local anvil fork; no mainnet transaction)
Surface: the two never-measured input paths of the in-scope router's generic weETH provide, plus a drift pin.
Harnesses:
`findings/harness/weeth-input-paths-probe.sh` -> `snapshots/20261225T0102Z/weeth-input-paths.raw`
`findings/harness/weeth-msgvalue-refund-probe.sh` -> `snapshots/20261225T0102Z/weeth-msgvalue-refund.raw`
`findings/harness/basev1-pool-pin.sh` -> `snapshots/20261225T0102Z/basev1-pin.raw`
`findings/harness/invariant-probe.sh` (BLOCK-pinned) -> `snapshots/20261225T0102Z/solvency-pin.raw`

## 0. Deployed-era source of the reached contract (OBSERVED)

`provideLiquidity(address poolAsset, address inputAsset, address beneficiary, uint256 amount)` on the router
delegatecalls `AmmPoolsServiceWeEth` `0x6966defb920d4d0aa8886feddc7f84e1b1c5a318` (Sourcify `match`,
solc 0.8.26+commit.8a97fa7a). Because it is a `delegatecall`, inside the service `address(this)` **is the router**
and `msg.sender` is the external caller — that is why every branch passes `iporProtocolRouter` as the "from"
address and why the ETH/WETH branches credit the router's ether.fi claim.

Branch selection is by **parameter value**, not by selector (OBSERVED, source):

```
poolAsset == weEth && inputAsset == weEth -> _provideLiquidityWeEthToAmmPoolWeEth(beneficiary, amount, msg.sender)
poolAsset == weEth && inputAsset == eEth  -> wrap(amount from msg.sender)            -> provide(..., router)
poolAsset == weEth && inputAsset == eth   -> require(msg.value == amount)            -> deposit -> wrap -> provide
poolAsset == weEth && inputAsset == wEth  -> transferFrom WETH -> withdraw -> deposit -> wrap -> provide
otherwise                                 -> IporErrors.UnsupportedAssetPair
```

`_depositEthToEethLiquidityPoolExternal` credits `getTotalEtherClaimOf(iporProtocolRouter)` — the router's
**whole** claim, not the delta (the M-024 class, already recorded).

## 1. M-025 — all four input paths mint the same ipweETH per unit of value; no residue, no allowance leak, msg.value refunded (OBSERVED, fork)

Fork at pin 26,703,977 (`weeth-input-paths.raw`), four independent callers, 0.1 ETH of value each:

| path | ipweETH minted | router ETH | router WETH | router eETH | router weETH |
|---|---|---|---|---|---|
| `inputAsset = ETH` (control) | 81,164,939,487,462,887 | 0 | 0 | 1 wei | 0 |
| `inputAsset = WETH` | 81,164,939,487,462,887 | 0 | 0 | 1 wei | 0 |
| `inputAsset = eETH` | 81,164,939,487,462,886 | 0 | 0 | 1 wei | 0 |
| `inputAsset = weETH` (control) | 81,164,939,487,462,886 | 0 | 0 | 1 wei | 0 |

Spread = **1 wei** across all four routes. Each mint equals `amount * 1e18 / rate` with the live rate taken
*before* the transfer (rate at fork = 1.108586957762390198, ipweETH supply 438,684,912,160,995,870, treasury
weETH 486,320,372,188,819,783) — i.e. the unwrap/wrap step introduces no measurable loss and no free weETH.

Residue / allowance after every call: `router ETH = 0`, `WETH = 0`, `weETH = 0`, `eETH = 1 wei` (the pre-existing
dust, unchanged from the start of the fork), `eETH.allowance(router -> weETH) = 0`, `WETH.allowance(caller -> router)
= 0` (fully consumed). The service's `approve(weEth, inputAssetAmount)` inside `_wrapEethToWeEth` is consumed by
`weETH.wrap` in the same call, so no standing allowance is created — no third party can pull the router's eETH.

## 2. M-025b — `msg.value` attached to a non-ETH input path is refunded to `msg.sender`, not to `beneficiary` (OBSERVED, fork)

`weeth-generic-provide` is `payable`; only the `inputAsset == ETH` branch validates `msg.value`. Measured with
**fresh random accounts** (see M-027), each reconciled wei-for-wei against `gasUsed * effectiveGasPrice`
(`weeth-msgvalue-refund.raw`, pin 26,703,986):

| case | delta (ETH) | gas fee | value kept |
|---|---|---|---|
| WETH path + 0.05 ETH `msg.value`, beneficiary = self | −19,733,232,167,710 | 19,733,232,167,710 | **0** |
| weETH path + 0.05 ETH, beneficiary = self | −5,393,179,848,000 | 5,393,179,848,000 | **0** |
| weETH path + 0.05 ETH, **beneficiary = third party** | −2,547,290,397,000 | 2,547,290,397,000 | **0** |
| ETH path, `msg.value` 0.15 for a 0.1 amount | reverted `0x5ed911de` = `WrongAmount("IPOR_006", 150000000000000000)` | — | atomic |

Third-party beneficiary received **0 ETH** and the ipweETH — so the refund target is `msg.sender` (the router's
`_returnBackRemainingEth` sends `address(this).balance` to `msg.sender`), and the extra ETH is never permanently
retained: `router ETH = 0` after each call. Over-sending on the ETH branch is rejected outright rather than
refunded. **No stranded value, no finding** — this closes the last open item of the S13/M-017 residue class.

## 3. M-027 — METHOD RULE (binding): anvil's default accounts carry EIP-7702 delegation on mainnet; every ETH-delta measurement made with them is invalid (OBSERVED)

First run of the refund check used anvil account #1/#2 and reported `value_kept = 0.05 ETH` for both non-ETH
paths, i.e. "the excess is stolen". That was an artifact:

```
$ cast code 0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC  -> 0xef01008a67b5020ee254ef48e3b6a04927f39baf7e408a
$ cast code 0x70997970C51812dc3A010C7d01b50e0d17dc79C8  -> 0xef01008a67b5020ee254ef48e3b6a04927f39baf7e408a
```

`0xef0100 || delegate` is an EIP-7702 delegation designator: the well-known test-key addresses are delegated to a
sweeper on mainnet. `debug_traceTransaction` with `callTracer` shows the honest flow — router refunds 0.05 ETH to
the caller (`CALL … value=0xb1a2bc2ec50000`), and then the caller's 7702 delegate immediately forwards it to
`0xcc04506d439d338bde8ebbb074f17a54b7673b95` (`gasUsed 0`, destination has no code). The balance delta therefore
shows the value as "kept" even though the protocol returned it.

Rule for all later ticks: for any ETH-value accounting, generate fresh keys with `cast wallet new`,
`anvil_setBalance` + `anvil_impersonateAccount` them, and reconcile against the receipt's
`gasUsed * effectiveGasPrice`. Never use `0xf39F…`, `0x7099…`, `0x3C44…`, `0x90F7…` for value tests.
Retroactive check: S10/M-017 (ETH refund) is consistent with this — re-measured here with clean accounts and the
same verdict (exact refund); its quoted net-spend arithmetic used a default account and should be read as
"refund observed via router balance returning to 0", not as a precise sender delta.

## 4. M-026 — fresh 4-pool solvency pin at 26,703,987, no drift (OBSERVED)

`invariant-probe.sh` (legacy USDC/USDT via router lens + `AmmStorage.getExtendedBalance`) and
`basev1-pool-pin.sh` (stETH/weETH, which the lens rejects with `IPOR_017`, computed from raw state):

| pool | assets | liabilities | delta / coverage |
|---|---|---|---|
| USDC (legacy) | 93,292.560133 | 93,287.544814814812560127 | **+5.015318194987439873** |
| USDT (legacy) | 17,951.385633 | 17,951.355628221559830288 | **+3.025004778440169712** |
| stETH (BaseV1) | 31.406571406778365230 (treasury 0.025622013893001175 + AM maxWithdraw 31.380949392885361057) | LP 30.334801147402448036 | rate 1.162259151156435966, `rate*supply − LP = −1e-8`, full-exit coverage **1.040534x** |
| weETH (BaseV1) | 0.486320372188819794 (AM empty) | LP 0.486320372188819783 | rate 1.108586957762390135, `rate*supply − LP = −1e-10`, full-exit coverage **1.005025x** |

weETH coverage is exactly `1/0.995` — assets equal LP to 11 wei, so the 0.5% redeem fee is pure surplus and the
pool is exactly backed. stETH carries a 4.05% buffer (AM position + treasury float). The two standing surpluses on
the legacy pools are unchanged from M-011 (+5.016 / +3.025 at an earlier pin; now +5.0153 / +3.0250), i.e. no
value has leaked in the intervening ~200 blocks.

Note on the legacy lens: at this pin `getAmmBalance(USDC).liquidityPool = 92,583.920651726717683080` while
`AmmStorage.getExtendedBalance().liquidityPool = 91,357.971575726717683080`; the +1,225.949076 gap is the accrued
(unbooked) AM interest, down from +1,231.037105 at pin 26,703,779 because AM `maxWithdraw` moved — INFERRED: the
lens re-derives the bucket each block, the storage is only written on rebalance. Identity unaffected (both sides
use the accrued value). Deposits on both legacy pools remain capped (M-012), so the forfeited interest stays
pool-favourable and uncapturable.

## 5. Verdict

- M-025/M-025b: **no finding**. The weETH input-asset routing is value-conservative to 1 wei, leaves no residue and
  no standing allowance, refunds unattached `msg.value` to the payer, and refuses over-send on the ETH branch. The
  only reachable asymmetry is the already-recorded whole-claim credit (M-024), which needs a donor.
- M-026: **no finding**. All four in-scope pools are backed at this pin; nothing has drifted.
- M-027: method correction; no product impact.

Class "weETH provide input paths / msg.value handling" is CLOSED.
