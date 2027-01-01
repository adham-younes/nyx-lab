# S138 — s111: alarm set green, and the 26,750,248 "flow" is the vault's own wstETH→stETH unwrap (S136 §7 HYPOTHESIS falsified)

tick s111 · 2027-01-01T01:02Z · head at start **26,754,011** (`0x1983bdb`) · mode `post_window_readonly`
· read-only (`eth_call` / `eth_getCode` / `eth_getBlockByNumber` / `eth_getTransactionReceipt` / `eth_getLogs`
single-block only, **no tx sent**, no fork, no gate op)

Verdict: **NOT PAYABLE; S28 stands.** Nothing in this tick moves the payability chain. One open UNKNOWN is
closed, one recorded HYPOTHESIS is falsified, and two method rules are added.

---

## 1. OBSERVED/M-488 — standing watch, all six terms 0, WIRING GREEN, coverage byte-identical to s110

```
bash findings/harness/standing-watch.sh s111
WATCH 0x1983bdd | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422580629374962762 LP=30.376443795914765297 coverage=1.035283x rate=1.163854663488185000
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90595.227183 LP=92636.795796 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.690135 LP=17057.327195 surplus=898.585890 coverage=1.052680x

# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

Raw: `findings/snapshots/watch-s111-20270101T0103Z/` (impl, wiring, pause, soap4, emergency, SUMMARY) and
`findings/snapshots/s111-20270101T0103Z/watch.log`.

- OBSERVED: pin `0x1983bdd` = **26,754,013**. Eight EIP-1967 implementation slots SAME, WIRING GREEN, all six
  SOAP terms 0, pause partition **24 paused / 52 not-paused of 76** with **0 DISAGREE**, `emerg_not_owner=0`,
  every sub-probe `rc=0` (impl, wiring, pause, soap, emerg — the pause probe passed first try).
- OBSERVED: both `surplus` invariants **byte-identical to s65..s110** (USDC `708.639481`, USDT `898.585890`),
  and the `coverage` column is **identical to s110 on all four lanes** (stETH `1.035283x`, USDC `1.007650x`,
  USDT `1.052680x`, weETH `1.000000x`) — i.e. s110's first move in 45 ticks did **not** repeat.
- OBSERVED: the USDC `AM` and `LP` columns moved **together** (`90595.098065 → 90595.227183` and
  `92636.666678 → 92636.795796`, Δ equal at the printed 6 dp) so the surplus column is unchanged.
  INFERRED: a rate rise with supply constant on the LP side, matched on the third-party vault NAV side —
  **not** claimed as an identity event, because the printed column is 6 dp and the wei-level invariant
  (`surplus`) did not move (rule 138).
- OBSERVED — **the printed columns do not share a pin** (rule 141, new): the `AM` term in the coverage line is
  `31.422580629374962762`, which is the **26,754,011** value, while the WATCH line's pin is **26,754,013**.
  The two-block offset is exactly `2 × 35,870,919,553 = 71,741,839,106` wei of AM drift (§3), residual **0**.

## 2. OBSERVED/M-489 — `param-watch.py` against the s110 re-baseline: **drift=0, new=0** over 75 keys

```
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
...
   withdrawManager.getWithdrawFee                           9271774321361920
