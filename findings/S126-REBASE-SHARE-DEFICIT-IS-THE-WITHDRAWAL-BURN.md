# S126 — the TokenRebased share deficit is the withdrawal-queue burn of the same transaction, measured 29/29 (the last open UNKNOWN is closed to the wei)

tick s99 · 2026-12-31T03:2xZ (sandbox clock) · post-window **READ-ONLY** · pins 26,747,555 /
26,747,559 / 26,747,569 · report events 26,542,404 .. 26,743,087 (29 reports) · no transaction,
no fork, no gate call

raw
- `findings/snapshots/s99-20261231T0322Z/share-deficit-one.txt` (§1, harness `rebase-share-deficit-decode.py one`)
- `findings/snapshots/s99-20261231T0322Z/share-deficit-scan.txt` (§2, `... scan 26540000 26748000 9000`)
- `findings/snapshots/s99-20261231T0322Z/{second-clock,watch,param,fee,fee-edge,per-lane,prereg-check,freeze-check}.txt` (§4)
- full-log decode of the report tx (40 logs, each address/topic0/word list) was produced inline in the
  same tick and is reproduced by `one` mode in the order printed there

harness new: `findings/harness/rebase-share-deficit-decode.py [one <block> | scan <lo> <hi> <chunk>]`

## 0. Why this measurement existed

S124 §4 left one UNKNOWN: at the 26,743,087 report, Lido's own `TokenRebased` invariant
`postTotalShares == preTotalShares + sharesMintedAsFees` **fails by −799,106,176,484,444,557,432
shares**. The decode was already validated independently (rate from the log == rate from the treasury
float; `sharesOf_pre × post_pooled // post_shares == float_post` with residual 0 wei), so the event
was real and the *arithmetic* was fine — but a 799-share unaccounted writer is exactly the kind of
thing that would invalidate a rebase model if it turned out to be an extra writer with no event.
The falsifiable question: **is the deficit a leg of the same transaction, and which one?**

## 1. OBSERVED (M-448) — the deficit is the withdrawal-queue finalization burn, and the invariant closes to 0 wei

```bash
RPC=https://eth.drpc.org python3 findings/harness/rebase-share-deficit-decode.py one 26743087
# tx 0x0ddc621a0ce5e62db29dfa44f6ea7e5c317ecc59197b37204ecf8c56d1d206ba, receipt status 0x1, 40 logs
```

| field | value |
|---|---|
| `reportTimestamp` | 1798632011 (2026-12-30T12:00:11Z) |
| `timeElapsed` | 86400 |
| `preTotalShares` | 7,674,867,282,416,807,741,621,202 |
| `preTotalEther` | 9,618,870,739,761,111,775,196,510 |
| `postTotalShares` | 7,674,121,925,939,591,071,486,782 |
| `postTotalEther` | 9,618,544,782,092,353,935,219,237 |
| `sharesMintedAsFees` | 53,749,699,267,417,804,012 |
| **deficit** `post − (pre + fees)` | **−799,106,176,484,444,557,432** |

The two legs that carry that number, both inside the same transaction:

- `WithdrawalsFinalized` from the withdrawal queue `0x889edc2e…f9b1`:
  `from=144298 to=144298 ethLocked=1,000,000,000,000,000,000 sharesToBurn=799,106,176,484,444,557,432 ts=1798633319`
- `SharesBurnt` from stETH: `account=0xe76c52750019b80b43e36df30bf4060eb73f573a
  preRebaseTokenAmount=1,001,469,809,122,263,484,041 postRebaseTokenAmount=1,001,574,154,235,112,738,370
  shares=799,106,176,484,444,557,432`
- and the fee mint, `TransferShares 0x0 → 0x23ed611b…cddf 53,749,699,267,417,804,012` (= `sharesMintedAsFees` exactly)

**`pre + fees − burned − post = 0`** — the invariant does not fail, it has a fourth term, and that
term is emitted by the queue in the same transaction. The share path is
`TransferShares(0x889edc2e… → 0xe76c5275…)` then `SharesBurnt(0xe76c5275…)`: the queue's stETH is
routed to a burner address (`0xe76c…573a`) which burns it, so `totalShares` drops without any
`Transfer` to `0x0` (this is why a naive "sum the ERC20 burns" read returns 0 — the burn is visible
only in `SharesBurnt` / `TransferShares`).

INFERRED (not needed by the arithmetic): `ethLocked` (1,000 ETH) < the ether value of the burned
shares at the pre-rate (799.106 shares × 1.253373985312944416 ≈ 1,001.47 stETH), i.e. the queue had
locked slightly more stETH than the ETH it paid out; the surplus stays in the queue for later
requests. That is consistent with the queue locking stETH at request time and paying a fixed ETH
amount computed then.

## 2. OBSERVED (M-449) — it is a family property, not this event: 29 reports, 29 closes, 0 counterexamples

```bash
RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io \
  python3 findings/harness/rebase-share-deficit-decode.py scan 26540000 26748000 9000
# reports=29 (every 24 h, 26,542,404 .. 26,743,087)
```

