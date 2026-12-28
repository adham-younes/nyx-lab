# S73 — MULTI-PIN EXIT-GAP SWEEP + STANDING WATCH (M-241..M-245)

Tick 2026-12-28T03:04Z–03:20Z · stage `post_window_readonly` · **READ-ONLY**
(`eth_call` / `eth_getStorageAt` / `eth_getCode` / `eth_getBlockByNumber` only; no transaction, no fork,
no gate operation, no grant action) · pin **26,725,904** = `0x197ce10`,
hash `0xc2ced89db4311d86a02762de2b138c6fb4e7c6b6ea6b71f4d46b59d4f2baa71a`, ts `1798425671`.

New harness: `findings/harness/exit-gap-sweep.py` (multi-pin; archive endpoint required).
Patched: `findings/harness/upgrade-watch-pin.py` (adds `user-agent: nyx-readonly/1.0`; without it drpc and
cloudflare answer **403** on `eth_getStorageAt`).
Raw: `findings/snapshots/watch-20261228T0306Z/` (`multi-rpc-3prov.txt`, `payload.json`,
`upgrade-watch.txt`, `exit-gap-sweep.txt`, `exit-gap-sweep-20x7200.json`).

Work item (procedure rank a + the S72 loop item): the standing watch at a fresh pin, plus the one exit-gap
test that had never been run — **many pins instead of one**. Every prior trigger-3 check (M-234, M-240) was a
single block, which cannot distinguish "the pool is solvent" from "the pool happened to be solvent at that
block". The sweep samples 20 blocks one Lido rebase apart and reports the worst gap per lane.

---

## M-241 (OBSERVED) — cross-provider byte-equality at 26,725,904: PASS (2/3)

```
NYX_RPCS="https://ethereum-rpc.publicnode.com,https://eth.drpc.org,https://cloudflare-eth.com" \
  NYX_DUMP=findings/snapshots/watch-20261228T0306Z/payload.json \
  python3 findings/harness/multi-rpc-pin.py 26725904
```

| provider | result | payload sha256[:16] |
|---|---|---|
| eth.drpc.org | ok | `287a51eb1cfe33f7` |
| cloudflare-eth.com | ok | `287a51eb1cfe33f7` |
| ethereum-rpc.publicnode.com | **HTTP 403** (`eth_call`) | — (transport fact, excluded, not a value) |

**INFERRED:** the pin below is a property of mainnet state, not of one provider's cache. The publicnode 403 is
a transport fact and is **not** logged as a pool value (S72 method rule).

## M-242 (OBSERVED) — head/regression anomaly: the S72 pin is 6 blocks ABOVE the current head

- `eth_blockNumber` at 03:06Z: publicnode `0x197ce90` and drpc `0x197ce90` = **26,725,904**;
  cloudflare `0x197ce8f` = 26,725,903 (one block lag).
- S72 pinned **26,725,910** with ts `1798425743`; this tick's head block 26,725,904 has ts `1798425671`
  (72 s *earlier*, consistent with block order).
- ⇒ the block S72 measured is **not on the chain both providers currently serve as head**.
- **UNKNOWN** cause: a ≥6-block reorg, or a lagging/simulated upstream. No claim is made about which.
- **Consequence handled:** every S72 number that matters was re-measured at 26,725,904 in this tick
  (M-243..M-245) and all S72 conclusions hold, so the verdict does not depend on the orphaned pin.

## M-243 (OBSERVED) — watch at 26,725,904: no upgrade, no code change, wall unchanged

`NYX_RPC=https://eth.drpc.org python3 findings/harness/upgrade-watch-pin.py 26725904`

- 8/8 EIP-1967 impl slots **SAME** (router `0xcc735caf…61d6`, treasEth `0x30ae182c…153c`,
  treasWeEth `0xb1c0ccb1…f0c0`, treasUsdc `0x866d6c95…eB49`, treasUsdt `0xabcb3ad4…a82B`,
  storUsdc `0x91c35e8e…6AB1`, storUsdt `0x622827f7…3F2E`, storWeEth `0x4f4f1613…EF8C`).
- 4/4 ipToken runtime keccaks == S30/S53/S71 baseline: ipUSDC `0xd0b52fed…5d6cfb` 4,412 B ·
  ipUSDT `0x3d745ef0…beaa3db` 4,412 B · ipweETH `0x4c10088b…7bd9098` 5,577 B · ipstETH `0x882e759c…794b0f9a` 4,027 B.
