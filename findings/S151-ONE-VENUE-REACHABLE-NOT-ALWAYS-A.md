# S151 — the reachable venue is not market A: three venues, exactly one reachable at a time, and the recovery edge is an operator B→(A+C) split with residual 0

Tick s124, 2027-01-01T06:03Z start (sandbox clock), head at start **26,755,502** (`0x19841ae`). Read-only
(`eth_call`, `eth_getLogs`, `eth_getTransactionReceipt`, `eth_getBlockByNumber`). **No transaction was
sent.** Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z;
`findings/RENEWAL-REQUEST.md`).

Labels: **OBSERVED** = reproduced by the printed command; **INFERRED** = derived with the derivation
shown; **HYPOTHESIS** = not established; **UNKNOWN** = not measured.

**Result in one line.** The s123 law `max_payable = min(mw, idle + pos_assets(market A))` is **not a law
about market A** — it is a law about **one reachable venue at a time**, and at 26,750,000 the reachable
venue was **market C**, not A: `max_payable = 26,665,296,588 = idle 11,268,586,860 + posC 15,396,705,828
+ 3,900`, while **posA was dust (1,718)** and **posB held 138,570,345,506** and was unreachable. The
s123 pins closed with residual 0 only because A happened to be the reachable venue at all three. The
recovery edge itself is **dated and attributed**: first payable block **26,755,287** (last closed
26,755,286), moved by a **single operator tx** `0x4bf80262..9f4f` (nonce 27291, selector `0xbaae8abf`,
`from=0x6d3b..e6e6`) which withdrew **153,980,903,758** from market **B** and supplied **123,184,684,805
to A + 30,796,171,516 to C**, leaving **+47,437** idle — value accounted with **residual 0** from the
receipt's own Transfer logs. **NOT PAYABLE; S28 stands.**

---

## 0. Alarm set (run first) — green

`bash findings/harness/standing-watch.sh s124` → `findings/snapshots/watch-s124-20270101T0603Z/`

```
WATCH 0x19841ad | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422526841086602581 LP=30.376390007626405133 coverage=1.035283x rate=1.163852602623171649
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90596.572458 LP=92638.141071 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.591916 LP=17057.228976 surplus=898.585890 coverage=1.052681x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

- **OBSERVED** — all five sub-probes `rc=0`; `impl_drift=0`, `wiring_drift=0`, six SOAP terms `0`, pause
  **24/52 of 76** with **0 DISAGREE**, `emerg_not_owner=0`, `WIRING GREEN`; both legacy `surplus`
  invariants byte-identical to s65..s123 (`708.639481` / `898.585890`); `float` bit-identical
  (`0.025633425915716737`, no rebase since 26,750,230).
- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` →
  `PARAM 0x19841ae | keys=75 drift=1 new=0`; the single drift is the **already-recorded** s123/M-544 fee
  (`withdrawManager.getWithdrawFee: 9271774321361920 -> 8330060085699020`), **no new key**.
- **OBSERVED** — `python3 findings/harness/fee-event-series.py` (advances the cursor) →
  `FEE-SERIES 26755502 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=26755372 |
  window=[26755405, 26755502] | events=0`. Quoted as a **count** (rule 146): **0 moves over 98 blocks**
  ⇒ the fee has held **≥130 blocks** since 26,755,372. Not "unchanged since".
- **OBSERVED (environment)** — `python3 -c "import Crypto, requests"` **failed for both** at tick start
  (8th consecutive tick, s117..s124); installed (`pip install pycryptodome requests` → Crypto 4.8.1).

---

## 1. The recovery edge: dated, and moved by one operator tx

`RPC=https://eth.drpc.org python3 findings/harness/usdc-wall-flip-bisect.py 26755196 26755391` →
`findings/snapshots/s124-20270101T0604Z/usdc-flip-bisect-26755196-26755391.txt`

```
lo 26755196: idle=11269791595 maxWithdraw=90596352837 pay=False  execution reverted: ERC20: transfer amount exceeds balance
hi 26755391: idle=11269839032 maxWithdraw=90596504200 pay=True
FLIP: last block with pay=False = 26755286; first block with pay=True = 26755287
```

