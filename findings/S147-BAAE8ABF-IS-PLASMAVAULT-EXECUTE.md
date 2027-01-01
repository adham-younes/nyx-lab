# S147 — `0xbaae8abf` is `execute(FuseAction[])` on a PlasmaVault, and it is in the ABI

Tick s120, 2027-01-01T04:01Z start (sandbox clock), head at start **26,754,901** (`0x1983f55`), last read pin
**26,754,935**. Every measurement below is read-only (`eth_call`, `eth_getLogs`, `eth_getTransactionByHash`,
`eth_getTransactionReceipt`, `eth_getCode`, `eth_getStorageAt`) plus Sourcify v2 metadata.
**No transaction was sent.** Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z;
`findings/RENEWAL-REQUEST.md`).

Labels: **OBSERVED** = raw output reproduced by the printed command; **INFERRED** = derived from observed
numbers with the derivation shown; **HYPOTHESIS** = not established; **UNKNOWN** = not measured.

**Result in one line.** S146 §4's UNKNOWN is **closed**, and it closes as a **record error on our side**: the
"selector accepted by the vault but not in its deployed ABI" is the vault's own **`execute((address,bytes)[])`**
(`0xbaae8abf`, tuple `struct FuseAction[]`, fields `fuse` / `data`) — **present in the verified ABI**, present in
the runtime dispatch table, **authority-gated to the operator EOA `0x6d3b…e6e6`**, and in the s119 transaction it
carried a **Morpho** round trip through a `MorphoSupplyFuse` (`exit` 92,387.880813 USDC then `enter`
92,387.816925 USDC). The `MarketBalancesUpdated` and the 10 % fee mint that S146 attributed to that selector are
emitted **inside** `execute`, by the vault's own accounting — not by a separate entry point.

---

## 0. Alarm set (run first, rule 107) — green

`bash findings/harness/standing-watch.sh s120` → `findings/snapshots/watch-s120-20270101T0402Z/`:

```
WATCH 0x1983f56 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422548560772882544 LP=30.376411727312685074 coverage=1.035283x rate=1.163853434799523043
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90596.144365 LP=92637.712978 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.631596 LP=17057.268656 surplus=898.585890 coverage=1.052681x

# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

- **OBSERVED** — all five sub-probes `rc=0`; printed pin `0x1983f56` = **26,754,902**; six SOAP terms `0`,
  `impl_drift=0`, `wiring_drift=0`; pause **24/52 of 76** with **0 DISAGREE**; `emerg_not_owner=0`; both legacy
  `surplus` invariants byte-identical to s65..s119 (`708.639481` / `898.585890`); `float`
  bit-identical (`0.025633425915716737` — no stETH rebase since 26,750,230); `WIRING GREEN`.
- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` →
  `PARAM 0x1983f75 | keys=75 drift=0 new=0`; `withdrawManager.getWithdrawFee` = `9271774321361920`
  (**11th** identical read).
- **OBSERVED** — `python3 findings/harness/fee-event-series.py` →
  `FEE-SERIES 26754933 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=NONE | window=[26754807, 26754933] | events=0`.
  **0** fee-update events over **127 blocks** ⇒ the withdraw fee has held **≥ 2,118 blocks** since 26,752,987
  (a COUNT, rule 146).
- **OBSERVED** — `pycryptodome` was **absent again** at container start (**4th** consecutive tick,
  s117/s118/s119/s120) and `requests` was absent too; both installed before the alarm set (`Crypto` 4.8.1).

---

## 1. THE WORK ITEM — what `0xbaae8abf` is

