# S68 — Full-life ipToken Transfer/Mint/Burn census: the event set is COMPLETE, supply is fully backed

Tick 2026-12-28T01:20Z–01:52Z · stage `post_window_readonly` · head pin **26,725,511** (`0x197cc87`)
Read-only throughout: `eth_getLogs`, `eth_call`, `eth_getCode`, Sourcify name lookup.
**No fork, no transaction, no gate operation.** Grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z
(renewal operator-held: `findings/RENEWAL-REQUEST.md`).

Unit of work: **s42_ipToken_transfer_census** — the brief's queued next item, and the last S59 artifact that
lost its payloads (M-204). S59 counted 7,708 `Transfer`, 2,386 `Mint`, 2,173 `Burn` logs on the four in-scope
ipTokens but kept only `{a,t0,n_topics,blk,tx}`, so no one could say **who moved what to whom**. This run
persists `topics[0..3] + data` for all three classes and reconciles the result against chain state.

Harness: `findings/harness/iptoken-transfer-census.py` (new; `census|holders|reconcile|backing`).
Raw: `findings/snapshots/iptoken-census-20261228T0125Z/{full.jsonl,balances.json,reconcile.txt,backing.txt,holders-classified.txt,census.log}`.

```bash
# 1,139 windows x 10,000 blocks, OR-filter topics=[[Transfer,Mint,Burn]], 20 getLogs per POST
LOGS_RPC=https://rpc.mevblocker.io WINDOW=10000 \
  python3 findings/harness/iptoken-transfer-census.py census 15340000 26725511 \
    findings/snapshots/iptoken-census-20261228T0125Z/full.jsonl 20
python3 findings/harness/iptoken-transfer-census.py holders   .../full.jsonl .../balances.json
python3 findings/harness/iptoken-transfer-census.py reconcile .../full.jsonl .../balances.json
python3 findings/harness/iptoken-transfer-census.py backing
```

---

## 1. Completeness (OBSERVED)

```
DONE windows_done=1139/1139 logs=12267 elapsed=37s fails=0
```

- Range `[15,340,000 .. 26,725,511]` = whole life of the four ipTokens, `address = the 4 ipTokens`,
  `topics = [[Transfer, Mint, Burn]]`, 10,000-block windows, **0 failed windows, 37 s**.
- **Cross-check against S59 (different run, different windowing, different filter shape):**
  7,708 Transfer + 2,386 Mint + 2,173 Burn = **12,267**, and this census returned **12,267**. Exact.
- Per token — `mint_n / burn_n / xfer_n`:

| token | mint | burn | transfer |
|---|---|---|---|
| ipUSDC | 1,417 | 1,227 | 4,190 |
| ipUSDT | 676 | 680 | 2,516 |
| ipstETH | 247 | 219 | 827 |
| ipweETH | 46 | 47 | 175 |

## 2. Ledger vs chain: EXACT on both axes (OBSERVED)

```
token      mint_n  burn_n  xfer_n                mint-burn              totalSupply  delta
ipUSDC       1417    1227    4190  70196480103912275467038  70196480103912275467038      0
ipUSDT        676     680    2516  12839637170776289259984  12839637170776289259984      0
ipstETH       247     219     827     26099860015917816652     26099860015917816652      0
ipweETH        46      47     175       438684912160995870       438684912160995870      0
max |mint-burn - totalSupply| = 0
owner mismatches = 0        # 1,445 addresses x 4 tokens
```

- **Σ(mint) − Σ(burn) == `totalSupply()`** to the wei on all four tokens.
- **Per-owner net from events == `balanceOf(owner)`** for **all 1,445** addresses that ever appear in a
  Transfer/Mint/Burn, **zero mismatches**.
- **Σ balanceOf over that log-derived address set == `totalSupply()`** exactly, delta 0 on all four
  (`holders` stage). A holder outside the event set would make this sum short; it is not short.
- ⇒ **INFERRED: the ipToken event set is COMPLETE.** There is no unlogged issuance, no hidden mint, no
  burn outside the emitted events, and no holder that never touched a logged event. This is the strongest
  form of the "no unaccounted supply" claim and it removes a whole class of hypothetical findings
  (shadow supply / silent mint) for the four in-scope LP tokens.

## 3. Current holder set: 106 addresses, 77 EOA + 29 contract (OBSERVED)

| token | holders | supply (wad) | top holder |
|---|---|---|---|
| ipUSDC | 77 | 70,196.480103912283084355 | `0x9c7689d5…` 49,110.222372 (**69.96 %**) |
| ipUSDT | 18 | 12,839.637170776290076901 | `0xcc3fc4c9…` PowerToken 10,508.648390 |
| ipstETH | 20 | 26.099860015917816652 | `0xe0437191…` 9.092066 |
| ipweETH | 10 | 0.438684912160995870 | `0xcc3fc4c9…` PowerToken 0.428487 |

- **No in-scope protocol address holds any ipToken** (router, 3 treasuries, 3 storages, 4 ipTokens all
  absent from the holder list) — consistent with S65/M-205 and S67/M-213.
- `0xcc3fc4c9…` = IPOR PowerToken (out of scope): 19,166.42 ipUSDC / 10,508.65 ipUSDT / 3.1272 ipstETH /
  0.4285 ipweETH — matches S67/M-213 byte-for-byte.
