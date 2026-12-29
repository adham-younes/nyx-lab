# S94 — the stETH exit-wall "gap" IS the vault's withdraw fee (M-336 … M-340)

Tick s67 · 2026-12-29T04:4xZ (sandbox clock) · read-only: `eth_call` / `eth_getStorageAt` /
`eth_blockNumber` only, no transaction, no fork, no gate operation.
Stage: `post_window_readonly` (grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; renewal is
operator-held, see `findings/RENEWAL-REQUEST.md`).

Four published conclusions are corrected here, one of them carried as UNKNOWN for ~40 ticks:

| claim | source | status now |
|---|---|---|
| gap = unrealised management fee | S88/M-313 (label) | already refuted (S90/M-319) — stays refuted |
| gap = a *real liquid stETH source held outside the vault* | S92/M-329b | **REFUTED** (M-338) |
| gap = a *STATIC stock*, "not NAV-derived" | S93/M-333 | **REFUTED** — it is proportional to idle (M-337) |
| gap = instant-fuse payout capacity | S26/M-084 | **REFUTED** — the fuse list is empty (M-338) |
| identity of the gap | M-319 … M-329b (UNKNOWN) | **MEASURED**: the withdraw fee (M-339) |

---

## M-336 (OBSERVED) — standing watch, s67

```
WATCH 0x197ec5a | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 float=0.025628328806696185 AM=31.405537449065696261 LP=30.359395518496478243 coverage=1.035303x rate=1.163201469279178146
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.10858695776239999
USDC  supply=70196.480104 float=2750.208094 AM=90576.750037 LP=92618.318650 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17202.659462 LP=17055.296522 surplus=898.585890 coverage=1.052687x
```

Command: `python3 -m pip install --quiet pycryptodome` then
`env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s67`
(snapshot `findings/snapshots/watch-s67-20261229T0442Z/`). All six drift terms 0; coverage
byte-identical to s65/s66 (USDC surplus 708.639481 / USDT 898.585890 unchanged to the wei since M-045).
Fifth consecutive tick needing pycryptodome on a fresh sandbox.

## M-337 (OBSERVED) — the gap is PROPORTIONAL to idle, not a stock

Two eras, both pinned with the converged bracket (`steps=80`, width 1 wei), all published numbers
re-used unchanged:

| era | idle (stETH in vault) | bound (largest OK withdraw) | gap = bound − idle | gap / idle |
|---|---|---|---|---|
| 26,733,264 / 26,733,366 (pre-redeem) | 2,252,404,742,230,677,845 | 2,277,277,762,337,740,812 | 24,873,020,107,062,967 | 0.01104287326372340801 |
| 26,733,479 / 26,733,565 (post-redeem) | 2,237,120,219,807,836,829 | 2,261,824,454,870,887,824 | 24,704,235,063,050,995 | 0.01104287326372340800 |

The two ratios agree to **17 significant digits**, and the third-party redeem that moved idle
(M-328: −15,284,522,422,841,016 wei) moved the gap by −168,785,044,011,972 wei, i.e.
**Δgap/Δidle = 0.01104287326372341**, the same constant. A gap that is a *fixed wei amount* cannot
survive that; a gap that is a *fixed fraction of idle* survives exactly.

> M-333's "static stock" was a **measurement artefact of the zero-event window it was taken in**:
> when nothing moves, `idle` is frozen and `c·idle` is frozen, so "K did not move" cannot distinguish
> a static stock from a constant multiple of a frozen quantity.

## M-338 (OBSERVED) — the vault has NO instant-withdrawal fuses, so there is no hidden liquidity

Storage slot from the verified `PlasmaVaultStorageLib`
(`CFG_PLASMA_VAULT_INSTANT_WITHDRAWAL_FUSES_ARRAY = 0xd243afa3da07e6bdec20fdd573a17f99411aa8a62ae64ca2c426d3a86ae0ac00`):

```
fuse array length        = 0
withdrawManager          = 0xad88f84c152f9a65f71472235f9e8f3f63abee79     (slot WITHDRAW_MANAGER)
```

Positive control for the slot convention: the *same* slot-derivation read `WITHDRAW_MANAGER` and
returned an address that answers `getWithdrawFee()` — so the reads are landing on this vault's
config struct, not on empty storage. `fuses.length == 0` ⇒ `PlasmaVaultMarketsLib.withdrawFromMarkets`
loops zero times ⇒ **no market/fuse is consulted at all** during `withdraw()`.