- **OBSERVED** — the closed interval that s123 left unbisected is `[26,754,742, 26,755,286]`; payability
  returns at **26,755,287**. The s123 `UNKNOWN` ("the exact block at which payability returned between
  26,755,196 and 26,755,391 was not bisected") is **closed**.
- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/usdc-mode-edge-tx.py 26755287` (new
  instrument, §5): block 26,755,287 has **289 txs and exactly one** whose `to` is the AM vault —
  `0x4bf8026201f655183bd4242d31e1e2163a5a0421b9868a38a5a8c26246a89f4f`, `from=0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6`
  (the operator EOA of S142/M-508), `nonce=27291`, `sel=0xbaae8abf`, 740 bytes, `status=0x1`, 19 logs,
  `gasUsed=593,885`. No other vault/treasury/Morpho tx in the block ⇒ **the edge is one tx, not drift**.

## 2. What that tx did — a B → (A + C) split, value-accounted from the receipt

Same run, receipt log dump (topics computed locally, §5):

```
LOG[2]  Morpho Withdraw market=0x64d65c9a..fcc64 (B) onBehalf=0x43Ee..7cA2 [caller 153980903758 139302294018353871]
LOG[3]  USDC Transfer 0xbbbb..ffcb -> 0x43Ee..7cA2 value=153,980,903,758
LOG[8]  Morpho Supply   market=0xb323495f..c86cc (C) onBehalf=0x43Ee..7cA2 [30796171516 26610431322951704]
LOG[9]  USDC Transfer 0x43Ee..7cA2 -> 0xbbbb..ffcb value=30,796,171,516
LOG[14] Morpho Supply   market=0x3a85e619..fee49 (A) onBehalf=0x43Ee..7cA2 [123184684805 106484442390959829]
LOG[15] USDC Transfer 0x43Ee..7cA2 -> 0xbbbb..ffcb value=123,184,684,805
LOG[17] MarketBalancesUpdated (0xf1adf92e..)
LOG[18] USDC Transfer 0x0000..0000 -> 0xb7be..3459 value=923,260        (performance-fee share mint)
```

- **OBSERVED** — value identity, all four terms from the receipt and one `eth_call`:

```
in  from B : 153,980,903,758
out to A   : 123,184,684,805
out to C   :  30,796,171,516
idle delta :          47,437   (USDC.balanceOf(vault) 11,269,791,595 -> 11,269,839,032)
sum        : 153,980,903,758   residual = 0
```

- **INFERRED** — the s123 A/B lens was **incomplete, not wrong**: the position left B, and only 80 % of
  it arrived in A. My first read of the same numbers as a **30,796,187,823 wei loss** was an artefact of a
  two-venue model; the receipt's third `Supply` log (market **C**) closes it to **0**. This is rule 171's
  failure mode one level up: an id list, not an id, was assumed complete (rule 173).
- **OBSERVED** — the vault's own book agrees with the receipt, to the wei. `totalAssetsInMarket(14)`
  (substrate 14, S148's id) and the venue sum, measured at both pins
  (`findings/snapshots/s124-20270101T0604Z/vault-book-check-26755287.txt`):

```
                       26,755,286        26,755,287
totalAssetsInMarket(14) 153,980,803,036   153,980,859,654   (d = +56,618)
posA + posB + posC      153,980,875,962   153,980,859,655   (residual -72,926 / +1)
totalAssets()           167,632,295,401   167,632,398,817   (d = +103,416)
getUnrealizedManagementFee()  1,219,616       1,220,255     (d = +639)
```

  At the edge the book and the venues agree to **+1 wei** (the book was written by the tx's own
  `MarketBalancesUpdated`); at the pre-edge pin they differ by **−72,926** = interest accrued in market B
  since the last book write, i.e. the book is a *last-update* value and the venue is a *live* value.
  `getTotalAssetsInAllMarkets()` and `getGrossTotalAssets()` both revert `0x1425ea42` at these pins — the
  selectors are not in this deployment's dispatch, so the gross identity of S148 is re-read only through
  `totalAssets()` + `getUnrealizedManagementFee()` here.

## 3. The falsification: the reachable venue is ONE venue, and it was not A

`RPC=https://eth.drpc.org python3 findings/harness/usdc-payability-identity.py 26750000 26753172`
→ `findings/snapshots/s124-20270101T0604Z/usdc-payability-identity-historical-C.txt`

```
26750000 idle=11,268,586,860 mw=90,589,626,210 posA=1,718 posB=138,570,345,506 posC=15,396,705,828
    max_payable=26,665,296,588  max_payable-idle=+15,396,709,728
    max_payable-(idle+posA)=+15,396,708,010   max_payable-(idle+posA+posB)=-123,173,637,496
    mw-max_payable=+63,924,329,622
26753172 idle=11,269,561,453 mw=90,594,341,938 posA=153,975,326,721 posB=3,104 posC=0  -> mw binds
```

- **OBSERVED** — at 26,750,000 `max_payable = 26,665,296,588`, and `max_payable − idle = 15,396,709,728`
  is **posC (15,396,705,828) + 3,900**, i.e. market **C** was the reachable venue; `posA` was **1,718**
  and `posB` **138,570,345,506** was not reachable. The s123 form `max_payable = idle + posA` is off by
  **+15,396,708,010** at this pin — five orders of magnitude, not a band.
- **OBSERVED** — at the s123 closed pins with the C term added
  (`usdc-payability-identity.py 26755286 26755287 26755502`, snapshots dir): at **26,755,286**
  `posC=0`, `max_payable = 11,269,792,854 = idle + posA` residual **+0** (third closed pin, s123's two
  reproduced); at **26,755,287** and **26,755,502** `mw` binds (`mw−max_payable = +0`) with
  `idle+posA = 134,454,525,096` / `134,454,919,646` ≫ `mw`.
- **INFERRED — the corrected law.** `max_payable = min(mw, idle + pos_v + ε)` where **v is exactly one
  venue at a time** and `ε` is the interest accrued inside the `withdraw` call since the market's last
  accrual (`Morpho.market()` returns last-synced totals). `ε = 0` when `pos_v` is dust (the s123 pins),
  and `ε = 3,900` on a 15,396,705,828 position = **2.53e-7 relative**, consistent with ≈22 blocks of 3 %/yr
  on a stale window — **INFERRED, not proven**; the identity is exact only up to that accrual.
- **INFERRED** — therefore `mw` overstates what the in-scope treasury `0x1370..7Dc9` can actually
  withdraw by `mw − max_payable`, which at 26,750,000 was **63,924,329,622 wei = 70.6 % of `mw`**. That
  is the "USDC wall" in one number: not liquidity, not the fee (S144: the whole fee band is 0.0255 % of
  the wall), but **single-venue reachability** plus the operator's rebalancing cadence.

## 4. The venue set, derived from events (not inherited from an earlier tick)

`TIMELINE=1 python3 findings/harness/usdc-morpho-venue-census.py 26740000 26755502` (new instrument, §5)

- **OBSERVED** — over `[26,740,000, 26,755,502]`: **23** Morpho `Supply` and **26** `Withdraw` events
  with indexed `onBehalf` = the vault, on **exactly 3 distinct market ids**:

| tag | market id | supply | withdraw | first supply (in window) | last withdraw | Σ supply assets | Σ withdraw assets |
|---|---|---|---|---|---|---|---|
| A | `0x3a85e619..ccfee49` | 7 | 9 | 26,742,181 | 26,754,742 | 877,614,824,437 | 785,231,306,699 |
| B | `0x64d65c9a..83fcc64` | 8 | 10 | 26,740,048 | 26,755,287 | 1,093,138,364,072 | 1,154,738,364,593 |
| C | `0xb323495f..acbc86cc` | 8 | 7 | 26,742,181 | 26,753,171 | 569,651,121,851 | 600,438,489,516 |

- **OBSERVED** — the timeline is **20 rebalance batches** (blocks 26,740,048 / 26,742,181 / 26,742,628 /
  26,743,080 / 26,743,277 / 26,743,476 / 26,744,568 / 26,748,387 / 26,750,123 / 26,750,618 / 26,751,166 /
  26,752,108 / 26,752,206 / 26,753,171 / 26,753,251 / 26,754,245 / 26,754,742 / 26,755,287), each one a
  full `Withdraw`-from-one-venue + `Supply`-into-one-or-two-venues triple. **Market C is not new at the
  edge** — it first appears at 26,742,181, the same block as A, and held 30.8 M wei through every s122 and
  s123 lens without being named.
- **INFERRED** — "last touched" does **not** predict the reachable venue: at 26,748,387 the operator moved
  A → (B 138.57 M + C 15.40 M) and the reachable venue at 26,750,000 was **C**, not A and not the largest
  leg. At 26,754,742 the operator moved A → B and the reachable venue stayed **A** (dust 1,259). The
  selector is **UNKNOWN** and is vault-internal (`PlasmaVault` substrate configuration on the
  out-of-scope vault `0x43Ee..7cA2`); it is **not** measured here and must not be narrated.

## 5. What this tick does **not** establish

- **NOT PAYABLE. S28 stands.** Every state change in §1–§4 is the protocol operator's `execute`
  (`0xbaae8abf`, `from=0x6d3b..e6e6`, authority-gated per S147/M-532) on vault `0x43Ee..7cA2`, which is
  **not one of the 12 in-scope addresses**, against Morpho Blue markets that are not in scope. No
  permissionless route to the unreachable state was found or is claimed.
- **UNKNOWN — is market C reachable now?** It is **not testable at this pin**: discrimination requires
  `idle + pos_v < mw < idle + pos_v + pos_other`, and here `idle+posA = 134,454,919,646 > mw =
  90,596,571,768`, so the share cap binds and the liquidity branch is never exercised. Explicit test
  condition, to run only when it holds: bisect `max_payable` at a pin where `mw > idle + posA` and
  `posC > 0`, and check whether `max_payable − idle − posA ≈ posC`.
- **UNKNOWN — which mechanism selects the reachable venue** (last grant? fuse config? substrate order?).
  Not measured, not guessed.
- **Not measured this tick (recorded, never flat):** the two fee sub-spans `(26,600,000, 26,700,000)` and
  `(26,754,323, 26,755,320)`; the per-lane `fee-edge-four-pool.py` row at `blockNumber-1`; stETH drift
  re-bisect; the second clock; preregs.
- **Measured this tick and unchanged:** the authority probe (overdue from s123) —
  `withdraw-manager-authority.py`: role **902** / `adminRole 100`, `grantDelay 0`, **9 of 28** PUSH4
  selectors role-gated (`0xdaf635de`→902, `0x103cd6c8`→901, `0xdf7843ae`→200, `0x2eb6be66`/`0x99fd908c`→100,
  `0x5aa42e1c`/`0xd8b3b0b4`→3, `0x87ef0b87`/`0xdb99bddd`→5), **no membership change** vs s120/M-532 ⇒
  **no role crawler** (rule 84).

## 6. Method (binding, extends the set to 175)

**(173) A decomposition is only as complete as its venue list, and the list must be derived from events,
not inherited from the previous tick.** The A/B pair came from one tx's two log topics at s123 and was
then used as *the* venue set for every payability claim. The vault has **3** venues, and market C held
30,796,171,516 wei through all of it. Derive ids from `Supply`/`Withdraw` events filtered on
`onBehalf == subject`, print the count of distinct ids, and treat "the set is {…}" as a measurement with
a window, not a fact.

**(174) An absurd number is a decode error, never a finding.** Morpho `Supply` data is
`[assets, shares]` but `Withdraw` data is `[caller, assets, shares]` — reading word 0 on `Withdraw`
returned the caller address as an amount and printed Σ withdraw = `3.49e45` wei. The first run of
`usdc-morpho-venue-census.py` produced exactly that. Any sum five orders of magnitude off its own
per-event magnitudes is a decoder bug: fix the decoder, then quote the number.

**(175) A residual-0 identity is a law about the pins you measured, not about the system.** `max_payable
= idle + posA` closed with residual **+0** at three pins and was written up as a law; at a fourth pin,
chosen so that the *named state variable* (which venue holds the position) differs, it misses by
**+15,396,708,010**. Before promoting a residual-0 identity: identify the state variable it names,
change that variable, and re-measure. When it moves, restate the law with the variable explicit
(`pos_v`, one venue at a time) and record the residual band that appears (`ε = 3,900` on a 15.4e9
position = the in-call accrual).

---

## 7. Instruments

- **new** `findings/harness/usdc-mode-edge-tx.py <block> …` — lists every tx in the block targeting the
  vault / treasury / Morpho (hash, sender, nonce, selector, byte size), diffs the vault's Morpho claim on
  markets A and B across `block-1 → block`, prints the vault's USDC idle delta, and dumps the vault tx's
  receipt with USDC `Transfer` and Morpho `Supply`/`Withdraw` decoded from **locally computed** topics.
  Read-only (`eth_call`, `eth_getBlockByNumber`, `eth_getTransactionReceipt`).
- **new** `findings/harness/usdc-morpho-venue-census.py [from] [to]` — `eth_getLogs` on Morpho Blue
  filtered to `onBehalf == vault`, prints distinct market ids with supply/withdraw counts and asset
  totals; `TIMELINE=1` adds the per-event timeline. mevblocker, `LOG_CHUNK=3000`, retries with backoff
  and an explicit user-agent (mevblocker answers **403** to urllib's default UA — second tick this has
  bitten).
- **extended** `findings/harness/usdc-payability-identity.py` — now prints `posC` and the
  `max_payable − (idle+posA+posB+posC)` residual, so the C term can never again be silently absent.
