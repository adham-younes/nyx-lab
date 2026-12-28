# S71 — ipToken signature surface (empty), ipstETH supply audit, and the four-lane exit gap (M-231..M-234)

Tick 2026-12-28T02:21Z–02:47Z · stage `post_window_readonly` · head pin **26,725,811 → 26,725,833**
Read-only throughout: `eth_call` / `eth_getLogs` / `eth_getStorageAt` / `eth_getCode`. **No fork, no
transaction, no gate operation.** Grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; renewal is
operator-held (`findings/RENEWAL-REQUEST.md`).

Units of work, procedure rank (a)+(b)+watch:
1. **stand watch** (M-231) at a fresh pin — the S28 §6 loop item;
2. **ipToken ERC20-signature surface** (M-232) — a scope-wide class that had never been measured
   (approvals were censused in S65/S67, but the *off-chain signature* dimension was not);
3. **ipstETH supply audit** (M-233) — an apparent 2,915-wei supply/ledger discrepancy chased to ground;
4. **four-lane exit gap + S70 trigger 3** (M-234) — the half-up lens formula extended to the two legacy
   lanes, and the first full-supply solvency test on all four pools at a single block.

Harnesses: `findings/harness/iptoken-supply-archive-pin.py` (new), `findings/harness/four-pool-exit-gap.py`
(new), `findings/harness/upgrade-watch-pin.py` (existing).
Raw: `findings/snapshots/watch-20261228T0224Z/`, `findings/snapshots/s71-iptoken-supply-20261228T0231Z/`.

> **VERDICT — no finding.** Every standing trigger is NO; the ipTokens have **no permit/EIP-712 surface at
> all** (the signature-approval class is empty, not merely unexploited); the ipstETH ledger is **exact on
> three independent read paths** and the "2,915-wei discrepancy" was a **float-formatting artifact in the
> display path** — including one in **S68's own §4 table**, which this note corrects; and a full-supply
> exit is arithmetically short by ≤ 2 wei (stETH) / 0 (weETH) / 7,282 wad (USDC) / 1,156 wad (USDT), all
> inside the half-up bound and all absorbed by the 0.5 % redeem fee. S28 stands.

---

## 1. M-231 (OBSERVED) — standing watch at 26,725,811: 12/12 identities unchanged

```bash
python3 findings/harness/upgrade-watch-pin.py latest        # pin 26,725,811
```

| trigger | measurement | verdict |
|---|---|---|
| (i) impl slot change | 8/8 proxies SAME (router `0xcc735caf…61d6`, treasEth `0x30ae182c…153c`, treasWeEth `0xb1c0ccb1…f0c0`, treasUsdc `0x866d6c95…eB49`, treasUsdt `0xabcb3ad4…a82B`, storUsdc `0x91c35e8e…6AB1`, storUsdt `0x622827f7…3F2E`, storWeEth `0x4f4f1613…EF8C`) | **NO** |
| (ii) ipToken code change | 4/4 keccaks == S30/S53 baseline: ipUSDC `0xd0b52fed…5d6cfb` 4,412 B · ipUSDT `0x3d745ef0…beaa3db` 4,412 B · ipweETH `0x4c10088b…7bd9098` 5,577 B · ipstETH `0x882e759c…794b0f9a` 4,027 B | **NO** |
| (v) `maxWithdraw < NAV` | stETH `maxWithdraw` == `convertToAssets` (31.400494517507234866) gap **0 wei**; weETH AM vault still empty | **NO** |
| weETH flow | `supply` 438,684,912,160,995,870 and `lp` 486,320,372,188,819,783 **byte-identical** to M-223/M-228 ⇒ zero weETH provide/redeem/rebalance now spans **50,511 blocks** (26,675,318 → 26,725,829) | **NO** |

Four-pool drift at the pin (Decimal-formatted, exact):

```
stETH supply=26.099860015917816652 float=0.025626723819231581 AM=31.400494517507234866 LP=30.354350981950552254 coverage=1.035309x rate=1.163008190980258174
weETH supply= 0.438684912160995870 float=0.486320372188819783 AM= 0.000000000000000000 LP= 0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70,196.480104 float=2,750.208094 AM=90,571.009638 LP=92,612.578251 surplus=708.639481 coverage=1.007652x
USDT  supply=12,839.637171 float=751.222950 AM=17,202.052008 LP=17,054.689068 surplus=898.585890 coverage=1.052688x
```

stETH exit wall re-measured, unchanged: vault `idle` 2.250764415184753447 stETH, `maxWithdraw` over-reports
realizable liquidity **13.95×**, synchronous `withdraw` bound 2.271500884913478921 stETH, end-to-end
`redeemFromAmmPoolStEth` max **1.959888339042663573 ipstETH** = 2.279366 stETH gross = **7.509 % of LP**
(S26/M-083..086 shape). Root cause remains the third-party Fusion vault ⇒ NOT PAYABLE (S26).

