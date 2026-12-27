# S58 — Legacy ipToken ledger, INDEPENDENT CROSS-CHECK of S57 (M-187)

Tick: 2026-12-27T04:0xZ · stage `post_window_readonly` · **read-only throughout** (`eth_getCode`,
`eth_getBlockByNumber`, `eth_getStorageAt`, `eth_getLogs`, `eth_call`). No fork, no transaction, no gate op,
no wrapper. Grant `G-5c3e21e6a836` documented expiry 2026-12-25T04:45Z elapsed; this tick is covered by the
WINDOW RULE (read-only continues, execution does not).

> **Concurrent-tick note.** While this tick was running, a parallel tick published
> `findings/S57-LEGACY-IPTOKEN-MINTBURN-LEDGER.md` (commit 7fcb703, pin 26,719,054) with the same conclusion
> reached through a *different* harness (`ledger-reconcile.py`, windows anchored at block 15,000,000, 1,172
> windows, 7 pins). This file is the independent re-derivation at pin 26,719,188 with
> `iptoken-mintburn-ledger.py` (windows anchored at each token's own deploy block, 1,138 windows, 12 pins).
> **Every number that both runs produced agrees exactly** — see §6. Where the two files differ, they differ
> only in grid anchoring, pin choice and pin count.

## 0. Test (same definition as S56/S57)

```
Σ mint(value) − Σ burn(value) over [deploy_block, pin]  ==  totalSupply(pin)
```

Mints = `Transfer(0x0 -> X)` emitted by the token itself, burns = `Transfer(X -> 0x0)`, holder-to-holder
moves cancel. Any deviation = a supply change with no event (storage write / rebase / `_mint` bypass). Only
valid because the token is **non-upgradeable** — proven below, not assumed.

Harness: `findings/harness/iptoken-mintburn-ledger.py`
`deploy` (binary search of first block with code) · `ledger` (resumable, 20 `eth_getLogs` per JSON-RPC batch)
· `verify` (**new this tick**: per-pin, straddle-aware — see §5).

## 0. Test (unchanged from S56)

```
Σ mint(value) − Σ burn(value) over [deploy_block, pin]  ==  totalSupply(pin)
```

Mints = `Transfer(0x0 -> X)` emitted by the token itself, burns = `Transfer(X -> 0x0)`, holder-to-holder
moves cancel. Any deviation = a supply change that has no event (storage write / rebase / `_mint` bypass).
Only valid because the token is **non-upgradeable** — proven below, not assumed.

Harness: `findings/harness/iptoken-mintburn-ledger.py`
`deploy` (binary search of first block with code) · `ledger` (resumable, 20 `eth_getLogs` per JSON-RPC batch)
· `verify` (**new this tick**: per-pin, straddle-aware — see §5).

## 1. Deployment pins (OBSERVED)

```
python3 findings/harness/iptoken-mintburn-ledger.py deploy 0x7c0e72f431FD69560D951e4C04A4de3657621a88 9000000 16000000
-> {"first_block": 15346526, "code_size": 4412, "timestamp": 1660573649,
    "block_hash": "0x3ae6b7e118f47eee18947e7b9ac7e17987aa5b5bab463740bbbd3ca6f475388b", "prev_block_code": 0}

python3 findings/harness/iptoken-mintburn-ledger.py deploy 0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6 9000000 16000000
-> {"first_block": 15346522, "code_size": 4412, "timestamp": 1660573596,
    "block_hash": "0x4e2cbd1e6e7d05d14a41b605b3eec346671e9a889e24bfb727e348ac6afe2e4f", "prev_block_code": 0}
```

- OBSERVED: ipUSDC first code at **15,346,526** (2022-08-15T16:47:29Z), ipUSDT at **15,346,522**
  (2022-08-15T16:46:36Z); 4,412 B runtime each, `code_size(deploy−1)=0` on both.
- **CORRECTION to `brief.txt`**: the legacy pair was described as "~2023-04 era, ~970 windows each". Measured:
  they are **Aug 2022** tokens (v1 era, 53 s apart), i.e. ~2.5 M blocks older than ipstETH (18.31 M) and
  ~4 M older than ipweETH (19.34 M); each life is **1,138** windows, not ~970.
- OBSERVED non-upgradeability (`findings/snapshots/ledger-legacy-20261227T0400Z/nonupgradeable.txt`):
  EIP-1967 impl slot `0x3608…2bbc` and admin slot `0xb531…6103` both **zero** at pin 26,719,188 on both
  tokens, and `eth_getCode` is **byte-identical** at block 18,000,000 and at head (4,412 B,
  sha256 068d71f8… for ipUSDC, ee22a7c2… for ipUSDT). ⇒ no proxy, no code swap over the measured life; the
  ledger identity below therefore covers the whole supply history.

## 2. Full-life log census (OBSERVED)

```
python3 findings/harness/iptoken-mintburn-ledger.py ledger 0x7c0e72f431FD69560D951e4C04A4de3657621a88 15346526 26719188 \
        findings/snapshots/ledger-legacy-20261227T0400Z/ipusdc.jsonl 20
python3 findings/harness/iptoken-mintburn-ledger.py ledger 0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6 15346522 26719188 \
        findings/snapshots/ledger-legacy-20261227T0400Z/ipusdt.jsonl 20
```

| token | windows | errors | logs | mints | burns | moves | uniq tx | first log | last log |
|---|---|---|---|---|---|---|---|---|---|
| ipUSDC | 1,138 (11,372,663 blk) | **0** | 4,190 | 1,417 | 1,227 | 1,546 | 4,173 | 15,352,447 | 26,625,218 |
| ipUSDT | 1,138 (11,372,667 blk) | **0** | 2,516 | 676 | 680 | 1,160 | 2,499 | 15,352,412 | 26,625,218 |

## 3. Reconciliation (OBSERVED) — both close to 0 wei

```
ipUSDC Σmint 25,153,384,868,341,598,276,906,305 − Σburn 25,083,188,388,237,686,001,439,267
      = 70,196,480,103,912,275,467,038   == totalSupply(26,719,188) 70,196,480,103,912,275,467,038
ipUSDT Σmint 25,421,769,991,501,473,673,590,589 − Σburn 25,408,930,354,330,697,384,330,605
      = 12,839,637,170,776,289,259,984   == totalSupply(26,719,188) 12,839,637,170,776,289,259,984
```

M-184 / M-185: **residual 0 wei on both**, 4,190 and 2,516 logs respectively, 0 error windows.

## 4. Per-pin cross-check (OBSERVED) — 12/12 exact on each token

```
python3 findings/harness/iptoken-mintburn-ledger.py verify <token> <jsonl> \
        16000000 17000000 18000000 19000000 20000000 21000000 22000000 23000000 24000000 25000000 26000000 26719188
-> VERIFY pins=12 exact=12 mismatch=0     (ipUSDC, findings/…/ipusdc-verify.txt)
-> VERIFY pins=12 exact=12 mismatch=0     (ipUSDT, findings/…/ipusdt-verify.txt)
```

Because each pin compares a *partial-life* net against an archive `totalSupply`, this is a stronger test than
the head-only identity: it proves there is no compensating error that cancels between an early phantom mint
and a late phantom burn. Pins: 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26 M and head.

## 5. METHOD TRAP found and fixed this tick (binding)

The first `verify` run reported **3 mismatches** (16 M `+97,179,320,545,427,219,730`,
17 M `−577,143,196,872,314,044,309`, 26 M `−97,173,183,518,475,407,794`) on ipUSDC. **Not a chain fact.**
Cause: windows are 10,000 blocks wide anchored at the deploy block, so a round-number pin falls *inside* a
window; summing only windows with `to <= pin` drops the straddling window's net and fabricates a deviation
of that window's size. Fix: filter the straddling window's events by `blk <= pin` (`verify` now does this).
After the fix all 12 pins are 0 wei on both tokens. **Rule: never aggregate whole windows against an
unaligned pin; either align pins to window ends or filter events by block number.** The near-symmetry of the
two phantom values (+97.179e18 early, −97.173e18 late) is exactly the straddle being counted once on each
side — a useful smell test for this artifact.

## 6. Two observations from the census

- OBSERVED: on **both** tokens the last mint/burn/move event is in block **26,625,218** — the same block as
  M-180's single Balancer V3 proportional-exit tx (four Transfer logs). Since then (~94 k blocks) the legacy
  ipTokens have emitted **no** supply events and no moves, consistent with M-012 (legacy pools closed to new
  LP capital) and with the tokens being frozen.
- OBSERVED: mint and burn counts are near-balanced over life (ipUSDC 1,417/1,227; ipUSDT 676/680), i.e. the
  legacy life is deposit/withdraw churn against a shrinking LP, not a rebase or a supply-elastic design.

## 6. Cross-validation against the concurrent S57 run (OBSERVED)

| quantity | this run (S58, pin 26,719,188) | S57 run (pin 26,719,054) | agree |
|---|---|---|---|
| ipUSDC events | 4,190 (1,417 / 1,227 / 1,546) | 4,190 (1,417 / 1,227 / 1,546) | yes |
| ipUSDC Σmint | 25,153,384,868,341,598,276,906,305 | 25,153,384,868,341,598,276,906,305 | yes |
| ipUSDC Σburn | 25,083,188,388,237,686,001,439,267 | 25,083,188,388,237,686,001,439,267 | yes |
| ipUSDC net == supply | 70,196,480,103,912,275,467,038 | 70,196,480,103,912,275,467,038 | yes |
| ipUSDT events | 2,516 (676 / 680 / 1,160) | 2,516 (676 / 680 / 1,160) | yes |
| ipUSDT Σmint | 25,421,769,991,501,473,673,590,589 | 25,421,769,991,501,473,673,590,589 | yes |
| ipUSDT Σburn | 25,408,930,354,330,697,384,330,605 | 25,408,930,354,330,697,384,330,605 | yes |
| ipUSDT net == supply | 12,839,637,170,776,289,259,984 | 12,839,637,170,776,289,259,984 | yes |

Two independent window grids (deploy-anchored 1,138 windows vs round-anchored 1,172 windows) produced
**identical log counts and identical wei sums** for both tokens. That rules out a grid-dependent artifact and
a harness bug in either run; combined the two runs check **19 distinct pins** (12 here + 7 there, overlapping).

Note the S57 grid starts at a multiple of 10,000, so its round-number pins land exactly on window boundaries
and it never hits the straddle trap of §5; this run's deploy-anchored grid does, which is how the trap was
found and fixed rather than inherited.

## 7. Verdict

- **Mint/burn-accounting class CLOSED (measured, negative) on 4/4 in-scope ipTokens** (ipstETH M-182,
  ipweETH M-183, ipUSDC M-184, ipUSDT M-185, class closure M-186; cross-check M-187 = this file). No hidden mint, no rebase, no event-less supply change on any
  of them; all four are non-upgradeable or code-stable over the measured life.
- No finding. The "unbacked / phantom supply" class is exhausted for the ipToken layer. Remaining surface is
  unchanged and already decomposed: AMM/vault accounting (M-158/M-171/M-174/M-175), fee book (M-…/S44/S47),
  swap signing (S23/S8), exit wall (S26). No payable candidate.

Reproduce from clean state: the three commands in §1, §2, §4 against `rpc.mevblocker.io` only; all raw window
records are in `findings/snapshots/ledger-legacy-20261227T0400Z/*.jsonl`.
