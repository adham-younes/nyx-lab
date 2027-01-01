# S150 — the USDC "wall" is reachability, not liquidity: payability = min(mw, idle + market A), and the flip tx is an A→B migration, not a round trip

Tick s123, 2027-01-01T05:40Z start (sandbox clock), head at start **26,755,392** (`0x1984140`), head at
end **26,755,404**. Read-only (`eth_call`, `eth_getTransactionReceipt`, `eth_blockNumber`). **No
transaction was sent.** Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z;
`findings/RENEWAL-REQUEST.md`).

Labels: **OBSERVED** = reproduced by the printed command; **INFERRED** = derived with the derivation
shown; **HYPOTHESIS** = not established; **UNKNOWN** = not measured.

**Result in one line.** The one open HYPOTHESIS in the brief — S149/M-542, "the Morpho position refresh
*caused* the USDC wall flip" — is **FALSIFIED as a liquidity claim and replaced by a measured law**:
at the flip block both Morpho markets were liquid (idle **7,869,897,613,168** and **23,388,334,290,356**)
and the vault's claim on them was **153,979,735,249** wei, yet a withdraw of **45,298,021,773** (half of
`maxWithdraw`) reverted. The lane's payability is not a liquidity function at all: it is
**`max_payable = min(maxWithdraw(treasury), idle + pos_assets(market A))`**, closing with residual
**+0** at two pins, and the second market (B) contributes **exactly 0** to payability while holding
153,979,733,990 wei. The tx S147/M-530 called a single-market "refresh" is an **A→B migration of
92,387.88 USDC between two different Morpho markets**. **NOT PAYABLE; S28 stands** — the mechanism is
the protocol operator's own asset-management move on an out-of-scope vault, not a third-party trigger.

---

## 0. Alarm set (run first) — green, and the fee MOVED

`bash findings/harness/standing-watch.sh s123` → `findings/snapshots/watch-s123-20270101T0542Z/`

```
WATCH 0x1984145 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422530625313106137 LP=30.376393791852908680 coverage=1.035283x rate=1.163852747613470495
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90596.502822 LP=92638.071435 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.598857 LP=17057.235917 surplus=898.585890 coverage=1.052681x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

- **OBSERVED** — all five sub-probes `rc=0`; `impl_drift=0`, `wiring_drift=0`, six SOAP terms `0`, pause
  **24/52 of 76** with **0 DISAGREE**, `emerg_not_owner=0`, `WIRING GREEN`; both legacy `surplus`
  invariants byte-identical to s65..s122 (`708.639481` / `898.585890`); `float` bit-identical
  (`0.025633425915716737`).
- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` →
  `PARAM 0x198414c | keys=75 drift=1 new=0`, the single drift being
  `PARAMDRIFT withdrawManager.getWithdrawFee: 9271774321361920 -> 8330060085699020`.
- **OBSERVED** — `python3 findings/harness/fee-event-series.py` (advances the cursor) →
  `FEE-SERIES 26755404 | withdraw_fee_moves=1 | request_fee_moves=1 | last_withdraw_move=26755372`.
  The two events, quoted as a **count** (rule 146), not as "unchanged":
  `26755371 REQ_FEE ... nonce=27293 value_after=8330060085699020 = 0.833006 %` and
  `26755372 WD_FEE ... nonce=27294 value_after=8330060085699020 = 0.833006 %`, both `from=0x6d3b..e6e6`.