---

## 2. M-232 (OBSERVED) — the ipTokens have NO permit / EIP-712 surface: the class is empty

```bash
python3 - <<'PY'   # full script + output: findings/snapshots/s71-iptoken-supply-20261228T0231Z/iptoken-signature-surface.txt
# code selector census + eth_call probes from 0x…dEaD, with two controls
PY
```

Code-selector census (4/4 tokens identical in shape):

| selector | ipUSDC | ipUSDT | ipweETH | ipstETH |
|---|---|---|---|---|
| `0xd505accf` `permit(address,address,uint256,uint256,uint8,bytes32,bytes32)` | absent | absent | absent | absent |
| `0x3644e515` `DOMAIN_SEPARATOR()` | absent | absent | absent | absent |
| `0x7ecebe00` `nonces(address)` | absent | absent | absent | absent |
| `0x84b0196e` `eip712Domain()` | absent | absent | absent | absent |
| `0x23b872dd` `transferFrom` · `0x095ea7b3` `approve` · `0xdd62ed3e` `allowance` | present | present | present | present |
| `0x39509351` `increaseAllowance` · `0xa457c2d7` `decreaseAllowance` | present | present | present | present |
| `0x54fd4d50` `version()` | absent | absent | absent | absent |

Dynamic controls from `0x…dEaD`: `permit(…)`, `DOMAIN_SEPARATOR()`, `nonces(0)`, `eip712Domain()` all revert
**with empty data**, exactly like the `0xdeadbeef` and `version()` controls ⇒ no fallback, no alternate
signature entry point. `name()`/`symbol()`/`decimals()` return normally (18 decimals on all four).

- **INFERRED:** ipTokens are plain `ERC20`-without-`ERC20Permit`. There is no signature path that could
  mutate an allowance, so the "token approval abuse — off-chain signature" dimension (intel item, S7 brief)
  has **no object in scope**. Combined with S65/S67/M-210..M-213 (no third-party-pullable live allowance)
  and M-212 (no deployed `transferFrom`-from-arbitrary-`from`) the approval class is closed on **both**
  dimensions — historical and signature — not merely "not yet exploited".

---

## 3. M-233 (OBSERVED + METHOD CORRECTION) — ipstETH supply is exact; the "2,915 wei" was a float artifact

**What looked anomalous.** S68 §4 prints ipstETH `totalSupply` as `26099860015917819567` while S68 §2
(and the persisted snapshot) has `26099860015917816652` — a 2,915-wei gap inside one finding. This tick's
first archive read reproduced `…819567` at eight pins, so the gap looked like real state.

**What the three read paths say** (`findings/snapshots/s71-iptoken-supply-20261228T0231Z/`):

| read path | block(s) | value |
|---|---|---|
| `eth_call totalSupply()` head, 3 samples over ~90 s | 26,725,829 (×3) | `26099860015917816652` |
| `eth_call totalSupply()` archive (tenderly, **hex** block params) | 26,675,318 · 26,700,000 · 26,725,511 · 26,725,718 · 26,725,811 · head | `26099860015917816652` at every pin |
| `eth_getStorageAt` slot 4 (raw `_totalSupply`; slots 5/6 hold the `ipstETH` short strings) | head | `0x…016a355466c833db4c` = `26099860015917816652` |
| full-life event ledger (S68 census re-summed from `full.jsonl`) | 18,326,414 → 26,033,404 | Σmint 2,494,048,967,586,431,985,263 − Σburn 2,467,949,107,570,514,168,611 = `26099860015917816652` |
| `totalSupply()` before the first event | 18,326,413 | `0` (token deployed inside the census window) |

**Root cause of the phantom (OBSERVED, reproduced on demand).** `v / 1e18` in IEEE-754 double, printed with
`:.18f`, renders `26099860015917816652` as **`26.099860015917819567`** — the last four digits are a rounding
error of the *display*, not of the chain. The same probe printing the raw integer beside it shows
`26099860015917816652` correctly, which is exactly the pair S68 §4 exhibits. Confirmed by re-running the
corrected harness: the int column reads `…816652` at all 11 pins while the float-derived decimal column
still reads `…819567`.

- **OBSERVED:** ipstETH supply is **exact** — `totalSupply() == eth_getStorageAt(4) == Σmint − Σburn` to the
  wei at every pin from deployment to head. **M-215 stands**; "hidden ipToken supply" stays a closed negative.
- **CORRECTION to S68 §4:** the stETH row's `totalSupply(wad)` is `26099860015917816652`, not
  `26099860015917819567`. The stETH ratio (1.162902) and surplus (4.251716967661582025) are unaffected at
  the precision quoted.