This refutes M-329b ("the accepted bound exceeds the vault's own balance, therefore a real liquid
stETH source held outside the vault address") and S26/M-084 ("bound − idle = the instant-fuse payout
capacity"). Nothing is held outside, and no fuse capacity exists.

## M-339 (OBSERVED + INFERRED) — the identity: `bound = ceil(idle · 1e18 / (1e18 − fee))`

OBSERVED, one block pin (26,733,680), one command:

```
idle stETH in vault      = 2237120219807836829
sharesOf(vault)          = 1785109546818807063
getPooledEthByShares(sh) = 2237120219807836829  (MATCH)         <- balanceOf self-consistent
fuse array length        = 0
withdrawManager          = 0xad88f84c152f9a65f71472235f9e8f3f63abee79
getWithdrawFee()         = 10922260129361450                     <- 1.092226012936145 %
getSharesToRelease()     = 0
model bound              = 2261824454870887824
withdraw(model)   -> OK
withdraw(model+1) -> REVERT execution reverted: BALANCE_EXCEEDED
gap = model - idle       = 24704235063050995
gap/idle                 = 0.01104287326372340762
fee/(1e18-fee)           = 0.01104287326372340762   (equal to 20 digits)
```

Same model on the pre-redeem era (idle 2,252,404,742,230,677,845, same fee): model
2,277,277,762,337,740,812 = the published converged bound, again **exact to the wei**, and again
`model + 1` is the first reverting amount.

INFERRED mechanism, from the **verified deployed source** (Sourcify runtime `match`, matchId
`23839746`, `contracts/vaults/PlasmaVault.sol`, solc 0.8.26, 65 sources) — `withdraw()`:

```solidity
_realizeManagementFee();
_withdrawFromMarkets(assets_ + WITHDRAW_FROM_MARKETS_OFFSET, IERC20(asset()).balanceOf(address(this)));
_addPerformanceFee(totalAssetsBefore);
uint256 maxAssets = maxWithdraw(owner_);                 // 31.4 stETH, never the binding term
uint256 shares = convertToShares(assets_);
uint256 feeSharesToBurn = WithdrawManager(withdrawManager).canWithdrawFromUnallocated(shares);
withdrawnShares = shares - feeSharesToBurn;
super._withdraw(_msgSender(), receiver_, owner_,
                assets_ - super.convertToAssets(feeSharesToBurn), withdrawnShares);
```

The amount actually transferred is `assets_ · (1 − fee)`, so the only real constraint is
`assets_ · (1 − fee) ≤ idle`, i.e. `assets_ ≤ idle / (1 − fee)`. That is the whole "exit wall gap",
and it is a **fee**, not liquidity.

The revert string is not the vault's and not a fuse's: a positive control on the token itself —

```
stETH.transfer(1e24) from 0x…deadbeef (empty account) -> execution reverted: BALANCE_EXCEEDED
stETH.transfer(1 wei) from 0x…deadbeef               -> OK
```

— shows `BALANCE_EXCEEDED` is **Lido stETH's own insufficient-balance require**, raised when the
vault tries to `transfer` more stETH than it holds. So the refusing contract is the token, and the
bound is the vault's idle balance, full stop.

## M-340 (INFERRED, method) — what this tick changes in the method set

- **43.** A zero-event window cannot separate a stock from a *scale*: if the quantity a term is
  proportional to is frozen, the term is frozen too, and "it did not move" is not evidence of
  independence (M-337 vs S93/M-333). To separate stock from scale, take two eras whose base
  quantity differs and compare **ratios**, not deltas.
- **44.** When a bisection bound is proportional to a measured balance, look for a *percentage*
  parameter before looking for hidden state: the same number that makes the bound look like
  "outside liquidity" (M-329b) is usually a fee, a haircut or a rounding offset in the payout
  (M-339). Read the payout arithmetic in the verified source, not the wrapper's revert string.
- **45.** A revert *string* names its emitter only after a control on the emitter: `BALANCE_EXCEEDED`
  read as "the vault refuses" for 40 ticks; a one-call control on stETH shows it is the token.

## Payability

Unchanged: **no finding, still not payable.** The bound is the third-party vault's own fee
arithmetic over its own idle balance (`fusnstETH 0xb8a45110…`, not one of the in-scope assets); the
impact is LP-exit liveness and the program excludes third-party root cause and DoS. What changes is
the *model*: IPOR's stETH pool can pay out at most `idle/(1−fee)` instantly, the deployed vault has
**no instant-withdrawal fuse configured at all**, and the "7.45 % of supply" ceiling is exactly
`idle/(1−fee)` divided by the ipstETH rate — a function of a third party's idle balance, not an IPOR
parameter.

## Reproduce from clean state

```bash
python3 -m pip install --quiet pycryptodome
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s67          # M-336
env -u RPC -u NYX_RPC RPC=https://eth.drpc.org \
    python3 findings/harness/fusion-withdraw-mechanism.py                  # M-338 + M-339
env -u RPC -u NYX_RPC RPC=https://eth.drpc.org \
    python3 findings/harness/exit-bound-monotonicity.py                    # monotonicity control
```

Raw: `findings/snapshots/s94-20261229T0455Z/fusion-withdraw-mechanism.raw`,
`findings/snapshots/watch-s67-20261229T0442Z/`.
