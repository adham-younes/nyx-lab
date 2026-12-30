# S109 — tick s82: green watch, plateau fee, and a NEW watch over the numbers that decide value

Read-only tick. No transaction, no fork, no gate op. Stage `post_window_readonly`
(grant G-5c3e21e6a836 expired 2026-12-25T04:45Z; renewal is operator-held — see
`findings/RENEWAL-REQUEST.md` / `docs/RENEWAL.md`).

RPC `https://eth.drpc.org`. `python3 -m pip install pycryptodome` first (nineteenth tick;
the harness itself is pure-python keccak). Watch head `0x1980718` = block **26,740,504**,
parameter pin **26,740,513** (`0x1980721`).

---

## 1. Standing watch — OBSERVED

```
WATCH 0x1980718 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 float=0.025630026264454309 AM=31.413668936738910456 LP=30.367528703627450568 coverage=1.035293x rate=1.163513087239045059
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90582.226766 LP=92623.795379 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17203.336955 LP=17055.974015 surplus=898.585890 coverage=1.052685x
```

All six alarm terms zero; coverage byte-identical to s65–s81 (USDC surplus 708.639481 /
USDT 898.585890 to the wei; stETH 1.035293x; weETH 1.000000x). Command:
`bash findings/harness/standing-watch.sh s82`. Raw `findings/snapshots/watch-s82-20261230T0341Z/`.

## 2. Per-tick fee read — OBSERVED

```
   pin                fee         fee%                     idle              maxWithdraw                    bound
26739817  10410065415962150     1.041007      2251443348425784830     31413693716380136372      2275127575314467793
26739885  10831954427582520     1.083195      2251443348425784830     31413691242002068951      2276097937558129049
26739935  10831954427582520     1.083195      2251443348425784830     31413689448974483863      2276097937558129049
26740504  10831954427582520     1.083195      2251443348425784830     31413668900878358755      2276097937558129049
```

Fee plateau (10,831,954,427,582,520 = 1.083195 %) since 26,739,885; idle bit-identical;
bound unchanged ⇒ **no re-bisect** (re-bisect only on a fee move).

## 3. M-393 (OBSERVED) — S107/M-389 reproduces a THIRD time, at pin 26,740,504

`RPC=https://eth.drpc.org python3 findings/harness/fee-bucket-claim.py 26740504` returned the
same four legacy claim bounds to the wei as s80 (26,740,336) and s81 (26,740,408):
USDC `toTreasury` 323,624,163,499,999,999,999 / `toCharlie` 380,000,000,499,999,999,999;
USDT `toTreasury` 435,560,885,499,999,999,999 / `toCharlie` 460,000,000,499,999,999,999;
each +1 wad → IPOR_326 / IPOR_322; stETH cash-bound at 25,630,026,264,454,310 (+2 →
BALANCE_EXCEEDED, Lido share floor); weETH five buckets 0 → IPOR_006 / IPOR_326 / IPOR_322;
EOA control → IPOR_404 / IPOR_406. 168 blocks, three independent pins.

## 4. M-394 (OBSERVED, NEW) — the BaseV1 liquidity cap is SATURATED at the uint32 maximum

`router.getAmmPoolsParams(asset)` at 26,740,513:

| asset | maxLiquidityPoolBalance (wad) | autoRebalanceThreshold | AM/Treasury ratio (1e4) |
|---|---|---|---|
| USDC | 500,000,000,000,000,000,000,000,000 | 50 | 500 |
| USDT | 500,000,000,000,000,000,000,000,000 | 50 | 500 |
| DAI  | 500,000,000,000,000,000,000,000,000 | 50 | 500 |
| stETH | **4,294,967,295,000,000,000,000,000,000** | 1 | 10 |
| weETH | **4,294,967,295,000,000,000,000,000,000** | 0 | 0 |

4,294,967,295 = 2**32 − 1 exactly, and the storage packs this parameter as a `uint32`
(`AmmPoolsParamsValue & 0xFFFFFFFF`, S22/M-063 decode). So the BaseV1 (stETH/weETH) cap is
**saturated, not set**: the pool cannot be capped above 4.295e9 tokens by construction, which
is 8.59x the legacy 500M. INFERRED: the `IPOR_304` cap check is inert on stETH/weETH at any
realistic supply (the S89–S104 "exit ceiling is liquidity, not cap" readings are consistent
with this), and a *cap* change on the legacy pools is the only economically meaningful one.

Other parameters, OBSERVED, first snapshot at this pin: `redeemFeeRate` = 5,000,000,000,000,000
(0.5 %) on **all five** pools; legacy `redeemLpMaxCollateralRatio` = 1e18 (100 %);
`autoRebalanceThresholdMultiplier` = 1000 on the legacy build (constant), 1 on stETH and weETH.

## 5. M-395 (OBSERVED) — governance role set dated; WithdrawManager has no readable admin

`router.getAmmGovernancePoolConfiguration(asset)` (9 words) at 26,740,513:

| asset | ammStorage | ammTreasury | assetManagement | poolsTreasury | poolsTreasuryManager | charlieTreasury | charlieTreasuryManager |
|---|---|---|---|---|---|---|---|
| USDC | 0xB3d1…4ba5 | 0x1370…7Dc9 | 0x43ee…7ca2 | 0x558c…b7e0 | 0xb7be…3459 | 0x75dc…299f | 0xb7be…3459 |
| USDT | 0x364f…B1CE | 0x28BC…b687 | 0xabab…8e3e | 0x558c…b7e0 | 0xb7be…3459 | 0x75dc…299f | 0xb7be…3459 |
| DAI  | 0xB99f…6e61 | 0xed7d…7523 | 0x20e9…ac44 | 0x558c…b7e0 | 0xb7be…3459 | 0x75dc…299f | 0xb7be…3459 |
| stETH | 0x08a8…97c6 | 0x6339…eE4E | 0xB8a4…715E | 0x558c…b7e0 | 0xb7be…3459 | 0x75dc…299f | 0xb7be…3459 |
| weETH | 0x77Fe…e3b5 | 0xcC2f…4196 | 0x087b…a860 | 0x558c…b7e0 | 0xb7be…3459 | 0x75dc…299f | 0xb7be…3459 |

One EOA `0xb7be…3459` still holds both manager roles on all five pools (S107 confirms it is
the only address that gets past IPOR_404/IPOR_406). `WithdrawManager 0xad88f84c` answers
`getWithdrawFee()` but **reverts on `owner()`, `getOwner()`, `admin()`, `getAdmin()` and
`governance()`** ⇒ the authority that can set the withdraw fee is UNKNOWN from state
(static S98/M-356 evidence: the setter txs came from EOA `0x6d3be3f8…e6e6`).

### Field-layout correction (this tick, rule 54 third instance)
The governance struct's word order is `(asset, decimals, ammStorage, ammTreasury,
assetManagement, poolsTreasury, poolsTreasuryManager, charlieTreasury, charlieTreasuryManager)`
— it carries **no ipToken**. The pools-service struct `getAmmPoolServiceConfiguration(asset)`
has a different order `(asset, decimals, ipToken, ammStorage, ammTreasury, assetManagement,
redeemFeeRate, redeemLpMaxCollateralRatio)`. A first pass of the new probe assumed ipToken at
governance index 2 and silently recorded 0xB3d1… (the USDC **storage**) as the ipToken.
Corrected by behaviour, not by position: `getConfiguration()` answers only on 0x1370… (treasury),
`asset()`/`totalAssets()` only on 0x43ee… (AM vault), and 0x7c0e… (ipUSDC) appears only in the
service struct. The identity values themselves were unaffected (the diff is labels).

## 6. New harness: `findings/harness/param-watch.py` (one command)

`RPC=https://eth.drpc.org python3 findings/harness/param-watch.py [block] [--update]`

Reads 75 keys at one pin — 5 pools x {cap, rebalance threshold, AM/treasury ratio, redeem fee,
collateral ratio, threshold multiplier} + 5 pools x 9 governance fields + the withdraw fee and
its (absent) admin — diffs against the committed baseline `findings/harness/param-baseline.json`,
and prints `PARAM <block> | keys=75 drift=<k> new=<m>` plus one `PARAMDRIFT key: old -> new` line
per change. Why it matters: the standing watch compares *pointers, code, pause flags, SOAP*, i.e.
structure; S106 proved structure complete and S108 proved the economics, so the remaining risk
is a **change in a number or a role** — a raised cap, a cut redeem fee, a 100 %-collateral flip,
or a new fee manager — none of which any existing per-tick probe reads. Report only, exit 0.

First runs: baseline written at 26,740,513, immediately re-read at the same pin →
`PARAM 0x1980721 | keys=75 drift=0 new=0`. Raw in the snapshot directory
(`param-watch-first.raw`, `param-watch-baseline.raw`, `param-watch-drift-run.raw`).

## 7. Method rules (binding, extends the set)

- **(75) A per-tick watch that compares structure does not cover parameters or role holders.**
  Pointers, bytecode and pause bits can all be unchanged while a cap is raised, a redeem fee is
  cut, or the fee manager is swapped; those are the only levers that can turn a non-payable
  state payable, so they need their own baseline and their own diff (M-394, M-395).
- **(76) Read a struct's fields from behaviour, never from its order or its name** — the same
  governance struct carries no ipToken while the service struct does, and a positional guess
  records a storage address as a token (rule 54, third instance). One `getConfiguration()` /
  `asset()` call on each candidate settles the layout.

## 8. Verdict

Still **NOT PAYABLE**. Everything measured is wei-exact against the deployed code, the books are
covered, and the only new facts are a saturated uint32 cap on the BaseV1 pools, a dated role set,
and an unreadable withdraw-fee authority — none of which is a value discrepancy. S28 stands.

Queued next (s83): (a) `param-watch.py` + `standing-watch.sh` + fee read every tick; (b) the
stETH fee-cut edge only if a future `updateWithdrawFee` pushes fee > ~92.8 %; (c) any new class
must be NAMED before work starts. Do NOT re-open: S109/M-393..M-395, S108/M-391..M-392,
S107/M-387..M-390, S106/M-383..M-386, S105/M-379..M-381, S104/M-377..M-378, S103, S102, S101,
S100, S99, S98, S97, S96, S95, S94, S87, S85, S83, S82, M-303, S28.