- **METHOD (binding):** *never* decimalise wei with `v / 1e18` (float64 carries ~15–16 significant digits;
  an 18-decimal token balance needs 20+). Use `Decimal(v) / Decimal(10**18)` or format from the integer.
  A block-param bug found in the same pass is also binding: JSON-RPC block params are **hex quantities** —
  passing `"26675318"` asks for block `0x26675318` (644,700,952), not 26,675,318. The first run of the new
  harness had this defect; it is fixed and the defective raw file is kept as
  `ipsteth-supply-pins-DECIMAL-BLOCK-BUG.txt`.

---

## 4. M-234 (OBSERVED) — all four lanes: `lens == half_up(lp·1e18/supply)`, and trigger 3 is not violated

```bash
python3 findings/harness/four-pool-exit-gap.py 26725829
```

Single block **26,725,829** (`0x197cdc5`), so every value below is mutually consistent (the S68 "head drift"
caveat does not apply):

| pool | supply (wad) | lp (wad) | lp source | lens | half_up(lp) | match |
|---|---|---|---|---|---|---|
| stETH | 26,099,860,015,917,816,652 | 30,354,350,336,731,127,076 | `treasury.getLiquidityPoolBalance()` | 1,163,008,166,259,074,812 | same | **MATCH** |
| weETH | 438,684,912,160,995,870 | 486,320,372,188,819,783 | `treasury.getLiquidityPoolBalance()` | 1,108,586,957,762,390,199 | same | **MATCH** |
| USDC | 70,196,480,103,912,275,467,038 | 92,612,572,044,726,717,683,080 | `router.getAmmBalance().liquidityPool` (word[2]) | 1,319,333,560,708,909,696 | same | **MATCH** |
| USDT | 12,839,637,170,776,289,259,984 | 17,054,687,889,555,879,086,551 | `router.getAmmBalance().liquidityPool` (word[2]) | 1,328,284,254,665,176,515 | same | **MATCH** |

Full-supply exit at the deployed half-up (`gross = division(supply·rate,1e18)`):

| pool | gross | gap = lp − gross | half-up bound `supply/2e18+1` | trigger 3 (S70 §5) | 0.5 % fee on the same exit |
|---|---|---|---|---|---|
| stETH | 30,354,350,336,731,127,078 | **−2 wei** | 14 wei | ok | ~1.5e17 wad |
| weETH | 486,320,372,188,819,783 | **0 wei** | 1 wei | ok | 2,431,601,860,944,099 wad |
| USDC | 92,612,572,044,726,717,690,362 | **−7,282 wad** (7.282e-15 USDC) | 35,099 wad | ok | ~4.63e14 wad |
| USDT | 17,054,687,889,555,879,087,707 | **−1,156 wad** (1.156e-15 USDT) | 6,420 wad | ok | ~8.53e13 wad |

- **OBSERVED:** the half-up valuation formula previously confirmed only on the two BaseV1 lanes (M-227/M-229)
  holds on the **legacy USDC/USDT lanes** as well, with `lp` = `router.getAmmBalance(asset)` word[2] — 4/4
  exact at one block. That closes the "which lane rounds differently" question for the whole scope.
- **OBSERVED:** no pool is short of its full-supply obligation by more than the half-up bound (14 / 1 / 35,099
  / 6,420 wei respectively), so **S70 trigger 3 is not violated** anywhere. The tiny shortfalls are the
  rate-rounded-up effect, and each is 10–11 orders of magnitude below the 0.5 % redeem fee the pool keeps on
  the same exit ⇒ **not payable**.
- **INFERRED:** weETH's gap 0 at a different pin than M-230 (26,725,718) is the same statement — the weETH
  lane is exactly solvent to the wei while its flow stays at zero, which makes it the cleanest place to
  detect the *first* return of flow: any non-zero gap at a non-zero-flow pin re-opens M-230/M-234.

---

## 5. Falsification triggers (unchanged, plus one)

- any impl slot or ipToken keccak change (watch (i)/(ii)) ⇒ re-open static review;
- `lens != half_up(lp·1e18/supply)` on any of the four lanes ⇒ the formula or the lp source moved;
- `gross_full_supply > lp + supply/2e18 + 1` on any pool ⇒ revisit fee coverage;
- weETH `lp` or `supply` changes ⇒ re-run the boundary test (M-228) at the new remainder;
- **new:** any ipToken selector census that shows `0xd505accf`/`0x3644e515` appearing ⇒ the permit surface
  that is empty today would exist and must be audited (digest binding, nonce, deadline, malleability).

## 6. Residual unknowns (honest)

- **UNKNOWN, out of scope:** the stETH AM vault's instant-withdraw fuse configuration (no getter) — capacity
  measured, config unreadable; does not change payability (S26).
- **UNKNOWN:** nothing else in the 11 in-scope addresses is unread or unmeasured on a third-party-reachable
  path, per S28 §5 and re-confirmed by this watch.