- `router.paused()` still reverts `IPOR_012` (selector not routed); router reentrancy slot = 1.
- stETH: AM `maxWithdraw == convertToAssets` = 31.400491183873538133 (NAV gap 0), vault idle
  2.250764415184753447, `withdraw()` max 2.272047673456633642, end-to-end `redeemFromAmmPoolStEth` max
  **1.960361599922180175 ipstETH = 7.511 % of LP** — identical shape to M-231/M-240 (third-party vault, out of scope).

## M-244 (OBSERVED, NEW) — 20-pin exit-gap sweep: **0 violations in 60 lane-trials**; the bound is TIGHT

```
NYX_RPC=https://eth.drpc.org NYX_DUMP=findings/snapshots/watch-20261228T0306Z/exit-gap-sweep-20x7200.json \
  python3 findings/harness/exit-gap-sweep.py 26725904 7200 20
```

20 pins, step 7,200 blocks (= one Lido oracle rebase), blocks **26,725,904 → 26,589,104** (136,800 blocks,
≈ 20 days). Per pin: `supply`, `lp`, lens `rate` for all four lanes; `gross = (supply·rate + 5e17)//1e18`
(half-up), `gap = lp − gross`, `bound = supply//2e18 + 1`; violation iff `gap < −bound`.

| pool | worst gap | at block | bound | % of bound used | trigger 3 |
|---|---|---|---|---|---|
| stETH | −11 | 26,704,304 | 14 | 78.6 % | ok |
| weETH | 0 | any | 1 | 0 % | ok |
| USDC | **−33,763** | 26,646,704 | 35,099 | **96.2 %** | ok |
| USDT | −5,953 | 26,589,104 | 6,420 | 92.7 % | ok |

- **OBSERVED:** 0 violations / 60 lane-trials. `rate == half_up(lp·1e18/supply)` on **80/80** (pool,pin) pairs
  ⇒ M-229/M-234's lens formula now holds at 20 distinct blocks, not one.
- **INFERRED:** the `supply/2e18+1` bound is not merely conservative — the legacy lanes routinely consume
  92–96 % of it. So the guarantee that a full-supply exit is payable rests on the *arithmetic* of the two
  composed half-up divisions (S70/M-230), not on slack in the state. If that arithmetic were ever wrong,
  a 1-block over-payout would be visible as `gap < −bound`; none appears in 20 samples.
- **Flow detector (positive control):** stETH, USDC and USDT each show **20 distinct (supply, lp) pairs** over
  the sweep (rebase/fee/flow present), weETH shows **1** ⇒ the detector distinguishes moving lanes from the
  static one, so the weETH zero-flow statement below is a measurement, not a broken probe.

## M-245 (OBSERVED) — weETH zero-flow extended to ≥136,800 blocks

weETH `totalSupply` `438,684,912,160,995,870` and treasury LP `486,320,372,188,819,783` are **byte-identical
at all 20 pins** spanning 26,589,104..26,725,904 ⇒ no weETH provide/redeem/rebalance for **≥136,800 blocks**
(extends M-223/M-228/M-236: 21,086 → 50,511 → 136,800). weETH is non-rebasing, so identical float is a true
zero-flow statement. The M-228 boundary test is therefore **not** re-run this tick (its trigger condition —
a weETH lp/supply delta — did not occur), per the S72 queue rule.

---

## Verdict

**OBSERVED:** no payable candidate at pin 26,725,904 or at any of the 19 prior pins sampled. No upgrade, no
ipToken code change, no weETH flow, no trigger-3 violation anywhere in a 20-day sweep; the stETH exit wall is
unchanged and remains rooted in an out-of-scope third-party vault. **S28 verdict unchanged.**

Execution stays paused (post-window); renewal is operator-held (`findings/RENEWAL-REQUEST.md`); the agent never
issues, edits or extends a grant.

## Next (s47)

1. Keep the sweep as the per-tick watch (it subsumes the single-pin drift check at the same cost) and extend
   the window backwards until the archive endpoint refuses; record where it refuses.
2. Re-run the M-228 weETH boundary test **only** if the flow detector reports >1 distinct (supply, lp) pair.
3. Re-open static review **only** if an impl slot or an ipToken keccak changes.
4. Do not re-open: approval class (M-205/206/210..213/232), transfer/ledger census (M-214..217/M-233),
   rebase-vs-flow (M-207), rounding/lens formula (M-227..230/M-234/M-244), legacy bucket-vs-lens relation
   (M-238), identities, or the freeze class.
