# S105 — M-317's block-level cadence is REFUTED, the vault idle reconciles exactly in SHARES (not tokens), and the M-329b "buffer" is the vault's own wstETH lent to Aave (M-379, M-380, M-381)

Tick `s78`, 2026-12-30T02:2xZ (sandbox clock). Stage `post_window_readonly` (grant `G-5c3e21e6a836`
expired 2026-12-25T04:45Z).
**Read-only: `eth_call` / `eth_getLogs` (100-block chunks) / `debug_traceTransaction` (callTracer) / `eth_getCode`. No transaction, no fork, no gate.**
Head during the tick: 26,740,110 (RPC `https://eth.drpc.org`, `debug_traceTransaction` supported there).
Raw: `findings/snapshots/s78-20261230T0222Z/{vault-idle-flow-26733168-head.raw, rebase-identity.raw,
trace-31steth-cycle.raw, wsteth-sources.raw}` + `findings/snapshots/watch-s78-20261230T0221Z/`.

Per-tick watch (one command):

```
WATCH 0x198058b | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH coverage=1.035293x rate=1.163513638202966844 | weETH 1.000000x | USDC surplus=708.639481 | USDT surge=898.585890
```

Coverage byte-identical to s65–s77. Per-tick fee read (`fee-update-watch.py`): `getWithdrawFee()` =
**10,831,954,427,582,520** unchanged at 26,740,106, `idle` bit-identical 2,251,443,348,425,784,830,
`bound` unchanged 2,276,097,937,558,129,049 ⇒ no re-bisect. (`pycryptodome` installed first.)

---

## M-379 (OBSERVED → REFUTED) — M-317's predicted refill pair never happened; the real cycle is a 31 stETH
## deposit-then-reallocate, 1,475 blocks earlier

The window M-317 could not decide (`[26,733,168 … 26,740,110]`, 6,942 blocks, 2,527 stETH `Transfer`
logs) is now fully in the past, so its prediction is decidable by one scan
(`python3 findings/harness/steth-vault-idle-flow.py --from 26733168 --events`, `--from/--to/--events`
added this tick; chunking reduced to 100 blocks because drpc rejects `getLogs` ranges over 100).

Every vault-involving stETH transfer in the window (OBSERVED, complete):

| block | dir | stETH | counterparty | note |
|---|---|---|---|---|
| 26,733,439 | out | 0.015284522422841016 | `0xc1032101…8f419ef2` | S92/M-328 third-party `redeem` |
| 26,734,869 | in | 0.0001 | EOA `0xc513fb4b…` | dust |
| 26,734,908 | in | 0.000000000000000001 | EOA `0xc513fb4b…` | 1 wei |
| **26,735,679** | **in** | **8.338748889951197896 + 22.748567802843115970** (one tx, two logs) | `0x677251190c0cccc6e7e71c385b3ea660dfd89c00` | **31.0874 stETH deposit** |
| **26,735,710** | **out** | **31.072308554831352012** | wstETH `0x7f39c581…` | **operator reallocation** |
| 26,735,961 | out | 0.000934182649592583 | wstETH `0x7f39c581…` | dust rebalance |

- **OBSERVED:** **no transfer at 26,737,154 or 26,737,204** — M-317's predicted pair. The refutation
  branch (a) ("any vault transfer inside the predicted interval") is therefore not merely triggered, the
  whole prediction is falsified: the last event before the prediction is 1,475 blocks earlier and the
  next one after it does not exist inside the scan window.
- **OBSERVED:** M-330's *revised* model ("the next vault transfer is more likely by ≈26,735,800 ± 1
  median gap (2,334 blocks) than at 26,737,154") is **confirmed to 121 blocks**: the actual cycle is
  26,735,679 (in) / 26,735,710 (out).
- **OBSERVED (M-330 second clause REFUTED):** M-330 also predicted the next event is "more likely to be
  a sub-0.005 stETH wrap than a 1 stETH cycle". The observed event is the **largest single vault flow on
  record in this engagement** (31.0874 stETH in one transaction), so amount-size was *not* predictable
  from the 7-day dust-weighted base either.
- **INFERRED:** the vault's stETH idle is **not** driven by a refill cadence at all; it is driven by
  (i) third-party deposits and redemptions against the Fusion vault and (ii) the operator moving the
  vault in/out of lending markets. Any block-cadence model (M-313's 24 h, M-317's 7,200-block pair) is
  the wrong object — the drivers are external actions, not a schedule.
- No payability change: still liveness on IPOR LPs (S28 §4), third-party-triggerable (M-328).

## M-380 (OBSERVED, wei-exact) — the vault idle reconciles in SHARES; the token-amount residual is the Lido rebase, and the `explained by net flow: False` flag is a measurement artefact

The flow scan reports `idle delta -961,393,804,893,015 ≠ net flow -1,110,567,109,471,744` and therefore
prints `explained by net flow: False`. That is **not** a missing vault transfer:

- **OBSERVED:** stETH `tokensPerShare` moved in the window: `1.253211727983050139` (26,733,168) →
  `1.253294732769912434` (26,740,110). The vault's idle is a **rebasing** balance, so a token-level
  delta mixes flows with the oracle report.
- **OBSERVED (share identity, exact):** vault shares at 26,733,168 = `1,797,305,827,847,424,870`;
  at 26,740,110 = `1,796,419,700,456,140,441`. Summing each of the 7 logged transfers as its **own**
  share-equivalent at its **own** block gives a share delta of `-886,127,391,283,148` vs the observed
  `-886,127,391,284,429` ⇒ **residual 1,281 shares of 1.796e18 (7.1e-16 relative)**, i.e. per-transfer
  floor rounding and nothing else.
