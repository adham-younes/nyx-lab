# S95 — the stETH fee identity does NOT generalise: three different AM vault builds, three different instant limits (M-341 … M-346)

Tick s68 · 2026-12-29T05:0xZ (sandbox clock) · read-only: `eth_call` / `eth_getStorageAt` /
`eth_blockNumber` / `eth_getCode` only; no transaction, no fork, no gate operation.
Stage: `post_window_readonly` (grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; renewal
operator-held, see `findings/RENEWAL-REQUEST.md`).

The s67 verdict (S94/M-339) was that the stETH exit wall is the vault's own withdraw fee
`bound = ceil(idle·1e18/(1e18−fee))`. That model was wrong for 40 ticks on one vault, so this
tick asked the falsifiable question the brief queued: **does the same fee arithmetic govern the
other three IPOR AM vaults?** Answer: **no — they are a different contract build with no withdraw
fee at all**, and the real instant limit on each is set by its instant-withdrawal fuses.

| vault | build (Sourcify) | withdraw fee | fuses | measured instant bound |
|---|---|---|---|---|
| stETH `0xb8a45110…715e` | 65 sources, `WithdrawManager` `0xad88f84c…` | **1.092226012936145 %** (S94) | **0** | `ceil(idle/(1−fee))` = idle·1.01104 |
| USDC `0x43Ee0243…7cA2` | **47 sources**, exact_match 5453398 | **absent from this build** | 6 | **idle + 8,248 wei** (≈ no fuse liquidity) |
| USDT `0xAbAb980f…8E3e` | **47 sources**, exact_match 5453248 | **absent from this build** | 7 | **maxWithdraw = 1.548× idle** (fuses pay the rest) |
| DAI `0x20e934c7…9ac44` | 47-source family (same asset()/fuse layout) | not readable (no `WithdrawManager` slot) | 4 | UNMEASURED (no known share holder read this tick) |
| weETH `0x087b4042…a860` | `WithdrawManager` `0x8e0918e2…cdf9` (8,872 B) | **0 (measured, 32-byte return)** | 0 | no wall to measure: idle 0, TA 0, TS 0 |

---

## M-341 (OBSERVED) — standing watch, s68

```
WATCH 0x197ecc3 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 float=0.025628328806696185 AM=31.405533684702389700 LP=30.359391754133171685 coverage=1.035303x rate=1.163201325049925412
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90576.713836 LP=92618.282449 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17202.652588 LP=17055.289648 surplus=898.585890 coverage=1.052687x
```

Command: `python3 -m pip install --quiet pycryptodome` then
`env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s68`
(raw `findings/snapshots/watch-s68-*`). All six drift terms 0; USDC surplus 708.639481 /
USDT 898.585890 unchanged to the wei since M-045 (sixth tick needing pycryptodome on a fresh sandbox).

## M-342 (OBSERVED + INFERRED) — the three stable vaults are an OLDER build with **no withdraw fee**

Deployed source pinned by exact bytecode match (Sourcify v2, the route recorded at s67):

```
GET https://sourcify.dev/server/v2/contract/1/0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2?fields=all
  match exact_match  matchId 5453398  name PlasmaVault  solc 0.8.26+commit.8a97fa7a  47 sources
GET https://sourcify.dev/server/v2/contract/1/0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e?fields=all
  match exact_match  matchId 5453248  name PlasmaVault  solc 0.8.26+commit.8a97fa7a  47 sources
```

OBSERVED in that build's `PlasmaVault.withdraw()`:

```solidity
_realizeManagementFee();
uint256 totalAssetsBefore = totalAssets();
_withdrawFromMarkets(assets_ + WITHDRAW_FROM_MARKETS_OFFSET, IERC20(asset()).balanceOf(address(this)));
_addPerformanceFee(totalAssetsBefore);
return super.withdraw(assets_, receiver_, owner_);          // pays the FULL assets_
```

with `WITHDRAW_FROM_MARKETS_OFFSET = 10`. There is **no** `feeSharesToBurn`, no
`WithdrawManager(...).canWithdrawFromUnallocated(...)`, and the stETH build's
`WITHDRAW_MANAGER` storage pointer does not exist in this build's `PlasmaVaultStorageLib`
(that library in the 47-source build has `CFG_PLASMA_VAULT_FEE_CONFIG`,
`CFG_PLASMA_VAULT_INSTANT_WITHDRAWAL_FUSES_ARRAY` = the same `0xd243afa3…ac00`, but no
withdraw-manager slot). ⇒ the fee model of S94/M-339 is **specific to the stETH/weETH build**,
not to IPOR's AM vaults as a class.

**Artefact corrected (self-inflicted, caught in the same tick):** the first run of the probe
printed `getWithdrawFee() = 0` for USDC/USDT/DAI. That is not a measurement — the slot read
`address(0)` and `eth_call` to the zero address returns `0x`, which the helper renders as 0.
The measured statement is *"the manager slot is absent in this build"*, not *"the fee is zero"*.
The genuine-zero control was done on a vault that **does** have a manager (M-344).

## M-343 (OBSERVED) — the real instant limit is the fuse liquidity, and it differs per asset