PARAM 0x1983bdb | keys=75 drift=0 new=0
```

- OBSERVED: at `0x1983bdb` = 26,754,011, **every one of the 75 keys equals the s110 baseline** (taken at
  26,753,900 with fee `9,271,774,321,361,920`). `new=0` — no key appeared or disappeared.
- OBSERVED: the fee is `9,271,774,321,361,920` = **0.927177 %**, **unchanged since 26,749,414** (2nd identical
  read after the s110 re-baseline, ~4,600 blocks) ⇒ **no re-bisect due** (rule 90).
- INFERRED: the two dated fee moves at 26,748,818 / 26,749,414 (S136/M-483) are the complete fee history of
  the epoch; from s111 a `PARAMDRIFT` line is a real change.

## 3. OBSERVED/M-490 — per-lane bound row at 26,754,010: stETH residual 0, USDC still WALL-CLOSED

```
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26754010
```

| lane | idle | mw | X_obs | residual | next | f\* | live |
|---|---|---|---|---|---|---|---|
| stETH | 2,253,863,002,827,023,955 | 31,422,580,665,245,882,314 | 2,274,955,880,340,597,205 | **0** | `BALANCE_EXCEEDED` | 92.827250 % | 0.927177 % |
| weETH | 0 | 0 | 0 | 0 | mw=0 | – | 0.927177 % |
| USDC | 11,269,419,830 | 90,595,227,528 | 11,269,424,081 | **−105,461,118** | `ERC20: transfer amount exceeds balance` | 87.560692 % | 0.927177 % |
| USDT | 11,116,675,375 | 17,204,690,200 | 17,204,690,200 | mw-payable | – | 35.385786 % | 0.927177 % |

- OBSERVED: stETH `idle` and `X_obs` are **bit-identical to s109 and s110** (`2,253,863,002,827,023,955` /
  `2,274,955,880,340,597,205`), residual **0**, next `BALANCE_EXCEEDED`; `X_obs − idle = 21,092,877,513,573,250`
  identical. **5th live confirmation of S110/M-396** (the AM term is the ceiling and `idle` binds).
- OBSERVED: USDC is **still WALL-CLOSED with the residual unchanged to the wei** (`−105,461,118`) and `X_obs`
  bit-identical ⇒ no flip back ⇒ rule 135 not triggered, nothing to date.
- OBSERVED: USDT `X_obs == mw = 17,204,690,200` (s110 `17,204,697,075`, −6,875 wei over 104 blocks); weETH
  `0/0/0`; `NAV == mw` on all four lanes.
- OBSERVED/M-490b — the stETH AM `maxWithdraw` came in **below** s110 (`31,422,585,579,561,861,050` at
  26,753,874 → `31,422,580,665,245,882,314` at 26,754,010) so it was **shaped, not assumed** (rules 111/139):

```
RPC=https://eth.drpc.org python3 findings/harness/am-nav-step-shape.py 26754008 26754009 26754010 26754011 26754012 26754013
     block              maxWithdraw              totalAssets              totalSupply         shares(treasury)
  26754008     31422580736987721420   2008245844941991199091 181801715964240086783965   2844611436591447877984
  26754009     31422580701116801867   2008245842649447956091 181801715964240086783965   2844611436591447877984
  26754010     31422580665245882314   2008245840356904713092 181801715964240086783965   2844611436591447877984
  26754011     31422580629374962762   2008245838064361470092 181801715964240086783965   2844611436591447877984
  26754012     31422580593504043209   2008245835771818227092 181801715964240086783965   2844611436591447877984
  26754013     31422580557633123656   2008245833479274984093 181801715964240086783965   2844611436591447877984
```

  Six consecutive pins, **constant** `d_totalAssets = −2,292,543,237,000`/block and
  `d_maxWithdraw = −35,870,919,553`/block, `totalSupply` and `shares(treasury)` **bit-identical** ⇒ pure NAV
  drift, **no discrete step** in the window (contrast s110/M-485, which found one at 26,753,874).
  Cross-check: s110's 26,753,874 pin → 26,754,008 is **137** blocks × `35,870,919,553` =
  `4,914,315,978,761` vs the observed fall `4,914,315,978,736` ⇒ residual **25 wei** over 137 steps.
  INFERRED: no new operator step on the stETH lane this tick (rule 139 required this check before any
  "mw fell" language).

## 4. OBSERVED/M-491 — the 26,750,248 "flow" RESOLVED: the vault unwrapped its own wstETH (S136 §7 falsified)

S136 §7 left one UNKNOWN off the verdict path: *"the identity of the 26,750,248 depositor and whether it is an
IPOR `provide` or a direct stETH transfer into the vault"*, with the HYPOTHESIS that it was "an ordinary AM
deposit". **The hypothesis is FALSE and the UNKNOWN is closed.** Three instruments, all read-only:

**(a) the dated block, full txs** — 250 txs, **exactly one** touches the vault:

```
# block 26750248 ts=1798719935 (2026-12-31T12:25:35Z) n_txs=250
# txs touching 0xb8a451107a9f87fde481d4d686247d6e43ed715e: 1
  HASH   0xbafc556c4164aa1b066dca34ba6b665fafcb19668246efbe0acfe7668467ff5a
  from   0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6  nonce=27228
  to     0xb8a451107a9f87fde481d4d686247d6e43ed715e  sel=0xbaae8abf  input_len=8650  value=0  gas=3609249
  status 0x1  gasUsed=2596737  n_logs=83
