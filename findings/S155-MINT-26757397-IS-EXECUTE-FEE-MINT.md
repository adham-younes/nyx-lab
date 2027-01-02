# S155 — the 26,757,397 mint is the protocol's own `execute()` fee mint, and "value without shares" is a NAV rise, not an anomaly

Tick s128, 2027-01-02T01:03Z start (sandbox clock), head at start **26,762,434** (`0x19857c2`), last read pin
**26,757,697**. Every measurement below is read-only (`eth_call`, `eth_getBlockByNumber`,
`eth_getTransactionByHash`, `eth_getTransactionReceipt`, `eth_getCode`, `eth_getLogs`) plus Sourcify v2
metadata. **No transaction was sent.** Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired
2026-12-25T04:45Z; `findings/RENEWAL-REQUEST.md`).

Labels: **OBSERVED** = raw output reproduced by the printed command; **INFERRED** = derived from observed
numbers with the derivation shown; **HYPOTHESIS** = not established; **UNKNOWN** = not measured.

**Result in one line.** S154/M-567 is **CLOSED**: the 26,757,397 share mint is the **sixth instance of the
`0xbaae8abf` `execute(FuseAction[])` family** — operator EOA **`0x6d3b…e6e6`**, `status 0x1`, two fuses
(`StEthWrapperFuse.wrap(483,072,331,104,732)` then `MorphoFlashLoanFuse` for **4,699.150221 WETH** with 11 inner
actions) — and the mint is the vault's **own fee-share mint to `0x861c1cdc…25e8`** (a 1,594-byte unverified
contract), **not** to the treasury. The framing in the brief ("~1.0007 stETH of value arrived **without**
shares") reproduces exactly (**1,000,682,677,363,434,299 wei**) but it is **not an anomaly**: a realised gain
raises `totalAssets` at constant supply by construction, so a NAV rise never mints shares. **NOT PAYABLE;
S28 stands.**

---

## 0. Alarm set (run first, rule 107) — green

`bash findings/harness/standing-watch.sh s128`:

```
impl    rc=0
wiring  rc=0
pause   rc=0
soap    rc=0
emerg   rc=0
WATCH 0x19857c2 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025635320984763933 AM=31.437982032416594233 LP=30.391847094025443958 coverage=1.035265x rate=1.164444831332046403
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90603.738213 LP=92645.306826 surplus=708.639481 coverage=1.007649x
USDT  supply=12839.637171 float=751.222950 AM=17205.366924 LP=17058.003984 surplus=898.585890 coverage=1.052678x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

- **OBSERVED** — five sub-probes `rc=0`, all six alarm terms `0`, pause **24/52 of 76**, `WIRING GREEN`, both
  legacy `surplus` invariants byte-identical to s65..s127 (`708.639481` / `898.585890`).
- **OBSERVED** — `RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` →
  `PARAMDRIFT withdrawManager.getWithdrawFee: 9271774321361920 -> 7596474129096220`,
  `PARAM 0x19857c3 | keys=75 drift=1 new=0` — the drift is the **already-recorded s125 move** (rule 180), so
  **0 new moves**.
- **OBSERVED** — `python3 findings/harness/fee-event-series.py` →
  `FEE-SERIES 26761155 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=26760429 | events=0`
  over `[26761049, 26761155]` ⇒ fee **0.759647 %** held **≥726 blocks** since 26,760,429 (quote: value, block,
  move count — rule 146).
- **OBSERVED** — `pycryptodome` **and** `requests` absent again (**12th** consecutive tick, s117..s128);
  installed before the alarm set (`Crypto 4.8.1`, `requests 2.34.2`).

## 1. OBSERVED/M-568 — exactly ONE transaction touches the vault in block 26,757,397

```
RPC=https://eth.drpc.org python3 findings/harness/mint-at-block-decode.py 26757397
```

→ `findings/snapshots/s128-20270102T0105Z/mint-block-26757397.txt`

```
# block 26757397 (0x1984915)  AM=0xb8a451107a9f87fde481d4d686247d6e43ed715e  treasury=0x63395edaf74a80aa1155db7cd9bba976a88dee4e
# asset() = 0xae7ab96520de3a18e5e111b5eaab095312d7fe84
PIN b-1 26757396 ta=2008263523658120310126 supply=181804009728288235164523 shares(treasury)=2844611436591447877984 shares(AM_self)=0
PIN b   26757397 ta=2009292700882595829438 supply=181806589281648310317722 shares(treasury)=2844611436591447877984 shares(AM_self)=0
# txs in block: 183
# txs to/from AM: 1

TX 0x6d1fdf836d7dc116de5496619fd63eb7d313d4489edcda695bdf269fd7d8809d  from=0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6 to=0xb8a451107a9f87fde481d4d686247d6e43ed715e value=0 status=0x1 sel=0xbaae8abf
   input_len=4324 bytes  gasUsed=2643949
   ...
   Transfer 0xb8a451107a9f87fde481d4d686247d6e43ed715e 0x0000000000000000000000000000000000000000 -> 0x861c1cdc83a58821068845a1c47d9167e9fb25e8 : 2579553360075153199
```

- **OBSERVED** — 183 transactions in the block, **one** touches the vault; caller is the **ops EOA
  `0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6`** (the same key as S146/S147/S138/M-362/M-415/M-479/M-485),
  selector **`0xbaae8abf` = `execute((address,bytes)[])`** (named in S147 from the verified ABI), `status 0x1`,
  `gasUsed 2,643,949`, 4,324 bytes of calldata.
- **OBSERVED** — the supply step `+2,579,553,360,075,153,199` is **exactly** the vault-share
  `Transfer(0x0 → 0x861c1cdc83a58821068845a1c47d9167e9fb25e8)` emitted by the vault; `d_supply − mint = 0`.
- **OBSERVED** — the treasury is **not** the recipient: `shares(treasury)` is **byte-identical** at `b−1` and
  `b` (`2,844,611,436,591,447,877,984`). The mint recipient's balance moves by the whole supply step:
  `7,097,310,935,784,153,624 → 9,676,864,295,859,306,823` (`+2,579,553,360,075,153,199`).
- **OBSERVED** — `0x861c1cdc…25e8` has **1,594 bytes** of code, is **unverified on Sourcify v2** (HTTP 404), and
  **none** of the vault's address-returning getters returns it (`PLASMA_VAULT_BASE()` → `0x2de7320004f8…71ab`,
  `asset()` → `0xae7ab9…fe84`, `authority()` → `0xa3281cd6…7238`). It is the same recipient S138/M-491 saw on the
  26,750,248 mint. Its identity beyond "unverified fee-recipient contract" is **UNKNOWN** — not claimed.

## 2. OBSERVED/M-569 — the two fuse actions, decoded and named

Calldata decoded as `(address fuse, bytes data)[]` (offsets re-derived; the first parse was off by one word,
see rule 184):

```
action[0] fuse=0x8a78797412407f33cfe3026cfbcfb73c2b27c4d2 data_len=36 sel=0xa59f3e0c
   w[0] 483072331104732
action[1] fuse=0x4a6e3f7305a331ff85359e2a3e45c42ed9db52ac data_len=3908 sel=0xedc3c229
   w[0] offset 0x20, w[1] token 0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2 (WETH)
   w[2] 4699150221383461834942   (4,699.150221 WETH)
   w[3] 0x60  w[4] 0xea0 (3744)  w[5] 0x20  w[6] 11 inner actions  w[7] 0x160
```

- **OBSERVED** — Sourcify v2 `fields=compilation` names the two fuses:
  `0x8a7879…c4d2` = **`StEthWrapperFuse`** (`lib/ipor-fusion/contracts/fuses/chains/ethereum/lido/StEthWrapperFuse.sol`),
  `0x4a6e3f…52ac` = **`MorphoFlashLoanFuse`** (`lib/ipor-fusion/contracts/fuses/morpho/MorphoFlashLoanFuse.sol`).
- **OBSERVED** — the wrap leg matches to **2 wei**: the only stETH `Transfer` to/from the vault in the block is
  **out** to wstETH `0x7f39c581…e2ca0` for `483,072,331,104,732`, and the vault's stETH balance steps
  `2,253,930,401,911,905,539 → 2,253,447,329,580,800,809` (`−483,072,331,104,730`). The vault's wstETH balance
  steps `5,876,301 → 32,722,308,864,840` (`+32,722,302,988,539` wei), i.e. the wrapped output did **not** stay
  idle — it went into a position inside the same `execute` (the flash-loan loop).
- **INFERRED** — the transaction is a **leveraged rebalance**: wrap a dust amount of stETH, flash-borrow
  **4,699.150221 WETH** from Morpho Blue and run 11 inner actions (loop: supply collateral → borrow → swap).
  This is the same `execute` family and the same operator key as the s119/s120 transactions (S146/S147).

## 3. OBSERVED/M-570 — the arithmetic: the "value without shares" reproduces, and it is a NAV rise

```
d_ta     = 1,029,177,224,475,519,312   (+0.051247 % of ta_pre)
d_supply = 2,579,553,360,075,153,199   (+0.001419 % of supply_pre)   == the mint, exactly
rate_pre  = 0.01104631040129166       (ta_pre / supply_pre)
rate_post = 0.01105181450695316       (+0.049828 %)  -> the rate ROSE
mint value at rate_pre = 28,494,547,112,085,013 wei = 0.0284945 stETH
d_ta − mint_value      = 1,000,682,677,363,434,299 wei = 1.000682677 stETH
```

- **OBSERVED** — the brief's figure reproduces to the wei: **1,000,682,677,363,434,299** wei of `totalAssets`
  arrived with no share minted against it, and the minted shares are worth only **0.0284945 stETH** at the
  pre-block rate.
- **INFERRED (the correction that closes the UNKNOWN)** — this is **not** value arriving without shares; it is
  **`totalAssets` rising at constant supply**, which is what a realised gain *is* in an ERC4626 vault. The only
  shares created are a **fee-sized slice** (0.0285 stETH = **0.001419 %** of `ta`), minted to a third contract
  `0x861c…25e8`, and the effect on existing holders is **positive** (rate **+0.049828 %**). A deposit of `d_ta` would have
  minted `d_ta / rate_pre` = **9.316932e19** shares; the observed mint is **2.7687 %** of that (and its value
  is **2.7687 %** of `d_ta`), so **no depositor exists in this block** — the mint is a fee slice, and if the
  vault's performance fee is 10 % the fee was charged on a realised gain of **0.284945 stETH** (0.0284945 /
  0.10). That 10 % is a **HYPOTHESIS transplanted from the USDC vault (S146)**, not read from this vault: no
  performance-fee getter exists in its verified ABI, and the observed **2.7687 %** ratio does not by itself
  support 10 %.
- **OBSERVED (rule 182 satisfied)** — the block carries **no** `TokenRebased` (S154/M-565 located the rebase at
  26,757,377, 20 blocks earlier, and this harness found no stETH-wide event). The step is therefore **not** a
  rebase and is **not** called one.
- **UNKNOWN** — **which** of the 11 inner flash-loan actions produced the **+1.00068 stETH** mark. Candidates
  are a swap executed better than the vault's own mark and a position revaluation; the inner call array is
  **not decoded this tick**. This is an out-of-scope vault-internal quantity and does not gate any verdict.

## 4. Why this changes nothing on the engagement (and what it does change in the record)

- **OBSERVED** — every number above is a read of **`0xB8a4…715E`**, the IPOR Fusion PlasmaVault the in-scope
  stETH AMM treasury *holds shares in*; the vault is **not** one of the 12 in-scope addresses (S1-SCOPE-MAP,
  and the S147/S148 identity work). The fee recipient `0x861c…25e8` is likewise out of scope.
- **INFERRED** — the mint is the **protocol's own** action by the **operator key**, executed under
  `execute()` (authority-gated, S147), so there is no third-party actor and no user-reachable path here.
  Nothing in this tick is a candidate: no attacker, no unauthorised caller, no value leaving the scope.
- **Record corrections, written once:**
  1. The stETH-lane `mw`/`ta` **positive interval** at 26,757,397 (S154/M-564) is **operator-executed
     `execute()` accounting**, exactly like the 26,750,248 interval (S138/M-491) — a family of **6** now.
  2. "Value arrived without shares" must not be quoted as an anomaly. It is the **definition** of a gain in
     an ERC4626 vault, and the only share creation to look for is a **fee mint** — here 0.001419 % of `ta` to
     an unverified fee-recipient contract, diluting nothing.
  3. S146's "10 % performance fee to treasury `0xb7be…3459`" is the **USDC** vault's shape. On the **stETH**
     vault the fee shares go to **`0x861c…25e8`**, and the treasury's shares do not move. Do not transplant the
     recipient across vaults (extends rule 115: generalise the shape, never the number or the address).

## 5. Method rules added (binding, extends the set to 186)

* **(184) A hand-rolled ABI decode must be checked against a printed word index before its numbers are
  quoted.** The first parse of `execute((address,bytes)[])` read the element's `bytes` offset relative to the
  wrong base and printed `data_len = 74912976931331578210764729224866644372383109796031375839851271178350984542042`
  and a fuse address `0x8a787974…` with selector `0x0ab241dc`. A `data_len` larger than the transaction's own
  input, or a selector that is a slice of another address, is a **decode error, never a finding** (extends
  174/178). The fix is one line (`bytes` offset is relative to the **element** start, not to the offset word)
  and the corrected parse reproduced the `StEthWrapperFuse` argument to **2 wei** against the token's own
  `Transfer`.
* **(185) "Value arrived without shares" is a category error on an ERC4626 vault.** `totalAssets` rising at
  constant `totalSupply` **is** a gain; shares are minted only for deposits and fees. Before writing
  "unbacked shares" or "value without shares", compute `d_ta / rate_pre` (the shares a deposit *would* have
  minted) and compare it to the observed mint: here **9.316932e19** vs **2.579553e18** = **2.7687 %**, which
  names the mint as a **fee slice**, not a deposit and not an anomaly.
* **(186) A fee recipient is per-vault state, not a protocol constant.** S146 recorded the USDC vault's fee
  shares going to treasury `0xb7be…3459`; on the stETH vault the same `execute` family mints to
  `0x861c1cdc…25e8` while `shares(treasury)` is byte-identical across the mint. Read `balanceOf(recipient)`
  at `b−1` and `b` and require it to move by **exactly** `d_supply` before naming a recipient (extends 115).

## 6. NOT measured this tick (recorded, never assumed flat — rule 102)

- **per-lane bound row at `blockNumber−1`** (`fee-edge-four-pool.py`, per-lane lines only) — not re-measured
  s124..s128; the s122 baseline (26,755,196) is **dead** after the 26,757,377 rebase. Not flat.
- **`steth-mw-drift-slots.py`** drift profile — not re-run; the `+11.2 wei/slot` calibration is still
  **UNKNOWN** post-rebase.
- **second clock (`lido-oracle-clock.py`)** — not re-run at s115..s128. Not flat.
- **preregs** — not re-recorded (rule 98); `freeze-margin-rebase-prereg.json` stands untouched.
- **authority probe** — not due until **s130** (3-tick cadence from s127).

## 7. Verdict

**NOT PAYABLE; S28 stands.** One UNKNOWN closed (**M-567** → the 26,757,397 mint is the operator's own
`execute()` fee mint to `0x861c…25e8`, not a rebase, not a donation, not a deposit), one framing corrected
(rule 185), three method rules added, and every live alarm green: `WATCH` six-zero with `WIRING GREEN`,
`PARAM drift=1 new=0` (already-recorded move), `FEE-SERIES 0+0` with the fee at **0.759647 %** held **≥726
blocks**. Freeze class stays **CLOSED** (S32 + S113 + S123 + S124).
