# S27 — scope re-audit: the 13th entry is a meta designation; the 12th contract (ipUSDT) was unmeasured and is now measured

Tick: 2026-12-25T05:40Z–05:43Z (post-window, read-only). Stage: `post_window_readonly`.
Work item: `s3e_scope_reaudit` — reconcile the Immunefi asset list (reported as "13") with S1-SCOPE-MAP (11).
Chain access: `eth_call` / `eth_getCode` / `eth_getStorageAt` only. **No transaction, no fork, no gate operation.**
RPC: `ethereum-rpc.publicnode.com` + `eth.drpc.org`. Pins ~26,705,363–365. Raw: `findings/snapshots/20261225T0540Z/raw.txt`.

---

## 1. OBSERVED — the authoritative Immunefi asset list is 13 entries, but one is not a contract

`GET https://immunefi.com/bug-bounty/ipor/scope/` (HTTP 200), embedded program JSON `"assets":[...]`:
13 objects. Enumerated with `description` + `url`:

| # | description | url |
|---|---|---|
| 1 | ipUSDT | etherscan 0x9Bd2…edC6 |
| 2 | AmmStorageUsdcProx | etherscan 0xB3d1…4ba5 |
| 3 | **Primacy of Impact** | **https://immunefi.com** (no address) |
| 4 | Ethereum - AmmTreasuryWeEthProxy | etherscan 0xcC2f…4196 |
| 5 | Ethereum - ipweETH | etherscan 0xaC5B…6125 |
| 6 | IporProtocolRouterProxy | etherscan 0x16d1…26fd |
| 7 | AmmStorageUsdtProx | etherscan 0x364f…B1CE |
| 8 | AmmTreasuryUsdcProxy | etherscan 0x1370…7Dc9 |
| 9 | AmmTreasuryEthProxy | etherscan 0x6339…eE4E |
| 10 | AmmTreasuryUsdtProxy | etherscan 0x28BC…b687 |
| 11 | ipUSDC | etherscan 0x7c0e…1a88 |
| 12 | Ethereum - AmmStorageWeEthProxy | etherscan 0x77Fe…e3b5 |
| 13 | ipstETH | etherscan 0xc404…1F0c |

**OBSERVED:** entry **#3 "Primacy of Impact"** is a program-level designation (its `url` is `https://immunefi.com`,
not an etherscan address) — it is not a separately addressable target. Net **12 contract addresses**.

