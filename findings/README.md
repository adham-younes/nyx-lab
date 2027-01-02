# Findings index — NYX engagement (branch `nyx/engage-state`)

## IPOR / Immunefi (12 in-scope contracts) — verdict S28: NO PAYABLE

- `S10-ETH-REFUND.md` — S10 — s2l_eth_refund: payable ETH provide path, refund / stranding / residual sweep
- `S10-STETH-DEPOSIT-SWEEP.md` — S10 — stETH ETH/WETH deposits credit the router's whole stETH balance to the caller (Low, PoC verified)
- `S11-IPTOKEN-TREASURY-SURFACE.md` — S11 — IpToken static review + treasury write-surface sweep (M-018, M-019)
- `S12-LEGACY-STATIC.md` — S12 — Legacy build static review (USDC/USDT treasury + storage) + weETH storage (M-020, M-021)
- `S13-ROUTER-STATIC.md` — S13 — IporProtocolRouter static review (M-022, M-023, M-024)
- `S14-WEETH-INPUT-PATHS.md` — S14 — weETH provide input paths (M-025), fresh 4-pool pin (M-026), fork-account method rule (M-027)
- `S15-STETH-ROUNDTRIP.md` — S15 — stETH pool provide/redeem round-trip (s2r), rebalance-threshold behaviour, and the vault-fee drift trap (M-028)
- `S16-STETH-ETH-WETH-PATHS.md` — S16 — stETH pool ETH and WETH provide paths: whole-balance credit, whole-balance refund, value-equivalence (s2s)
- `S16b-REBALANCE-BYPASS.md` — S16b — the stETH ETH/WETH provide paths BYPASS the auto-rebalance (M-035), plus an independent replication of S16
- `S17-LEGACY-REDEEM.md` — S17 — LEGACY LP EXIT (USDC / USDT) — first live redemption, and a full-holder drain
- `S18-ROUTER-LOCK-RELEASE.md` — S18 — ROUTER SHARED-LOCK RELEASE (M-022b) — reachable, no state advantage
- `S19-BATCH-MSGVALUE.md` — S19 — `batchExecutor` msg.value accounting (s2v) — value-bounded; the batch refund IS a second lock-release point
- `S2-FINDINGS.md` — S2 — FINDINGS / MEASUREMENTS (IPOR, Immunefi)
- `S20-TRUST-GRAPH.md` — S20 — TRUST GRAPH (static + live wiring census) — 2026-12-25
- `S21-IPOR304-CAP.md` — S21 — IPOR_304 / liquidity-cap provenance (+ a legacy-route anomaly) — 2026-12-25
- `S22-LEGACY-ROUTE-RECONCILE.md` — S22 — legacy-route reconcile: M-060 was a calldata bug (M-062..M-065) — 2026-12-25
- `S23-SWAP-SIGNATURE-BINDING.md` — S23 — SWAP SIGNATURE BINDING (static + live census) — 2026-12-25
- `S24-POOLS-SERVICE-STATIC.md` — S24 — legacy pools service, read end-to-end (provide/redeem accounting) — NO FINDING
- `S25-STETH-POOLS-SERVICE-STATIC.md` — S25 — stETH pools service read end-to-end + MEASURED EXIT WALL on its AM vault — CANDIDATE (DoS-shaped, not yet payable)
- `S26-EXIT-WALL.md` — S26 — stETH AM vault: exit wall is real, root cause is the third-party vault ⇒ NOT PAYABLE
- `S27-SCOPE-REAUDIT.md` — S27 — scope re-audit: the 13th entry is a meta designation; the 12th contract (ipUSDT) was unmeasured and is now measured
- `S28-ENGAGEMENT-SUMMARY.md` — S28 — ENGAGEMENT SUMMARY (IPOR, Immunefi) — verdict: NO PAYABLE CANDIDATE
- `S29-IMPL-SLOTS-AND-PIN.md` — S29 — upgrade watch (8/8 impl slots SAME) + four-pool pin @26,708,272 — no candidate
- `S30-TICK-UPGRADE-WATCH-AND-WALL-REPIN.md` — S30 — upgrade watch + ipToken code-hash baseline + four-pool pin (5th) + stETH wall re-measured; NEW: the vault window is a fixed 0.114% of NAV (refills, not draining) — no candidate
- `S3-LP-ROUNDTRIP.md` — S3 — LP provide/redeem round-trip on the weETH pool (fork, local anvil, no mainnet tx)
- `S4-LP-CAPS.md` — S4 — LP deposit reachability across pools (fork, local anvil, read+local tx only)
- `S5-FREEZE-MECHANISM.md` — S5 — `getLiquidityPoolBalance()` freeze condition: mechanism confirmed in source, reachability NOT established
- `S63-LEGACY-ROUNDING-BOOK.md` — S63 — legacy 6-decimal rounding/fee book measured on a fork (M-199..M-201): debit == payout, delta < 5e11 wad/redeem, fee cancelled below ~100 units, NOT PAYABLE
- `S65-APPROVAL-SURFACE.md` — S65 — approval surface of the scope (M-204..M-206, pin 26,725,120): the only live allowances an in-scope contract grants are the four treasury->router MAX entries; zero to both AM vaults, zero to wrap/swap spenders; class CLOSED, NOT PAYABLE. Also records the RPC capability regression (deep eth_getLogs now 403 everywhere)
- `S64-WATCH-TICK-26719752.md` — S64 — standing watch at pin 26,719,752 + freeze-margin re-measure (M-202/M-203): all dimensions SAME/negative, freeze margin 96.5893%, reachability REFUTED — no candidate
- `S6-LEGACY-POOLS.md` — S6 — Legacy USDC/USDT pools: 6-decimal path, deposit ceiling, and where the freeze class does NOT apply
- `S7-DEPLOYED-ABI-AND-PAUSES.md` — S7 — Deployed router ABI resolved + pause map (block 26,703,1xx, fork, read-only)
- `S7-ORACLE-RATE.md` — S7 — Oracle update permission + ipToken exchange-rate source
- `S8-SWAP-OPEN-IS-SIGNER-GATED.md` — S8 — Swap opening is closed to every third party (pause + off-chain signer). End of the swap surface.
- `S9-REBALANCE-ORDERING.md` — S9 — s2k_rebalance_ordering: treasury↔AM rebalance path, third-party exit DoS
- `S9-STETH-LP-ROUNDTRIP.md` — S9 — stETH LP round-trip measured on fork: −0.505%, no value leak