```

**(b) every stETH and wstETH transfer in that block, filtered to the vault** — `eth_getLogs`, one block:

```
# stETH transfers in block: 1
  stETH 0x7f39c581f595b53c5cb19bd0b3f8da6c935e2ca0 -> 0xb8a451107a9f87fde481d4d686247d6e43ed715e amt=27737557116367761  tx=0xbafc556c4164aa1b..
# wstETH transfers in block: 8
  wstETH 0x12b54025c112aa61face2cdb7118740875a566e9 -> 0xb8a451…715e amt=8482505575362765765471
  wstETH 0x990d57cf6ada1289330ecb009581699d9a7608d3 -> 0xb8a451…715e amt=2774411633265091720
  wstETH 0xb8a451…715e -> 0xc035a7cf15375ce2706766804551791ad035e0c2 amt=770606495342647131
  wstETH 0xb8a451…715e -> 0x0b925ed163218f6662a35e0f0371ac234f9e9371 amt=8322862840993763071891
  wstETH 0xb8a451…715e -> 0xbbbbbbbbbb9cc5e90e3b3af64bdaf62c37eeffcb amt=160764538657214149953
  wstETH 0xb8a451…715e -> 0xbbbbbbbbbb9cc5e90e3b3af64bdaf62c37eeffcb amt=859872073711171961
  wstETH 0xb8a451…715e -> 0x0000000000000000000000000000000000000000 amt=22128775999816255   <- BURN (unwrap)