New committed instrument `findings/harness/vault-hidden-selector-probe.py` (read-only; sections A–H:
tx → code dispatch → ABI → name → shape → inner calls → guard matrix → the tx's own logs).

```
RPC=https://eth.drpc.org TX=0x94a82f77…ed61,0xe27dcd34…465b \
  python3 findings/harness/vault-hidden-selector-probe.py 26754700 26754810
```
→ `findings/snapshots/s120-20270101T0402Z/vault-hidden-selector-probe.txt`

### 1.1 The transaction, from its own receipt (status first)

- **OBSERVED** — `TX 0x94a82f778f8a8f51b9d060e16938cd07a338dd31cb9f2df3e5de63d4a6ffed61 block=26754742
  status=0x1 sel=0xbaae8abf [TARGET] from=0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6
  to=0x43ee0243ea8cf02f7087d8b16c8d2007cc9c7ca2 inlen=516 logs=13 gasUsed=523888`.
  `status=0x1`, so this is a **successful** call — the selector is dispatched and the call ran to completion.
- **OBSERVED** — the calldata is **16 words** after the selector: `0x20` (offset), `2` (array length),
  offsets `0x40` / `0x100`, then two `(address,bytes)` elements of 192 bytes each.

### 1.2 The vault is a `PlasmaVault`, not a proxy, and the selector is in its ABI

- **OBSERVED** — `# CODE_SIZE 21600 bytes`; EIP-1967 impl / admin / beacon slots all
  `0x000…000` (empty) ⇒ **immutable, non-upgradeable** code at `0x43Ee…7cA2`.
- **OBSERVED** — Sourcify v2 (`/v2/contract/1/0x43Ee…7cA2?fields=abi,compilation`) → `CONTRACT_NAME
  **PlasmaVault**`, **38** ABI functions, and the target entry verbatim:
  `{"inputs":[{"components":[{"internalType":"address","name":"fuse","type":"address"},
  {"internalType":"bytes","name":"data","type":"bytes"}],"internalType":"struct FuseAction[]",
  "name":"calls_","type":"tuple[]"}],"name":"execute","outputs":[],
  "stateMutability":"nonpayable","type":"function"}` ⇒ **`execute((address,bytes)[])` = `0xbaae8abf`**.
- **OBSERVED** — `# ABI functions=38 target_present=True known_present=True known_name=updateMarketsBalances`
  ⇒ both selectors S146 saw are **in the deployed ABI**.
- **OBSERVED** — dispatch check on the runtime code:
  `# DISPATCH target=0xbaae8abf pushes=1 known=0xe9a2e778 pushes=2 control=0x5ca1ab1e pushes=0`.
  The target has a `PUSH4` constant in the code; the random control has none, so the count is a real signal.
- **INFERRED** — S146 §4's statement "`0xbaae8abf` … **not** in the deployed ABI" is a **record error**, not an
  unknown: the selector is ABI-named `execute`. The likely cause is that the s119 census looked the selector up
  in a *name-keyed* map (the 7/8 selector `updateMarketsBalances` was found by name) instead of a
  selector-keyed one, so any function whose name was not in the lookup list read as "absent". Rule 164 below.

### 1.3 What the multicall actually did — a Morpho round trip

- **OBSERVED** — `# INNER count=2`, both elements target `0xc5660589eb7a24be23f8a564818ca1eaf9712ef3`
  (`code_size=8589`):
  - `INNER[0] sel=0xbf1c77ee` args `0x3a85e619…7ccfee49` and `92387880813`;
  - `INNER[1] sel=0x11802451` args `0x64d65c9a…83fcc64` and `92387816925`.
- **OBSERVED** — Sourcify for `0xc566…2ef3`: `CONTRACT_NAME **MorphoSupplyFuse**`, 8 functions, and
  `0xbf1c77ee = exit((bytes32,uint256))`, `0x11802451 = enter((bytes32,uint256))`
  (also present: `MARKET_ID()`, `MORPHO()`, `instantWithdraw(bytes32[])`, `enterTransient()`, `exitTransient()`).
- **INFERRED** — the operator's `execute` call **exited 92,387.880813 USDC** from a Morpho Blue market and
  **re-entered 92,387.816925 USDC** into it, i.e. a position **refresh**, with a **−63,888** (6-dec) delta.
  That 63,888 is exactly the "63,888-wei market→idle redemption" S146 recorded for this same tx.
- **OBSERVED** — the tx's 13 logs name the venue: `LOG[1]`/`LOG[2]`/`LOG[7]`/`LOG[8]` come from
  `0xbbbbbbbbbb9cc5e90e3b3af64bdaf62c37eeffcb` (**Morpho Blue**), `LOG[3]`/`LOG[9]` are USDC `Transfer`,
  `LOG[5]` is a USDC `Approval`, and the vault's own logs are `LOG[4]`, `LOG[10]`, `LOG[11]`
  (`MarketBalancesUpdated`) and `LOG[12]` (the share `Transfer` = the fee mint).
- **INFERRED** — therefore the `MarketBalancesUpdated` at 26,754,742 that S146 read as "a second entry point
  produced an MBU" is emitted **by the vault from inside `execute`**, as part of its post-fuse accounting.
  There is no separate `MarketSubstratesGranted`-style grant behind it, which is consistent with S146's
  **0 grants** census instead of contradicting it.

### 1.4 The entry is authority-gated (not permissionless)

`# GUARD` matrix, `execute` with an **empty** array (cheapest legal shape), `eth_call` at head:

```
# GUARD dead          0x000000000000000000000000000000000000dEaD ret=REVERT execution reverted
# GUARD operatorEOA   0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6 ret=OK head=0x
# GUARD feeTreasury   0xb7be82790d40258fd028beef2f2007dc044f3459 ret=REVERT execution reverted
# GUARD vaultSelf     0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2 ret=REVERT execution reverted
```

- **OBSERVED** — only the operator EOA `0x6d3b…e6e6` passes; a random EOA, the protocol's
  `poolsTreasuryManager`, and the vault itself are refused. The `PlasmaVault` ABI carries
  `authority()` `0xbf7e214f` and `setAuthority(address)` `0x7a9e5e4b`, i.e. AccessManaged-style gating.
- **INFERRED** — `execute` is **not** an unguarded arbitrary-call surface; an arbitrary caller cannot route the
  vault's funds. (A caller that *does* pass is `0x6d3b…e6e6`, the same EOA that moves the withdraw fee —
  S142/M-508 — and this is consistent, not new: it is the protocol operator.)

---

## 2. Authority probe (due at s120, 3-tick cadence from s117) — unchanged

`RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py` at block **26,754,935**
→ `findings/snapshots/s120-20270101T0402Z/withdraw-manager-authority.txt`:

- **OBSERVED** — WithdrawManager `0xad88…ee79` is still **not a proxy** (code 8,872 B, all three EIP-1967 slots
  empty); getter census still returns **only** `asset()` (reverts), `getWithdrawFee()` = `9271774321361920`
  and `getSharesToRelease()` = `0`.
- **OBSERVED** — role map unchanged: `0xdaf635de` (`updateWithdrawFee`) → **role 902**, adminRole **100**;
  `0x103cd6c8` (`updateRequestFee`) → **role 901**; **9 of 28** `PUSH4` constants are role-gated.
- **OBSERVED** — `hasRole(100, x)` = `[0, 0]` for **all** eight candidates (setter EOA, manager EOA, router,
  poolsTreasury, stETH AmmTreasury, stETH AM vault, control EOA, zero address).
- **OBSERVED** — the setter EOA passes `updateWithdrawFee(fee+1)` **and** `updateWithdrawFee(fee)` (`OK` on both,
  so no same-value guard masks the answer); every other candidate reverts with data `0x068ca9d8…` on both.
- **INFERRED** — **no membership change** since s117 ⇒ per rule 84 the crawler is **not** triggered.

---

## 3. Instrument defect found this tick (rule 165)

The first two runs of `vault-hidden-selector-probe.py` produced **partial** output and a traceback
(`NameError: name 'T_MBU' is not defined`) *after* printing `# LOGS n=13` — i.e. the log census was **blank**,
not empty. A blank section is a failure, never a zero (rule 102). Fixed by defining the topic constant before
use and re-running to completion; the numbers quoted in §1.3 come from the **completed** run. Two further
runs died in the `eth_getLogs` leg (a mevblocker stall, then a drpc **HTTP 400** on the same query), which is
why the instrument now accepts `TX=` to skip the log scan entirely — the tx hashes are already known from
s119's snapshot, so the log leg is not needed to reproduce anything in this finding.

---

## 4. What this does and does not change

- **Does not change the verdict.** `0x43Ee…7cA2` (PlasmaVault) is **not** one of the 12 in-scope addresses
  (`state/engage/S1-SCOPE-MAP.md`: 8 AMM proxies/impls + 4 ipTokens). **NOT PAYABLE; S28 stands.**
- **Does change one record.** The "unresolved dispatch" of S146 §4 is resolved as an ABI-named, code-dispatched,
  authority-gated `execute`. It is no longer an open UNKNOWN.
- **Opens one question for the next tick** (not measured here, therefore UNKNOWN): the vault's third position —
  `totalAssets 167,631,624,320 − idle 11,269,791,595 − totalAssetsInMarket(14) 153,979,844,268 = 2,381,988,457`
  wei at 26,754,840 (S146 §4) — now has an obvious **candidate**: a Morpho position that the vault's own
  `totalAssetsInMarket` bookkeeping does not cover, since §1.3 proves the vault holds and refreshes a ~92,387
  USDC Morpho position through a fuse. **HYPOTHESIS**, not a measurement: the 2,381,988,457 wei is three orders
  of magnitude smaller than that position, so if it is Morpho-related it is a *residual*, not the position.

---

## 5. Next tick (s121) — in order

1. **Alarm set**: `bash findings/harness/standing-watch.sh s121`;
   `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py`;
   `python3 findings/harness/fee-event-series.py` (quote the **count** of moves, never "unchanged since").
   `CHECK FIRST: python3 -c "import Crypto, requests"` — both were absent at container start at s120.
2. **The vault's third position (S146 §4 / §4 above)** — enumerate market ids from the
   `MarketBalancesUpdated(uint256[],int256)` history of `0x43Ee…7cA2` (do **not** probe 0..20 again), and
   compare `totalAssetsInMarket(id)` against the fuse-reported Morpho position. Test the HYPOTHESIS in §4.
3. **Fee history below 26,400,000** — resolve the manager's deploy block by code-presence bisect, then scan
   `[deploy, 26,400,000]` in the background (`python3 -u` + `timeout`). De-duplicate
   `[26,600,000, 26,701,765]` (61 pairs) and `[26,700,000, 26,754,323]` (32 pairs) before quoting any total.
4. **Drift instrument** `findings/harness/steth-mw-drift-slots.py` (never a block-count projection).
5. **Per-lane bound row** at `blockNumber-1` via `fee-edge-four-pool.py` (quote per-lane lines only).

## 6. New rules

- **164** — A selector is "absent from the ABI" only if a **selector-keyed** set says so. Comparing a 4-byte
  selector against a *name*-keyed map silently reports every function it does not know as absent (this is the
  S146 §4 error). Print `target_present=` from a dict keyed by `0x`-selector, and print the matching ABI entry
  verbatim.
- **165** — When an instrument prints a section header and then dies (`# LOGS n=13` with no rows), the section is
  **blank, not zero**, and the run is not a measurement. Re-run to completion before quoting anything from that
  section.