- `S71-IPTOKEN-SIGNATURE-AND-SUPPLY-AUDIT.md` — S71 — ipToken signature surface (EMPTY: no permit/EIP-712 on any of the 4 tokens) + ipstETH supply audit (totalSupply == slot-4 storage == event ledger; the 2,915-wei "gap" was a float display artifact, S68 table corrected) + four-lane half-up lens and full-supply exit gap at one block (trigger 3 not violated) — no candidate
- `S73-EXIT-GAP-SWEEP.md` — S73 — multi-pin exit-gap sweep (20 pins / 20 days, 0 trigger-3 violations in 60 lane-trials; rate==half_up 80/80; weETH zero-flow >=136,800 blocks) + watch at 26,725,904 + the S72-pin-above-head anomaly — no candidate
- `S78-PRE-ERA-CLOSE-WRITE-TEST.md` — S78 — close-write rule tested OUT OF SAMPLE (13 closes, identity-band labels; 3 tight / 10 stale; every simple rule refuted) + close census extended (8 closes in 23.88M-24.4M, ZERO in 24.9M-head = dormant 1,879,131 blocks) + payability re-bounded at 489 ppm vs 5,000 ppm fee — no candidate, post-window read-only
- `S79-BOOK-WRITE-RULE.md` — S79 — the close-write rule **found**: `N` is re-derived exactly when the stETH open-swap book empties (7/7 close events, 10/10 state pins, 14-order separation); corrects the pool-contaminated 13-close sample (7 stETH + 6 USDC/USDT closes) and resolves S78/M-272.1 as a wrong-target call (the book getter lives on the AmmStorage, not the treasury) — no candidate, post-window read-only
- `S92-VAULT-FLOW-HISTORY-AND-SHARED-IDLE.md` — S92 — the stETH exit wall is a **shared, third-party-drained buffer**, measured (M-327..M-330): 7-day flow history (17 events, 13 dust, 2 real cycles, net −0.0078 stETH ⇒ M-313's "1 cycle/24h" is the *event* cadence, not the refill cadence); a third-party shareholder's `redeem()` dropped the vault's idle byte-exactly and moved the wall 7.5011 % → 7.4502 %; treasury holds 1.589 % of shares but can withdraw 101.1 % of idle; the accepted bound now exceeds the vault's own stETH balance by 0.0247 stETH ⇒ M-319 gap is a real external liquidity source — no candidate, S28 verdict unchanged
- `S107-FEE-BUCKET-CLAIM.md` — S107 — the protocol fee buckets are role-gated and `booked != claimable` (M-387..M-390): claim path `AmmGovernanceServiceBaseV1.transferToTreasury/…CharlieTreasury` (BOOK via `updateStorageWhenTransferTo*Internal` IPOR_326/322/006, then CASH via `safeTransferFrom`, no AM leg), one manager `0xb7be8279…3459` for both roles on all four assets; stETH is CASH-bound at `float+1` wei (Lido share floor, BALANCE_EXCEEDED at float+2) against a 1.071770259 stETH book = 3.529329 % of LP (cover 0.0239x); legacy is BOOK-bound with a half-up `unit*1e12+5e11-1` boundary (USDC 3.909x cover, USDT 0.839x); weETH books nothing — no payable candidate, post-window read-only

- `S120-REBASE-CADENCE-IS-TIME-DRIVEN.md` — S120 — the rebase cadence is **TIME-driven** and the armed falsifier's due "block" is a **WINDOW** (M-424: `TokenRebased.timeElapsed == 86,400` in 8/8 events over 7 intervals while the block interval spans 7,141..7,152 and wall-clock spacing spans 86,340..86,472 s, 6/8 at `12:21:59Z`, mean 12.08947 s/block; M-425: due window `[26,750,228, 26,750,239]` = `2026-12-31T12:21:00Z..12:23:11Z`, mode 26,750,233 — a flat read inside the window with zero `TokenRebased` is `FLAT_CONSISTENT`, never "late"/"falsified"; M-426: the log census is **complete** — the rate chain is continuous across all 8 events to ≤1.6e-23, decoded pairs reproduce S117/M-419 and S118/M-421 exactly, realised 7-day accrual 0.0436454577 % = 2.275799 %/yr (last interval 2.3081 %/yr) inside M-421's pre-registered [2.0,3.5] band; M-427 out-of-scope: the event's pre/post totals are lower in **both** legs while the rate rises, so it is not a reward accrual) — alarms green, no payable candidate, post-window read-only
- `S118-REBASE-FALSIFIER-FROZEN-AND-ARMED.md` — S118 — the S117 §2 rebase prediction is **frozen and armed** (M-420: pre-state + block hash + exact integer rule in `findings/harness/steth-rebase-prereg.json`, harness `steth-rebase-prereg.py` with four verdicts, `record`/`check`), its CONFIRMED branch **back-tested** on the 26,743,087 rebase from a fresh pin pair (M-421: idle +142,370,829,613,899 wei-exact, APR 2.3081 %/yr inside the pre-registered band; the `X_obs` spread +1,559,041,808,010 is the `1/(1−fee)` gross-up, rule 100), and the actor that moved `idle` at 26,744,468 **closed at the identity level** (M-422: `0x586d0bce..` 8,551 B, dispatches `0x244b0f6a`, holds 0 shares/0 stETH/0 soETH; caller is a 0-byte EOA ⇒ third-party pass-through redemption) — alarms green, no payable candidate, post-window read-only
- `S158-ARMED-FALSIFIER-CONFIRMED-AT-ITS-OWN-EVENT.md` — S158 — the **armed S118/M-420 prereg is CONFIRMED at its own event, to the wei** (M-576: `TokenRebased` at 26,750,230, rate +0.006940355 % = 2.5332 %/yr inside the frozen band, `idle` step +154,490,290,265,501 == the model step on the FROZEN share count, residual 0; due mode 26,750,233, inside the M-430 window) + **why it sat unadjudicated for 13 ticks** (M-577: one deposit at 26,750,248 added 1.246 % of vault shares 18 blocks after the rebase, so the only valid check window is [26,750,231, 26,750,247]; `FLOW_OR_BROKEN` on a past due event is a date-the-flow instruction, never a "not yet") + the same law at 26,757,377 and the identity at head (M-578) — rules 191-192 — no candidate, post-window read-only

## Zest V2 (Stacks/Clarity) — pivot track

- `Z1-ZEST-v2-FIRSTPASS.md` — first pass, clarinet check, panic surface, 3 ranked hypotheses
- `Z2-ZEST-v2-CANDIDATES.md` — candidates C1/C2/C3
- `Z3-ZEST-VERIFICATION.md` — C2 confirmed (clarinet), C1/C3 dismissed by egroup validation
- `Z4-ZEST-STATE-OPS-DAO.md` — strategy vault state/ops/token + DAO auth model verified (E4–E6 Info)
- `Z5-ZEST-C2-PROTOCOL-POC.md` — **C2 PoC on the real market contract**, all three liquidation entries
- `Z6-ZEST-COVERAGE-CLOSURE.md` — six vaults proven one codebase; `v0-5-data` has zero public functions
- `Z7-ZEST-DYNAMIC-INVARIANCE.md` — supply/redeem round-trip creates no wei (path untested by the team)

## Status
No payable finding on either target. Live-deployment confirmation and any new target require an
operator decision (grant renewal / scope expansion). Automation continuity measured in `docs/RENEWAL.md`.