`# SUMMARY reports=29 zero_deficit=0 closes_with_SharesBurnt=29 open=0` → **VERDICT FAMILY_EXPLAINED**.
Every one of the 29 reports has a non-zero deficit, and in all 29 the deficit equals
`−Σ SharesBurnt.shares` to the wei (`closes = 0`), i.e. the "unexplained" residual is the burn.

One sub-case worth naming (it is the reason the harness sums `SharesBurnt` and does not trust
`sharesToBurn` alone): at **26,714,493** `queue sharesToBurn = 1,894,437,830,141,761,877,099` while
total `SharesBurnt = 1,907,290,371,354,024,432,676` — the report carried **two** burn legs and the
queue event accounts for only one of them; the invariant closes on the total, not on the queue leg.

## 3. Consequence for the two armed falsifiers — none, and that is the point

`freeze-margin-rebase-step.py` models `float_post == sharesOf(treasury)_pre × post_pooled //
post_shares` reading **on-chain** `post_shares` / `post_pooled` (harness lines 85–86, 134). It never
assumes `post = pre + fees`, so the burn cannot invalidate the frozen prereg. What the burn *does*
mean is that a rebase block is not a pure ratio event: `post_pooled` also loses the finalized
withdrawal ether in the same transaction, which is why `post_pooled` fell 325.96 ETH at 26,743,087
while 1,000 ETH was locked (rewards added the rest). The ratio model is still exact — S123 measured
residual 0 wei at that very event — and this tick supplies the missing writer behind it.

This also retires the sentence in S124 §4 ("the extra share change is not needed by any arithmetic
here and does not affect §2"). It is now *identified*, not merely unneeded.

## 4. Alarm set — every term executed (rule 102), all green

```bash
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s99
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-threshold.py
RPC=https://eth.drpc.org python3 findings/harness/fee-edge-four-pool.py 26747553
RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io CHUNK=9000 python3 findings/harness/lido-oracle-clock.py
```

- `WATCH 0x19822a2 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0
  emerg_not_owner=0`, five sub-scripts `rc=0`, 24 paused / 52 not-paused of 76, `WIRING GREEN`;
  coverage identical to s65..s98 (stETH 1.035286x, weETH 1.000000x, USDC surplus 708.639481 /
  USDT 898.585890).
- `PARAM 0x19822a3 | keys=75 drift=0 new=0`.
- fee `11,011,733,042,269,290` (**11th** identical read), idle `2,225,970,955,420,390,693` unchanged,
  bound `2,250,755,676,068,630,790` ⇒ no re-bisect.
- fee-edge `f* = 929,154,990,066,713,824` wad (**92.915499 %**) vs live `1.101173 %` ⇒ **91.814326 pp**
  below; alarm not tripped (the 2e-6 move vs s98 is the `mw`/idle terms only).
- per-lane at pin 26,747,553, **modes identical to s89..s98**: stETH liquidity-bound
  `X_obs = 2,250,755,676,068,630,790` residual **0**; USDC mw-payable `90,586,596,957`; USDT
  mw-payable `17,204,007,671`; weETH `0/0/0`.
- **armed falsifier 1** `steth-rebase-prereg.py check` @ 26,747,555 → **FLAT_CONSISTENT** (shares
  1,775,983,051,750,197,739 SAME, idle SAME, rate 1.253373985312944416 SAME, fee SAME, identity
  residual 0, `TokenRebased` in window: 0). 12th flat read. Prereg **not** re-recorded (rule 98).
- **armed falsifier 2** `freeze-margin-rebase-step.py check` @ 26,747,559 → **FLAT_CONSISTENT**
  (buckets bit-identical `1,071,770,259,375,914,196`, identity residual 0, no rebase in window).
- **second clock** unchanged: 30 events, `d_report_ts = [86400]`, report time-of-day `12:00:11Z`,
  latency band `[1296, 1380]` s, next `report_ts 1798718411` = 2026-12-31T12:00:11Z, oracle block
  window `[26,750,253, 26,750,261]` **inside** the frozen DUE_WINDOW `[26,750,228, 26,750,277]` →
  OVERLAP YES, 2,659..2,708 blocks from head 26,747,569.
- authority probe not due until s101 (last read s98, green).

## 5. What this is not

Not a vulnerability, not in scope, not payable: the burn is Lido-internal bookkeeping for
withdrawal finalization, and the value it moves never touches an IPOR contract. It is a *model*
result — the rebase term used by the freeze-margin falsifier now has a fully identified fourth term
— and it closes the last UNKNOWN in the freeze/rebase family. **S28 stands; freeze class stays
CLOSED** (S32 + S113 + S123 + S124 + S125 + this).

## 6. Rules added

- **118.** An invariant that fails on a log's own fields is a claim about the *transaction*, not the
  event: decode the transaction's full log set before the word "unexplained" is written, and prefer
  the emitting contract's dedicated event (`SharesBurnt`) over ERC20 `Transfer` legs — a burn routed
  through an intermediary produces **no** `Transfer` to `0x0`.
- **119.** `eth.drpc.org` rejects `eth_getLogs` well below 2,000 blocks (HTTP 400 at both 9,000 and
  2,000), so log scans need `LOG_RPC=https://rpc.mevblocker.io` (9,000-block chunks OK) while
  `eth_call` / receipts stay on `RPC`. A 400 here is a range-limit fact, not an empty result.