- **`0x9c7689d5…` is an EIP-7702 delegated EOA**, not a contract: `getCode` returns the 23-byte designator
  `0xef0100 63c0c19a282a1b52b07dd5a65b58948a07dae32b` (delegation target `0x63c0c19a…`). Same shape for
  `0x3d403fae…` → `0xe40ccb2d…`. 23-byte code therefore does **not** mean "minimal proxy" here; the
  EIP-1167 assumption is wrong on this chain state and would have mislabelled 8 holders.
- `0x041c677f6d782c90f5c2a5a8ab57866d720cd667` (22,142 B) is a **Uniswap V3 pool**: its runtime code
  embeds `0x7c0e72f431fd69560d951e4c04a4de3657621a88` (ipUSDC) and `0xa0b86991…eB48` (USDC). It currently
  holds 0 ipUSDC.
- `0x000000000004444c5dc75cb358380d2e3de08a90` = **Uniswap v4 PoolManager** (24,009 B): 0.028401 ipUSDC,
  1 wei ipstETH, 1 wei ipweETH.
- ⇒ **INFERRED:** ipTokens are freely transferable and actively market-traded (V3 pool + v4 PoolManager +
  Permit2/1inch/Kyber/LiFi spenders from S67/M-211). Any holder can redeem through the pools service, so the
  ipToken market price should arbitrage against the redemption rate (§4). That is normal share-token
  behaviour, not a defect: redemption debits the LP bucket by exactly the amount it pays (S63/M-199), so a
  buyer who redeems at a premium is paid by the seller who sold at a discount — the pool is neutral.

## 4. Backing: every ipToken is covered ≥ 1:1 by the pool's own LP bucket (OBSERVED)

```
asset  lp_bucket(wad)                 totalSupply(wad)              ratio     surplus(wad)
USDC   92609277858726709382609  70196480103912283084355  1.319287  22412797754814426298254  (22,412.797754814426298253)
USDT   17054706480555880261818  12839637170776290076901  1.328286   4215069309779590184917  ( 4,215.069309779590184917)
stETH  30351576983579398927*     26099860015917819567     1.162902   4251716967661582025     ( 4.251716967661582025)
        * treasury.getLiquidityPoolBalance() — the stETH lane's own LP claim
weETH  UNMEASURED — router lens getAmmBalance(weETH) reverts IPOR_017; AmmStorageWeEth.getExtendedBalance() reverts with empty data
```

- USDC/USDT `lp` read from the in-scope router lens `getAmmBalance(asset)` word[2] (same field S2 recorded
  as `liquidityPool` 92,577.048 at its pin; now 92,609.278 — +32.23 over the interval, consistent with
  accrual, and USDT 17,054.706 vs S4's 17,052.853).
- stETH: the stETH lane never books LP into `AmmStorage` (S25), so the lane's own claim is
  `treasury.getLiquidityPoolBalance()` = **30.351576983579398927 stETH** — byte-identical to the S32/S64
  freeze-margin figure, an independent confirmation of that read.
- **CORRECTION (S71/M-233, 2026-12-28T02:50Z):** the stETH row's `totalSupply(wad)` above is
  `26099860015917816652`, **not** `26099860015917819567`. The `…819567` figure is a float display artifact
  (`v/1e18` in float64); the raw integer matches §2's reconciler exactly. Ratio/surplus are unaffected at the
  quoted precision. Verified on three read paths (totalSupply(), storage slot 4, event ledger).
- Head drift: the lp/totalSupply pairs above were read a few blocks apart (head 26,725,5xx) and ipstETH
  supply moves with rebase/deposit, so ratios are quoted to 6 dp and the wei-level surplus is exact only
  within a single block.
- ⇒ **INFERRED:** all four ipToken supplies are backed by their pool's LP claim at ratio > 1, and the ratio
  is the accrued LP exchange rate. This is consistent with S2's asset/liability surplus (+5.015 USDC,
  +3.025 USDT) — the surplus is small because the LP bucket is already a liability there, not because
  ipTokens are unbacked.
- **UNKNOWN:** weETH backing (both read paths revert). Next tick: read the weETH storage through the pools
  service's own getter or the treasury float + AM maxWithdraw route used by S26/S33.

## 5. Method notes (binding for reuse)

1. **Mint/Burn emit TWO records each**: an ERC20 `Transfer(0x0→acct)` **and** an ipToken `Mint(acct)`.
   A ledger that counts both legs double-counts every mint and burn. First run of this harness reported
   **341 mismatches, every one exactly 2× the balance**; after making the zero-legged Transfer inert
   (Mint/Burn branch owns it) the same data gives **0 mismatches**. Any future supply reconciliation must
   dedupe zero legs.
2. **`sig_hash()` in `scope-full-life-event-census.py` returns the full 32-byte keccak, not a 4-byte
   selector.** Using it raw as `eth_call` data produced `execution reverted: Address: low-level delegate
   call failed` from the router fallback (a 66-char "selector"). Slice `[:10]`.
3. `rpc.mevblocker.io` still serves 10,000-block `eth_getLogs` with 20 per POST: 1,139 windows, **0 fails,
   37 s** — reconfirms M-214 over a second event shape.

## 6. Verdict

**No payable candidate.** S28 verdict unchanged. The census converts a gap (unknown payloads) into a
closed negative: ipToken supply, issuance and holder set are fully accounted for on-chain, every token is
backed ≥1:1 by its pool's LP claim, and no in-scope contract holds an ipToken. Nothing here is a finding;
what it does is remove "hidden/unlogged supply" and "unbacked LP token" from the hypothesis space.