One pin `block=26733767`, `from = treasury` (the share owner), `withdraw(assets, treasury, treasury)`:

```
USDC vault=0x43Ee0243…7cA2   idle 11,267,220,682 (11,267.220682)  totalAssets 167,524,213,318  fuses 6
  shares(treasury) 8,038,834,755,073   maxWithdraw(treasury) 90,576,711,768 (90,576.711768)
  withdraw(1)                -> OK                                  (lo control, rule 41)
  withdraw(maxWithdraw)      -> REVERT execution reverted: ERC20: transfer amount exceeds balance
  bisection (steps=36, width 1):
  bound = 11,267,228,930   first reverting = 11,267,228,931
  bound/idle = 1.000001x   bound/maxWithdraw = 0.124394

USDT vault=0xAbAb980f…8E3e   idle 11,111,648,450 (11,111.648450)  totalAssets 73,510,852,989  fuses 7
  shares(treasury) 1,547,652,293,674  maxWithdraw(treasury) 17,202,652,195 (17,202.652195)
  withdraw(1)                -> OK
  withdraw(maxWithdraw)      -> OK  (FULL NAV instantly payable)
  bound = maxWithdraw = 17,202,652,195   bound/idle = 1.548164x

DAI vault=0x20e934c7…9ac44   idle 1,075,031,521,067,770,857,853 (1,075.031521)  totalAssets 6,434,590,191,916,953,185,141  fuses 4
  bound not bound: no share holder known for this vault at this tick (UNMEASURED, not "zero")

weETH vault=0x087b4042…a860  idle 0  totalAssets 0  totalSupply 0  fuses 0
```

INFERRED: on the USDC vault the fuses contribute **8,238 wei** (0.008 USDC) of instant liquidity —
i.e. effectively none — so `withdraw()` is capped at the vault's own idle; the string
`ERC20: transfer amount exceeds balance` is consistent with the fuse delegatecall or the final
transfer failing (not disambiguated this tick; *which* contract emits it is UNKNOWN here — the
stETH control of S94/M-339b does not transfer, because this is a different token and path).
On the USDT vault the 7 fuses supply ~6,091 USDT and the **whole** treasury NAV is instantly
payable. Same code family, same 47 sources, different outcome ⇒ the limit is a property of each
vault's market positions, not of IPOR's pool code.

For the in-scope side this re-states S24/M-075 with numbers: the USDC pool's AM leg is carried at
`maxWithdraw = 90,576.711768 USDC` while only `11,267.228930 USDC` can be paid instantly
(**12.44 %**); the USDT AM leg is 100 % instantly payable. No new payability: the unrealised part
is a market position, not bad debt, and an AM-withdraw revert hits LP-exit liveness only.

## M-344 (OBSERVED, control) — the weETH manager's zero fee is a real zero, and it is a *different* manager

```
code size of 0x8e0918e2d9fce99fa35c59763012f6b26e01cdf9 = 8872 bytes
getWithdrawFee()     -> 32-byte return 0x00…00        (genuine zero)
getSharesToRelease() -> 32-byte return 0x00…00
getPerformanceFee()  -> REVERT (selector absent)      (control: the contract is answering per-selector)
```

stETH's manager `0xad88f84c152f9a65f71472235f9e8f3f63abee79` returns `10,922,260,129,361,450`.
So the withdraw fee is **per-manager configuration**: same protocol, three configurations
(1.0922 % on stETH, 0 on weETH, absent in the older stable build).

## M-345 (method) — rule 46

**A zero read from a storage slot your layout says should hold an address is an *absence of the
slot*, not a zero value.** A helper that renders `eth_call` `0x` as `0` turns a missing pointer
into a plausible measurement; the fix is to print the pointer next to the value and to control the
value on an address that is known to implement the selector (M-342 vs M-344).

**Rule 47 (extends 44).** A fee/haircut identity found on one instance must be re-derived per
instance before it is used as a model: the vault class here split into three builds with three
different fee regimes, and the model that was exact on stETH is *inapplicable* (not merely
imprecise) on USDC/USDT (M-342, M-343).

## Payability

Unchanged: **no finding, not payable.** Everything measured here is behaviour of the AM vaults
(`0xb8a45110…`, `0x43Ee0243…`, `0xAbAb980f…`, `0x20e934c7…`, `0x087b4042…`) — none of the 11/12
in-scope IPOR addresses. The impact shape remains LP-exit liveness on the stETH/weETH/USDC legs,
excluded by the program's third-party-root-cause and DoS exclusions (S28 §4).

## Reproduce from clean state

```bash
python3 -m pip install --quiet pycryptodome
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s68                     # M-341
env -u RPC -u NYX_RPC RPC=https://eth.drpc.org \
    python3 findings/harness/am-vault-fee-family.py                                 # M-342/M-343/M-344
curl -s "https://sourcify.dev/server/v2/contract/1/0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2?fields=all"
```

Raw: `findings/snapshots/s95-20261229T0504Z/fee-family.raw`,
`findings/snapshots/s95-20261229T0504Z/weeth-manager-control.raw`,
`findings/snapshots/s95-20261229T0504Z/usdc-vault-sourcify.json`.