- **INFERRED** — the withdraw fee fell **0.927177 % → 0.833006 %** (−0.094171 pp) at 26,755,372, from the
  same operator EOA that S142/M-508 identified. This is an operator parameter on `0xad88..ee79`
  (**out of scope**); no in-scope contract's behaviour changes with it. It also **moves the S94/M-339
  liquidity model by 9.4 %** — every `model=`/`f*` number in the brief that was computed with the old
  fee is superseded from 26,755,372 forward, and only for forward pins (historical pins keep the
  historical fee, which is why this tick's historical calls are unaffected).

---

## 1. The flip block, read from the venue the tx actually touched

`RPC=https://eth.drpc.org python3 findings/harness/usdc-wall-morpho-cause.py 26754741 26754742 26755391`
→ `findings/snapshots/s123-20270101T0543Z/usdc-wall-morpho-cause-absolute.txt`

- **OBSERVED** — the flip tx `0x94a82f77..ed61` (block 26,754,742, `status=0x1`, 13 logs) carries **two
  different Morpho Blue market ids**, taken from the log topics themselves:
  `LOG[1] t0=0x9d9bd501.. id=0x3a85e619751152991742810df6ec69ce473daef99e28a64ab2340d7b7ccfee49`,
  `LOG[2] t0=0xa56fc0ad.. id=same`, `LOG[7] t0=0x9d9bd501.. id=0x64d65c9a2d91c36d56fbc42d69e979335320169b3df63bf92789e2c8883fcc64`,
  `LOG[8] t0=0xedf88704.. id=same`.
- **OBSERVED** — per-pin market state (`Morpho.market(id)`, `Morpho.position(id, vault)`):

| pin | market | tsa | tba | market_idle | vault pos_shares | pos_assets |
|---|---|---|---|---|---|---|
| 26,754,741 | A (exit) | 79,611,651,756,623 | 71,649,366,262,642 | 7,962,285,493,981 | 79,863,411,913,324,990 | 92,387,757,400 |
| 26,754,741 | B (enter) | 241,340,054,359,945 | 218,044,107,886,514 | 23,295,946,473,431 | 55,720,939,590,690,255 | 61,591,900,462 |
| 26,754,742 | A (exit) | 79,519,371,307,647 | 71,649,473,694,479 | 7,869,897,613,168 | **1,089,103,284** | **1,259** |
| 26,754,742 | B (enter) | 241,432,507,231,479 | 218,044,172,941,123 | 23,388,334,290,356 | **139,302,295,896,430,056** | **153,979,733,990** |

- **OBSERVED** — deltas at the flip block: `A d_market_idle=-92,387,880,813 d_pos_assets=-92,387,756,141`,
  `B d_market_idle=+92,387,816,925 d_pos_assets=+92,387,833,528`, vault `d_idle=+63,888`,
  `d_taim14=+42,059`, `d_totalAssets=+105,309`.
- **INFERRED** — the operator moved **92,387.88 USDC of position from market A to market B**. The
  `-92,387,880,813` on A and `+92,387,816,925` on B are the same 6-dec amount (difference 63,888 = the
  idle delta S149 measured). **S147/M-530's "exited … and re-entered … into it", i.e. a single-market
  refresh, is a record error** (rule 170): two ids, two markets.
- **OBSERVED** — the vault's own accounting closes against **both** markets after its
  `updateMarketsBalances` in that block: `taim14 = 153,979,735,249` and
  `pos_assets(A) + pos_assets(B) = 1,259 + 153,979,733,990 = 153,979,735,249`, **residual +0**.

---

## 2. The falsification: liquidity was never the constraint

`RPC=https://eth.drpc.org python3 findings/harness/usdc-wall-morpho-cause.py 26754741 26754742 26755391`
(sections `PAYABILITY LADDER` and `ABSOLUTE LADDER` in the same file)

- **OBSERVED** — at **26,754,742** every withdraw from `mw` down to `mw//2` reverts
  `ERC20: transfer amount exceeds balance`, and the absolute ladder reads:

```
26754742 idle=11,269,791,595 mode=WALL-CLOSED
        1,000,000 payable=1     1,000,000,000 payable=1    11,000,000,000 payable=1
       10,000,000 payable=1     5,000,000,000 payable=1    11,269,727,707 payable=1
      12,000,000,000 payable=0  20,000,000,000 payable=0
26754741 idle=11,269,727,707 mode=mw-payable   -> 12,000,000,000 payable=1, 20,000,000,000 payable=1, mw payable=1
26755391 idle=11,269,839,032 mode=mw-payable   -> 12,000,000,000 payable=1, 20,000,000,000 payable=1, mw payable=1
```

- **OBSERVED** — bisect at 26,754,742: `max_payable=11,269,792,854`, first revert `11,269,792,855`.
- **INFERRED — the falsification.** A 45,298 USDC withdrawal fails while market A holds
  **7,869,897,613,168** idle and market B holds **23,388,334,290,356** idle and the vault owns
  **153,979,735,249** of claim. There is **no liquidity shortage anywhere**. So S149/M-542's stated
  mechanism ("the binding term is the market-side liquidity the vault pulls through the fuses") is
  **false**, and "idle up, payability down" is not evidence of a fuse consuming liquidity.
- **OBSERVED** — the flip is not a rounding edge either: `mw-1`, `mw-2`, `mw-10`, `mw-100`, `mw-1000`,
  `mw-10000`, `mw-63888` and `mw//2` **all** revert at 26,754,742, while `mw-63888` and `mw//2` are
  payable at 26,754,741. The closed state is a ~79.3 M wei gap, not a 1-wei artefact.

---

## 3. The replacement law: payability = min(mw, idle + pos_assets(market A))

`RPC=https://eth.drpc.org python3 findings/harness/usdc-payability-identity.py 26754742 26755196 26755391`
→ `findings/snapshots/s123-20270101T0543Z/usdc-payability-identity.txt`

```
26754742 idle=11,269,791,595 mw=90,596,043,547 posA=1,259 posB=153,979,733,990
    max_payable=11,269,792,854  max_payable-(idle+posA)=+0  max_payable-(idle+posA+posB)=-153,979,733,990
26755196 idle=11,269,791,595 mw=90,596,352,837 posA=1,259 posB=153,980,698,828
    max_payable=11,269,792,854  max_payable-(idle+posA)=+0  max_payable-(idle+posA+posB)=-153,980,698,828
26755391 idle=11,269,839,032 mw=90,596,504,200 posA=123,184,814,251 posB=2,075
    max_payable=90,596,504,200  mw-max_payable=+0
```

- **OBSERVED** — at **two** pins inside the closed interval the largest non-reverting withdraw equals
  `idle + pos_assets(market A)` **exactly** (residual **+0**, not a band), and market **B contributes
  zero** even though it holds 153.98 M wei of the vault's claim.
- **OBSERVED** — at 26,755,391 the position is back in market A (`posA=123,184,814,251`,
  `posB=2,075`) and the binding term is the **share cap** (`mw - max_payable = +0`).
- **INFERRED** — therefore `max_payable = min(maxWithdraw(treasury), idle + pos_assets(market A))`,
  a three-pin law with residual 0 on both branches. The vault's withdraw path reaches **market A only**;
  a position sitting in market B is **unreachable** to `withdraw` regardless of B's own liquidity.
- **INFERRED** — S149's `X_obs = 11,269,792,854` (s122 baseline) is the same number this tick reproduces
  independently at 26,754,742 and 26,755,196, so the s122 lens and this one agree to the wei; the s122
  "residual −105,467,589" was that X_obs measured against `mw`, i.e. the **share-cap branch**, not a
  liquidity term.
- **INFERRED** — the M-505b "oscillation" now has a dated mechanism: the lane is **open** when the
  position sits in market A (share cap binds) and **closed** when the operator migrates it to market B
  (reachability binds). Every edge is an operator `execute` tx, not market drift.
- **UNKNOWN** — the exact block at which payability returned between 26,755,196 and 26,755,391 was
  **not bisected** this tick (recorded as not measured, never as flat).

---

## 4. What this tick does **not** establish

- **NOT PAYABLE. S28 stands.** The moving parts are the protocol operator's `execute`
  (`0x6d3b..e6e6`, authority-gated per S147/M-532) on vault `0x43Ee..7cA2`, which is **not** one of the
  12 in-scope addresses, and a Morpho market that is not in scope. No third party can trigger the
  A↔B migration; there is no permissionless route to the stranded state, so there is no attack, only an
  operational reachability condition. Recorded as a measurement, not a finding.
- Whether the in-scope treasury `0x1370..7Dc9` could ever be *forced* into the unreachable state by a
  third party: **no route found, and none is claimed** (it would require `execute`, which is
  `restricted` to the operator).
- The `[26,600,000, 26,700,000]` and `[26,754,323, 26,755,320]` fee sub-spans: **not scanned this tick**
  — `UNMEASURED`, never flat.
- Authority probe (due s123), second clock, stETH drift re-bisect, preregs: **not re-measured** this
  tick, never flat.

---

## 5. Method (binding, extends the set to 172)

**(170) A tx that looks like a round trip is a set of ids until you read the ids.** S147/M-530 read
"exit 92,387.880813 then enter 92,387.816925" as a refresh *in one market*; the tx's own Morpho logs
carry **two different ids**, and the position ledger confirms a full migration (A → dust of 1,259 wei,
B → 153.98 M). Before naming a mechanism, print every id the tx touched. Two legs of equal size are not
the same venue.

**(171) A fuse's `MARKET_ID()` is the vault's substrate index, not the venue's id.** `MARKET_ID()` on
`MorphoSupplyFuse 0xc566..2ef3` returns `14`, the PlasmaVault substrate id of S148's set {1,11,14}.
Passing `14` to `Morpho.market()` returns a **well-formed all-zero struct** — the failure mode is not a
revert, it is a plausible-looking measurement of nothing. (This tick's first harness run printed
`tsa=0 tss=0 tba=0 ... market_idle=0` at every pin and would have "measured" zero liquidity in both
markets.) Take venue ids from the **event topics**, and treat any all-zero struct as a failed lookup
until the id is proven.

**(172) A wall is a claim about which term binds; bisect the payable amount and decompose it against
every term that could source it.** The s114..s149 lenses asked "is `mw` payable?" and stopped at
yes/no, so "WALL-CLOSED" was read as a liquidity wall for 30 ticks. Bisecting the amount
(`max_payable`) and decomposing it against `idle`, `posA`, `posB` gave a residual of **+0** at two pins
and killed the liquidity story outright.
