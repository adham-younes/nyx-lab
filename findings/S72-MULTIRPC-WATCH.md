# S72 — CROSS-RPC REPRODUCIBILITY + STANDING WATCH (M-235..M-240)

Tick 2026-12-28T02:41Z–02:52Z · stage `post_window_readonly` · **READ-ONLY**
(`eth_call` / `eth_getBlockByNumber` / `eth_getCode` / `eth_getStorageAt` only; no transaction, no fork,
no gate operation) · pin **26,725,910** = `0x197ce16`,
hash `0x63def46af7a39b5068bc3f81cf060ae1725bb1e1aa3139170b4ca02736cb4b9c`,
timestamp `1798425743`.
New harness: `findings/harness/multi-rpc-pin.py` (also patched `upgrade-watch-pin.py` to accept `NYX_RPC`).
Raw: `findings/snapshots/multirpc-pin-20261228T0242Z/` (`multi-rpc-pin-3prov.txt`, `payload.json`,
`upgrade-watch.txt`, `freeze-margin.txt`, `multi-rpc-pin-mevblocker.txt`).

Work item (procedure rank a + watch): the loop item queued by S71 ("standing watch at a fresh pin AND
`four-pool-exit-gap.py` at the same pin") plus one method control that had never been run — the same state
read from three independent providers and byte-compared, so a provider-side artifact cannot silently
become a measurement. One never-before-pinned relationship fell out of it (M-238).

---

## M-235 (OBSERVED) — cross-provider byte-equality at one block: PASS

Commands:

```
python3 findings/harness/multi-rpc-pin.py 26725910
NYX_RPCS="https://ethereum-rpc.publicnode.com,https://eth.drpc.org,https://cloudflare-eth.com" \
  NYX_DUMP=findings/snapshots/multirpc-pin-20261228T0242Z/payload.json \
  python3 findings/harness/multi-rpc-pin.py 26725910
```

| provider | block identity | payload sha256[:16] |
|---|---|---|
| ethereum-rpc.publicnode.com | 26,725,910 / `0x63def46a…cb4b9c` | `3771eb84acb00e48` |
| eth.drpc.org | same number, hash, parentHash, ts | `3771eb84acb00e48` |
| cloudflare-eth.com | same number, hash, parentHash, ts | `3771eb84acb00e48` |

The payload is 4 pools × (totalSupply, LP, lens rate, `getBalance()` words) plus 4 × `getBalancesForOpenSwap()`
plus full block identity — **all words identical across the three providers**. `rpc.mevblocker.io` answered
`eth_blockNumber`/`eth_getBlockByNumber` to `curl` but returned HTTP 504 for the full payload at a 120 s
timeout (`multi-rpc-pin-mevblocker.txt`) ⇒ excluded this tick, not used as evidence.
`1rpc.io/eth` answers `eth_blockNumber` but returns `"This endpoint has been discontinued"` for
`eth_getBlockByNumber` ⇒ unusable.

**INFERRED:** every number below is a property of mainnet state at that block, not of one RPC's cache or
transformation.

## M-236 (OBSERVED) — watch: no upgrade, no ipToken code change, weETH still zero-flow

`python3 findings/harness/upgrade-watch-pin.py 26725910`

- 8/8 EIP-1967 implementation slots **SAME** as the S29/S30 baseline (router `0xcc735caf…61d6`,
  treasEth `0x30ae182c…153c`, treasWeEth `0xb1c0ccb1…f0c0`, treasUsdc `0x866d6c95…eB49`,
  treasUsdt `0xabcb3ad4…a82B`, storUsdc `0x91c35e8e…6AB1`, storUsdt `0x622827f7…3F2E`,
  storWeEth `0x4f4f1613…EF8C`). The out-of-scope stETH storage impl `0x95257efe…a281` is also unchanged
  (9/9 in the freeze probe).
- 4/4 immutable ipToken runtime keccaks **equal to S30/S53/S71**: ipUSDC `0xd0b52fed…5d6cfb` 4,412 B ·
  ipUSDT `0x3d745ef0…beaa3db` 4,412 B · ipweETH `0x4c10088b…7bd9098` 5,577 B · ipstETH `0x882e759c…794b0f9a` 4,027 B.
- `router.paused()` still reverts `IPOR_012` (selector not routed); router reentrancy slot = 1.
- weETH `totalSupply` `438,684,912,160,995,870` and treasury LP `486,320,372,188,819,783` are
  **byte-identical** to M-223/M-228 (pin 26,704,531) ⇒ zero weETH flow over **21,379 blocks**, and 99 blocks
  beyond M-231's pin. weETH is non-rebasing, so this is a true zero-flow statement.
- stETH moved only by rebase/fee: LP 30.354347433243713793, rate 1.163008055013749683, float
  0.025626723819231581, AM `maxWithdraw = convertToAssets` = 31.400490968800396408 (NAV gap 0).

## M-237 (OBSERVED) — no open swap on any of the four pools at the pin

`getBalancesForOpenSwap()` (`0x6c2c986e`) on the four AmmStorages returns
`(collateralPayFixed, notionalPayFixed, collateralReceiveFixed, notionalReceiveFixed) = (0,0,0,0)` for
stETH, weETH, USDC **and** USDT at 26,725,910. **INFERRED:** the treasury LP used in the exit-gap test
carries no live swap liability on any lane, so the full-supply comparison is made on a clean state, not
against a book with an unmatched leg.

## M-238 (OBSERVED, new relationship) — legacy stored LP is frozen; the lens LP is stored LP + AM accrued yield

`storage.getBalance()` words at 26,725,910 (legacy Storages are 4-word `[collatPF, collatRF, liquidityPool, vault]`):

| pool | storage liquidityPool | storage vault | lens `getAmmBalance` word[2] | AM `maxWithdraw` | lens−stored = AM−vault |
|---|---|---|---|---|---|
| USDC | 91,357.971575726717683080 | 89,316.402963000000000000 | 92,612.544121726717683080 | 90,570.975509 | **1,254.572546** = **1,254.572546** |
| USDT | 16,872.119761555879086551 | 17,019.482702000000000000 | 17,054.682587555879086551 | 17,202.045528 | **182.562826** = **182.562826** |

- **OBSERVED:** both stored LP buckets are **byte-identical to S6/M-010 at block 26,703,288** ⇒ zero legacy
  bucket writes over **22,622 blocks** (no mainnet provide/redeem/swap on the legacy lanes; S17's drain was a
  fork and never touched mainnet).
- **OBSERVED:** the lens `getAmmBalance(asset)` word[2] is *not* a raw bucket; it equals
  `storage.liquidityPool + (AM.maxWithdraw(treasury) − storage.vault)` **to the wei** on both lanes (the exact
  integers were subtracted, see raw). **INFERRED:** the legacy exit-gap input used by M-234 is the accrued
  claim — the same quantity the redeemer is paid on (S17/M-036) — so trigger 3 on the legacy lanes is measured
  against the correct, interest-booked LP.

## M-239 (OBSERVED) — BaseV1 identity at the pin: `getLiquidityPoolBalance` == recomputation, delta 0

`RPC=… python3 findings/harness/freeze-margin-mechanism-probe.py 26725910`

- stETH: float 0.025626723819231582 + AM 31.400490968800396408 − buckets (collatPF 0, collatRF 0,
  iporPublicationFee 0.36, treasuryBucket 0.711770259375914196, liqDeposits 0) = 30.354347433243713793
  = getter, **delta 0**; freeze margin 96.5896 % of (float+AM).
- weETH: float 0.486320372188819783 + 0 − 0 = getter, **delta 0**; margin 100 %; AM vault still empty.
- Freeze mechanism **reproduced at head**: a call-scoped `stateDiff` override of the stETH collat word
  (`lhs+1`) makes `getLiquidityPoolBalance()`, the in-scope router `getIpTokenExchangeRate(stETH)` and
  `getAmmPoolsLensConfiguration(stETH)` revert `SafeCast: value must be positive`; the un-overridden control
  returns 1163008055013749683; the exact-bound override (`lhs−rhs`) returns 0. Storage-mapping confirmation
  via sentinel override still passes. **OBSERVED:** mechanism real; **INFERRED:** reachability unchanged
  (needs a signer/owner write to a collateral bucket — S11/S12/S32), so this is not an attacker path.

## M-240 (OBSERVED) — trigger 3 not violated on any lane; stETH exit-wall shape unchanged

Same-pin `four-pool-exit-gap` fields (`gross = half_up(supply·rate/1e18)`, `bound = supply/2e18+1`):

| pool | supply | lp | rate | gap = lp−gross | bound | trigger 3 |
|---|---|---|---|---|---|---|
| stETH | 26,099,860,015,917,816,652 | 30,354,347,433,243,713,793 | 1.163008055013749683 | **+7** | 14 | ok |
| weETH | 438,684,912,160,995,870 | 486,320,372,188,819,783 | 1.108586957762390199 | **0** | 1 | ok |
| USDC | 70,196,480,103,912,275,467,038 | 92,612,544,121,726,717,683,080 | 1.319333316292543168 | **−2,702** | 35,099 | ok |
| USDT | 12,839,637,170,776,289,259,984 | 17,054,682,587,555,879,086,551 | 1.328283841725158859 | **−4,162** | 6,420 | ok |

Each shortfall is wad (USDC/USDT) or wei (BaseV1) and 10–11 orders of magnitude below the 0.5 % redeem fee
retained on the same exit (S70/M-230, M-234). stETH exit wall unchanged: vault idle 2.250764415184753447,
`maxWithdraw` 31.400490968800396408 over-reports idle 13.95×, withdraw() max 2.272047673458996541,
end-to-end `redeemFromAmmPoolStEth` max 1.960361599922180175 ipstETH = 2.279916 stETH = **7.511 % of LP**
(third-party Fusion vault, out of scope → not payable; S26/S28).

---

## Verdict

**OBSERVED:** no payable candidate at pin 26,725,910. Every number this tick is triple-sourced (M-235);
no upgrade, no ipToken code change, no weETH flow, no open swap; BaseV1 identity delta 0; legacy LP input
confirmed to be the accrued claim; trigger 3 holds on all four lanes. **S28 verdict unchanged.**
Execution stays paused (post-window); renewal operator-held (`findings/RENEWAL-REQUEST.md`); the agent never
issues/edits/extends a grant.

## Next (s46)

1. Standing watch at a fresh pin + `multi-rpc-pin.py` (3 providers) + `four-pool-exit-gap` at that pin.
2. If any weETH lp/supply delta appears, re-run the M-228 boundary test at the new remainder.
3. Re-open static review **only** if an impl slot or an ipToken keccak changes.
4. Do not re-open: approval class (M-205/206/210..213/232), transfer/ledger census (M-214..217/M-233),
   rebase-vs-flow (M-207), rounding/lens formula (M-227..230/M-234), legacy bucket-vs-lens relation (M-238),
   identities, or the freeze class.
