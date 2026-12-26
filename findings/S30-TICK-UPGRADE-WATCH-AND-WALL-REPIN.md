# S30 — upgrade watch, four-pool drift pin, and the stETH exit wall re-measured

Stage: `post_window_readonly` (grant G-5c3e21e6a836 expired 2026-12-25T04:45Z).
Chain access: `eth_call` / `eth_getStorageAt` / `eth_getCode` only. **Read-only** — no fork, no
transaction, no gate operation, no wrapper. RPC `https://ethereum-rpc.publicnode.com`, block
**26,710,861**.

Harness: `findings/harness/upgrade-watch-pin.py` (self-contained: keccak selectors, EIP-1967 read,
four-pool pin, vault bisect, `eth_call` state-override redeem bisect).
Raw: `findings/snapshots/20261226T0008Z/raw.txt`.

> **VERDICT — OBSERVED:** 8/8 proxy implementation slots are unchanged since S29; the four pools are
> solvent with the same surpluses to the wei; the stETH exit wall reproduces at the same shape
> (max redeem 1.9596 ipstETH = 7.51 % of LP). **No new surface, no payable candidate.**

---

## 1. M-093 — implementation-slot watch (the one condition S28/S29 set for re-opening static review)

Slot `0x360894a1…2bbc`, S29 pin 26,708,272 vs this pin 26,710,861 (2,589 blocks ≈ 8.6 h):

| proxy | implementation | vs S29 |
|---|---|---|
| IporProtocolRouter `0x16d10400…26fd` | `0xcc735caf…61d6` | SAME |
| AmmTreasuryEth `0x63395eda…eE4E` | `0x30ae182c…153c` | SAME |
| AmmTreasuryWeEth `0xcC2fF2D3…4196` | `0xb1c0ccb1…f0c0` | SAME |
| AmmTreasuryUsdc `0x13700035…7Dc9` | `0x866d6c95…eB49` | SAME |
| AmmTreasuryUsdt `0x28BC58e6…b687` | `0xabcb3ad4…a82B` | SAME |
| AmmStorageUsdc `0xB3d1c1aB…4ba5` | `0x91c35e8e…6AB1` | SAME |
| AmmStorageUsdt `0x364f1163…B1CE` | `0x622827f7…3F2E` | SAME |
| AmmStorageWeEth `0x77Fe3a8E…e3b5` | `0x4f4f1613…EF8C` | SAME |

**OBSERVED:** 8/8 unchanged ⇒ the code S3–S27 audited is still the code running. The re-open condition
is **not** met.

New baseline for the four immutable ipTokens (keccak256 of `eth_getCode`; these cannot be upgraded, so
a change here would mean a migration, not a fix):

| token | runtime bytes | keccak256(runtime) |
|---|---|---|
| ipUSDC `0x7c0e72f4…1a88` | 4412 | `0xd0b52fed1a3487993a298e256ef21a3823c53a7fb93b88861bc2c506795d6cfb` |
| ipUSDT `0x9Bd21770…edC6` | 4412 | `0x3d745ef0bc5d2fd27c12f2249984eaf9f927c301a553be2b90ed9d188beaa3db` |
| ipweETH `0xaC5B0498…6125` | 5577 | `0x4c10088bad3db1c1b18fe1e6b84c8af6fa9ef802d4977f10a8fdfb4767bd9098` |
| ipstETH `0xc40431b6…1F0c` | 4027 | `0x882e759cdbf454be6b4873e5473b663204d9c1a7b29e5400c9dc9eff794b0f9a` |

Router shared-lock storage (slot 1,000,004) reads `1` = `_NOT_ENTERED` (S18/M-041 semantics).
`paused()` on the router **reverts `IPOR_012`** — the selector is not routed by the fallback (S13's
"paused()=0 on all key selectors" was read through a routed branch, not `paused()` directly);
recorded so the call is not retried as if it were a liveness check.

## 2. M-094 — four-pool drift pin at block 26,710,861

| pool | ipToken supply (18 dec) | treasury float | AM leg | accrued LP | coverage |
|---|---|---|---|---|---|
| stETH | 26.099860015917816652 | 0.025623599487944907 | 31.392698079995173454 | 30.346551420107204155 | 1.035318× |
| weETH | 0.438684912160995870 | 0.486320372188819783 | 0.000000000000000000 | 0.486320372188819783 | 1.000000× |
| USDC | 70,196.480104 (18 dec) | 2,750.208094 | 90,554.225621 | 92,595.794234 | 1.007653× |
| USDT | 12,839.637171 (18 dec) | 751.222950 | 17,200.810237 | 17,053.447297 | 1.052692× |

**OBSERVED:** USDC surplus **708.639481** and USDT surplus **898.585890** are identical **to the wei**
to M-045 (26,704,531), M-089 (26,705,365), M-090 (26,705,462) and M-092 (26,708,273); the weETH rate
`1.108586957762390199` is identical to all four. The standing surplus invariant has now held unchanged
across ~6,300 blocks / ~21 h and five independent pins. stETH ipToken supply is byte-identical to
S29 (`26.099860015917816652`), i.e. no LP moved in the 2,589 blocks since.

## 3. M-095 — the stETH exit wall re-measured end-to-end (reproduces S26 at a new pin)

Vault `Fusion stETH looping Ethereum` `0xb8a45110…715e` (out of scope, third party):