- **OBSERVED (value identity at the window end):** `getPooledEthByShares(shares_frm + flow_shares)` =
  `2,251,443,348,425,786,434` vs observed idle `2,251,443,348,425,784,828` ⇒ **residual −1,606 wei of
  2.2514e18 (7.1e-16)**.
- **INFERRED:** `idle_delta − net_transfer_amount = +149,173,304,578,729 wei` is the Lido rebase over
  6,942 blocks, and a whole-window rebase applied to the *starting* share count
  (`getPooledEthByShares(shares_frm) @to − idle_frm = +149,184,987,166,902`) reproduces it to 1.17e10 wei;
  the remainder exists only because each flow must be priced at its own block, which the share-level test
  removes entirely.
- **METHOD RULE (new, binding):** never reconcile a stETH position with token amounts. Reconcile
  **shares** (`getSharesByPooledEth`), pricing every flow at its own block. Transfer logs that look like
  they "don't add up" to a rebasing balance are the normal case, not a finding. Same family as M-028
  (never value the AM leg with `balanceOf`) and M-027 (never attribute ETH deltas to the router).

## M-381 (OBSERVED + INFERRED) — M-329b's "vault-internal buffer contract" is REFUTED: the source is the vault's own wstETH lent to Aave v3

M-329b left the gap "`withdraw` pays 0.0247 stETH more than the vault's stETH balance" as a HYPOTHESIS
("fronted by a vault-internal buffer/fee contract; the recurring counterparties `0x67725119…`,
`0x399502b8…`, `0xf9039d4f…` are the shape of one"). Both halves of that hypothesis are now measured:

- **OBSERVED (the vault's stETH-equivalent is mostly NOT stETH):** at head 26,740,116 —
  `stETH.balanceOf(vault)` = `2,251,443,348,425,784,830` (2.2514 stETH),
  `aEthWstETH.balanceOf(vault)` = `7,520.431310458992811618` wstETH
  (`0x0B925eD163218f6662a35e0f0371Ac234f9E9371`, `UNDERLYING_ASSET_ADDRESS()` = wstETH) =
  **9,425.316949556186955306 stETH-equivalent** via `wstETH.getStETHByWstETH`.
  `maxWithdraw(treasury)` = `31.413682922354073668` stETH, i.e. **29.1622 stETH above the vault's stETH
  balance** — the M-329b relation, re-measured live and *larger* than at the s69 pin. `wstETH.unwrap` is
  1:1 and instant, and the aWstETH position alone covers the excess by a factor of ~320.
- **OBSERVED (what `0x67725119` actually is):** `debug_traceTransaction` of the 31.0874 stETH inflow
  (`0x80fd9e72…6010`) shows Safe `0xf6a9bd8f…` → Safe `0xff51a589…` (`execTransaction` `0x6a761202`) →
  MultiSendCallOnly `0xa83c336b…` (`0x8d80ff0a`) → `0x67725119.bbb12b54{value: 22.748567802843113636}`
  → **`stETH.submit(address)` `0xa1903eab`** → `stETH.approve` → `vault.asset()` `0x38d52e0f` →
  `stETH.balanceOf(vault)` → **`vault.deposit(uint256,address)` `0x6e553f65`**. So `0x67725119` is an
  ETH→stETH→vault **deposit zap**, i.e. an **inflow** source of new capital, not a backstop that
  front-pays withdrawals.
- **OBSERVED (the outflow is an operator reallocation):** tx `0xd74999f5…7b97` (block 26,735,710) is
  `0x6d3be3f8…` → `vault.baae8abf` → `0x8a787974.a59f3e0c` (stETH `approve` + `wstETH.wrap`
  `0xea598cb0`) → `0x4a6e3f73.edc3c229` → PlasmaVault `0xbbbbbbbb…ffcb`; the trace then queries
  Aave v3 (`0x87870bca…`), Spark (`0xc13e21b6…`), Morpho (`0xbbbbbbbb…`) and the wstETH ATokens
  (`0x0B925eD1…`, `0xB85b2bFe…`) before supplying. The 31.07 stETH left the vault **as wstETH, into
  lending markets**.
- **INFERRED:** the "bound > held stETH" gap needs no hidden buffer. The vault's liquid stETH-equivalent
  is a *portfolio* (idle stETH + wstETH lent to Aave/Spark/Morpho, unwrappable 1:1), and Fusion's
  `withdraw` unwinds that portfolio — which is exactly why M-329's `eth_call` succeeded for an amount
  larger than `balanceOf(vault)`. **M-329b's HYPOTHESIS is refuted as stated**; M-319's identity is
  replaced by the measured portfolio composition above (still not decidable to the wei without the
  Fusion source, and still out of scope).
- Non-payable either way: the withdrawn amount is fair value to the share owner; nothing in this tick
  moves a third party's claim.

---

## Verdict

**OBSERVED:** no payable candidate this tick; S28's NOT PAYABLE verdict is unchanged and no finding
candidate is opened. Value delivered: one open HYPOTHESIS (M-317, carried since s63) is **closed as
refuted** with a complete event census; one class of measurement error (token-level reconciliation of a
rebasing position) is **named and made impossible** by a share-level identity exact to 7e-16; and the
oldest unexplained gap in the engagement's exit analysis (M-319/M-329b) now has a **named, measured
source** in the vault's own portfolio.