**OBSERVED:** S1-SCOPE-MAP.md lists **11** addresses. The one present in the program but absent from S1 is
**`ipUSDT` = `0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6`**. S11/M-018 ("3 ipTokens = stock OZ ERC20 … manager =
ROUTER on all three") covered ipUSDC, ipweETH, ipstETH only — **ipUSDT was never one of the three read.** So the
"13 vs 11" gap decomposes exactly into (a) one meta entry and (b) one genuinely unmeasured contract.

## 2. OBSERVED — ipUSDT is the same hardened IpToken class as ipUSDC (no new bug)

Measured at pin 26,705,363/364:

```
0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6
  runtime bytes            = 4412   sha256[:16]=0xee22a7c22e625953     (ipUSDC: 4412 B / 0x068d71f80e9fe408)
  ipUSDT == ipUSDC bytecode  = False                                        (same size, different build/metadata)
  EIP-1967 impl slot        = 0x0…0  ⇒ NOT a proxy (immutable token, like the other three ipTokens)
  name()='IP USDT'  symbol()='ipUSDT'  decimals()=18
  totalSupply()             = 12,839.637171776289259984e18  (== M-045 live ipUSDT supply, to the wei)
  storage slot 0            = owner 0xd92e9f039e4189c342b4067cc61f5d063960d248
  storage slot 4            = 0x2B809C29B81FE3731D0  (= totalSupply)   slot5='IP USDT'  slot6='ipUSDT'
  storage slot 7            = 0x…16d104009964e694761c0bf09d7be49b7e3c26fd  ⇒ manager = ROUTER
```

Selector census (PUSH4 immediates of the runtime bytecode):

```
ipUSDT = 30 selectors ; ipUSDC = 30 selectors ; only-in-ipUSDT = ∅ ; only-in-ipUSDC = ∅
permit(0xd505accf) present? ipUSDT=no  ipUSDC=no      (no EIP-2612, no EIP-1271 hooks — same as S11)
```

Direct guarded calls from an EOA (read-only `eth_call`, not a transaction):

```
mint(0x…dead, 0)  -> REVERT "IPOR_327"
burn(0x…dead, 0)  -> REVERT "IPOR_327"
transfer(0x…dead, 1) from 0-balance EOA -> REVERT "ERC20: transfer amount exceeds balance"  (stock OZ)
```

**OBSERVED:** ipUSDT reverts direct `mint`/`burn` with **`IPOR_327`**, exactly as ipUSDC does in S11/M-018
(`CALLER_NOT_JOSEPH`). No unguarded mint/burn, no permit, no hooks, standard OZ transfer semantics.
**INFERRED:** ipUSDT is byte-for-byte a *different build* of the *same* IpToken template already cleared in
S11 — it adds no surface and no bug. Class CLOSED, informational.

## 3. OBSERVED — ipUSDT is the LIVE ipToken bound to the USDT pool (not a dead/duplicate)

`router.getAmmPoolsLensConfiguration(USDT)` at the pin returns the tuple whose `ipToken` field is
`0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6` (USDC's is `0x7c0e…1a88`, as expected). So the 12th in-scope
contract is the operational USDT-pool ipToken — the token the whole S17 full-drain test (M-038) already exercised.
The re-audit therefore changes the *bookkeeping* (S1 completeness), not the *attack surface*.

## 4. OBSERVED — fresh four-pool drift pin (block 26,705,365), consistent with M-045

| pool | supply | LP | float/treasury | AM.maxWithdraw | surplus (float+AM−LP) | coverage | rate |
|---|---|---|---|---|---|---|---|
| USDC  | 70,196.480103912275467038 | 92,585,372,155.726717651203562640* | 2,750.208094 | 90,543.803543 | **708.639481** | 1.007654× | 1.318946078473906803 |
| USDT  | 12,839.637171776289259984 | 17,052,708,874.555879091730379250* | 751.222950 | 17,200.071815 | **898.585890** | 1.052695× | 1.328130121415640123 |
| stETH | 26.099860015917816652 | 30.334751424848062202 | 0.025622013893001175 | 31.380899670330975220 | — | 1.035331× | 1.162257246067506280 |
| weETH | 0.438684912160995870 | 0.486320372188819783 | 0.486320372188819783 | 0 | — | **1.000000×** | 1.108586957762390199 |

\*legacy LP shown as `rate·supply/1e12` (asset units). Identities: `LP = rate·supply/1e18` per lane.

Consistency vs the previous pin (M-045, block 26,704,531):
- **USDC surplus 708.639481 == 708.639481** and **USDT surplus 898.585890 == 898.585890** — unchanged to the wei.
- **weETH rate 1.108586957762390199 == M-045 exactly**, coverage exactly 1.000000× (assets == LP).
- **stETH AM** moved `31,380,906,691,671,505,371 → 31,380,899,670,330,975,220` = −7,021,340,530,151 wei over
  195 blocks = **3.601e10 wei/block ≈ 3.00e9 wei/s**, matching M-034's measured vault fee **−2.985e9 wei/s**
  within ~0.5 %. i.e. the stETH AM decline is the (out-of-scope) Fusion vault's continuous fee, not a leak.
- All four pools remain solvent (coverage ≥ 1.000000×); no anomalous jump on any lane.

## 5. Verdict

**INFERRED / conclusive for this work item:** the in-scope asset set is **12 contracts**, all 12 now read
(the 11 of S1 + ipUSDT here). The "13" was one meta entry ("Primacy of Impact") plus one unmeasured token.
ipUSDT is the same hardened IpToken class (manager=router, mint/burn→IPOR_327, no permit/hooks) and the live
USDT-pool token already drained in S17/M-038. **No new finding, no payable candidate.** The fresh drift pin
reproduces M-045's surplus identities and the M-034 vault fee; nothing drifted.

**No payable candidate is open.** The engagement's measurable surface is fully covered; the only live structural
issue (the stETH exit wall, S26/M-081..M-086) remains **NOT PAYABLE** — its root cause is the out-of-scope
Fusion vault and the program forbids third-party testing and DoS.

## 6. Method notes (reusable)
- The Immunefi scope page embeds the program JSON in an escaped JS string (`\"assets\":[...]`); parse with a
  balanced-bracket scan + `\\" -> "` then regex each object for `type|description|url`. A naive `__NEXT_DATA__`
  lookup fails (the page is not Next.js `__NEXT_DATA__`). One entry can be a non-address program designation
  ("Primacy of Impact"), so "count the URLs" over-reports by one.
- Pure-python `eth_call` via the on-disk `pools-am-nav-probe.py` keccak helper reproduces `pin-4pools.sh`
  without foundry (none is installed this ephemeral tick) — same identities, no cast dependency.