```
totalAssets = 1973.973661025320153817   totalSupply = 178869.24014541 shares
treasury shares = 2844.61143659          NAV(convertToAssets) = 31.392698079995173454
maxWithdraw(treasury) = 31.392698079995173454      idle (stETH held by vault) = 2.250461765041734101
maxWithdraw / idle = 13.95x
withdraw() max OK = 2270612264769697729 wei (2.270612264769697729 stETH)
withdraw() first revert = 2270612264798249221 wei  Error("BALANCE_EXCEEDED")
bound − idle = 0.020150499727963628 stETH   (instant-fuse payout capacity; S26: 0.019569379632315668)
```

End-to-end through the in-scope router (`redeemFromAmmPoolStEth`, selector `0x0d2ef998`), with an
`eth_call` **state-override** holder (ipstETH `_balances` slot 2):

```
max single redeem = 1.959627270698547363 ipstETH  (= 2.278477 stETH gross = 7.508 % of the 30.3466 stETH LP)
1.96 / 2 / 2.5 / 3 / 10 ipstETH -> revert (vault string, no IPOR error code)
```

**OBSERVED:** identical structure to S26/M-083..085 (S26: 1.959310172142068038 ipstETH, 7.507 % of LP).
The bound moved by +0.00032 ipstETH, in proportion to the idle growth below. The wall is the vault's,
not IPOR's, and the in-scope accounting remains exact (coverage 1.035318×, NAV gap 0).

## 4. M-096 — NEW: the instant-liquidity window is a **fixed fraction**, not a draining or frozen buffer

S26/M-086 recorded "idle byte-identical over 120 blocks … refill is not systematic". This pin refines
that with a 5,595-block separation:

| | S26 @26,705,266 | now @26,710,861 | Δ |
|---|---|---|---|
| vault idle stETH | 2.249785440619148869 | 2.250461765041734101 | **+0.000676324422585232** |
| vault totalAssets | 1973.197885783882913861 | 1973.973661025320153817 | +0.775775241437239956 |
| idle / totalAssets | **0.001140172233524** | **0.001140066764555** | −1.05e-7 (0.009 %) |

**OBSERVED:** the idle buffer grew at 1.209e-7 stETH/block (≈1.007e-8 stETH/s at 12 s blocks) and its
ratio to vault NAV stayed at **0.11400 %** across the whole span.
**INFERRED:** the vault actively maintains an instant-liquidity buffer sized as a fixed fraction of
NAV (≈0.114 %), so the wall is *designed* behaviour that scales with the position, not a transient
drain and not a static window. This also explains S29's −13.96 % ipstETH supply move: repeated
≤1.9596-ipstETH redeems, each consuming the window, with slow proportional refill in between.
**Impact:** unchanged — the exit is bounded but live, nothing is mispriced or lost, so the conclusion
of S26/S28 stands: real, **NOT PAYABLE** (root cause is the out-of-scope Fusion vault; program forbids
third-party testing and DoS).

## 5. M-097 — weETH AM leg is genuinely empty (no wall on weETH)

`0x087b40429637F5366175b1c9379613b01d00a860` is immutable (EIP-1967 slot 0), 22,332 B:
`name = "Fusion weETH looping Ethereum"`, `symbol = "fusnweETH"`, `decimals = 20`,
`asset = 0xCd5fE23C…b7ee` (weETH), **`totalAssets = 0`, `totalSupply = 0`**, `balanceOf(treasury) = 0`,
`maxWithdraw(treasury) = 0`, `weETH.balanceOf(vault) = 0`. The treasury holds the entire pool as float:
`weETH.balanceOf(treasury) = 486320372188819783` = the full 0.486320372188819783 LP.
**OBSERVED:** the weETH pool carries no asset-management exposure at this pin ⇒ no instant-liquidity
wall, confirming S26/M-086. (`convertToAssets(0.4863e18) = 4863203721888197` is the empty vault's
0.01 share price, not a holding.)

## 6. Method notes (new, reusable)

- **`sel()` must strip the cast return-type suffix.** `keccak("totalSupply()(uint256)")[:4]` is a
  non-existent selector and the router answers it with `IPOR_012`; the selector is over
  `totalSupply()`. This cost one wasted run — recorded so the harness is not "fixed" twice.
- **`eth_call` state override is keyed by the contract whose storage is written, not by the holder.**
  `{ipstETH: {stateDiff: {keccak(holder‖2): value}}}` works; `{holder: {…}}` silently does nothing and
  every redeem then reverts `IPOR_403` (insufficient ipToken balance). Overrides *do* land on
  publicnode (proved independently: overriding ipstETH slot 0 changes `owner()`).
- ipstETH balance mapping is **slot 2**, re-verified empirically this tick with a sentinel sweep over
  slots 0–8 (only slot 2 moves `balanceOf`), so M-085's constant is pin-independent.
- `paused()` is not routed by the router fallback (`IPOR_012`); do not treat that revert as a state.

## 7. Status

- No new surface; no payable candidate; the S28 verdict stands unchanged.
- Stage `post_window_readonly`; execution on gate-bound targets is not authorised. Renewal is
  operator-held (`findings/RENEWAL-REQUEST.md`, `docs/RENEWAL.md`) — the agent does not mint codes.
- Next productive tick: same cheap watch (impl slots + ipToken code hashes + four-pool pin). Re-open
  static review only if a slot or an ipToken code hash above changes.

## 8. Exact commands

```bash
# this whole tick (A: upgrade watch, B: four-pool pin, C: stETH vault + redeem bisect)
python3 findings/harness/upgrade-watch-pin.py            # uses block=latest
# pin a specific block
python3 findings/harness/upgrade-watch-pin.py 26710861
```

Requires `pycryptodome` (keccak only); no `cast`/`anvil` needed. `eth_call`-only.