```

- OBSERVED: the **only** stETH Transfer in the entire block is **from the wstETH contract** to the vault, for
  **`27,737,557,116,367,761` wei — equal to S136's recorded `d_balance` to the wei**. No stETH arrived from any
  external holder, and no stETH Transfer to the vault exists other than this one (census complete for the block).
- OBSERVED: the same tx **burns `22,128,775,999,816,255` wstETH** from the vault (Transfer → `0x0`) against
  S136's recorded `d_shares = +22,128,775,999,816,254` ⇒ **residual 1 wei** (wstETH `unwrap` rounding).
- OBSERVED: 83 logs, wstETH legs both ways (in from `0x12b54025…`, `0x990d57cf…`; out to Morpho Blue
  `0xbbbb…ffcb` ×2, `0x0b925ed1…`, `0xc035a7cf…`), plus **one vault-share mint**
  `Transfer(0x0 → 0x861c1cdc83a58821068845a1c47d9167e9fb25e8, 2,392,248,905,433,589,025)`; `0x861c1cdc…` has
  **1,594 bytes of code** (a contract, not the EOA).
- OBSERVED: the caller is the **same 0-byte ops EOA** as the s110 NAV step (`0x6d3b…e6e6`, nonce 27,228,
  selector **`0xbaae8abf` = `execute((address,bytes)[])`**, `status 0x1`).
- **INFERRED (the falsification):** the `d_shares / d_balance` pair that S136 §7 read at 26,750,248 is the
  **wstETH→stETH unwrap leg**, not a deposit. The Lido share count rose because `unwrap` delivers stETH
  (shares) to the vault, and the balance rose by the same unwrap; both terms moved **together, at the Lido
  rate, with no external counterparty**. So: **no depositor exists to identify** — S136's `HYPOTHESIS`
  ("an ordinary AM deposit / IPOR `provide`") is **FALSIFIED**, and the recorded `UNKNOWN` is **CLOSED**.
- **INFERRED (why it matters to the record):** this is the **5th instance** of the `0xbaae8abf` ops-EOA
  family (M-362 / M-415 / M-479 / M-485) and the **first that is an internal unwrap rather than a NAV step**.
  It also re-prices S136/M-480's confound (ii): the flow that killed both armed preregs at the s109 pin was
  **operator-executed internal accounting**, not third-party capital. The verdict does not move — the
  identity was CONFIRMED wei-exact at the 1-block span (rule 136) — but the *hazard* the census priced was
  mis-attributed in the narrative, not in the arithmetic.

## 5. Method rules added (binding, extends the set to 141)

* **(140) A share-count flow census cannot tell an external deposit from the vault's own unwrap or
  rebalance.** Both raise `shares` and `balance` together, at the token's rate, with no third party; the
  log-free census (S135/M-477) is blind to the difference by construction. Attribute the block — **one**
  `eth_getBlockByNumber(full)` + **one** `eth_getLogs` for the token, filtered to the vault — **before**
  pricing the hazard, because an internal unwrap is operator-scheduled and therefore *more* likely to land
  near an operator action, not less. Cost measured this tick: 4 RPC calls, ~10 s.
* **(141) A multi-harness snapshot does not share a pin across its printed columns.** The coverage line's
  `AM` term was read at **26,754,011** while the same run's `WATCH` line pinned **26,754,013**; the difference
  was exactly `2 × 35,870,919,553` wei of measured drift (residual **0**). Re-derive any column at its own pin
  before comparing it to another harness's pin, or a two-block drift reads as a state step (same family as
  138, one level down: there the *display* was stale, here the *pin* is).

## 6. NOT measured this tick (recorded, never assumed flat — rule 102)

- **authority probe** — not due until **s113** (3-tick cadence from s107/s110). Crawler only on a membership
  change (rule 84).
- **second clock (`lido-oracle-clock.py` census)** — not re-run. The wall-clock leg stands as measured on the
  s109 event (latency 1,308 s inside `[1296,1380]`; block projection overshot by 23 blocks). Not re-measured,
  not reported as flat.
- **fee re-bisect** — not due: fee unchanged (§2, rule 90).
- **stETH `surplus` vs the M-438 bucket sum** (9–10 wei low) — not re-read; no bucket read was taken for
  another reason, so it was not folded in (brief item g-ii).

## 7. Verdict

**NOT PAYABLE; S28 stands.** One UNKNOWN closed (26,750,248 = the vault's own wstETH unwrap), one HYPOTHESIS
falsified (S136 §7 "ordinary AM deposit"), one method pair added (rules 140/141), and every live alarm green:
`WATCH` six-zero, `PARAM drift=0 new=0`, per-lane `stETH residual 0` / `USDC WALL-CLOSED unchanged` /
`USDT mw-payable` / `weETH 0/0/0` / `NAV == mw` on all four, `f* 92.827250 %` vs live `0.927177 %`
= **91.900073 pp below**, `bound < mw`. The freeze class stays **CLOSED** (S32 + S113 + S123 + S124).
No open hypothesis, no open UNKNOWN and no open structural class remain.

## 8. Reproduce from clean state

```bash
python3 -m pip install pycryptodome requests
cd nyx-lab
# 1. alarm set
bash findings/harness/standing-watch.sh s111
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py                       # PARAM drift=0 new=0
# 2. per-lane bound row + AM shape
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26754010       # stETH residual 0
RPC=https://eth.drpc.org python3 findings/harness/am-nav-step-shape.py 26754008 26754009 26754010 26754011 26754012 26754013
# 3. the 26,750,248 flow: dated block, then every stETH/wstETH leg, then the burn amount
#    (inline; raw output in findings/snapshots/s111-20270101T0103Z/)
#    eth_getBlockByNumber(0x1982d28, true) -> 1 tx touching the vault: 0xbafc556c..7ff5a, 0xbaae8abf, status 0x1
#    eth_getLogs{address:stETH,  block:26750248, topics:[Transfer]}            -> 1 log, wstETH -> vault, 27737557116367761
#    eth_getLogs{address:wstETH, block:26750248, topics:[Transfer]}            -> 8 logs, incl. vault -> 0x0 burn 22128775999816255
```

Raw: `findings/snapshots/s111-20270101T0103Z/` (`am-nav-shape.txt`, `depositor-26750248.txt`,
`depositor-26750248-mint.txt`, `float-flow-26750248.txt`, `float-flow-26750248-b.txt`, `watch.log`) and
`findings/snapshots/watch-s111-20270101T0103Z/`.
