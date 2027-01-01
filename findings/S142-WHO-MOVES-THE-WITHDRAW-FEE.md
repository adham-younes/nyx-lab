# S142 — WHO CAN MOVE THE WITHDRAW FEE, AND HOW OFTEN IT ACTUALLY MOVES

Tick **s115** · 2027-01-01 · mode `post_window_readonly` · read-only (`eth_call` / `eth_getLogs` /
`eth_getBlockByNumber` / `eth_getTransactionByHash` / `eth_getTransactionReceipt` / `eth_getCode`) ·
**no transaction sent** · target: the in-scope `WithdrawManager` `0xad88f84c152f9a65f71472235f9e8f3f63abee79`.

Verdict: **NOT PAYABLE. S28 stands.** Nothing in this tick moves the payability chain. What it does
move is the record: S141's "propose → apply pair" reading of the two selectors is **falsified**, the
move count is **wrong by a factor of ~3 in S141's own window**, and the two setters are now measured
to be **single-key gated and range-bounded** — three things no earlier tick had measured.

---

## 1. OBSERVED/M-507 — the alarm set at `0x1983d66` is green, and the invariant legs did not move

`bash findings/harness/standing-watch.sh s115` (all five sub-probes `rc=0`):

```
WATCH 0x1983d66 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025633425915716737 AM=31.422566496232658952 LP=30.376429662772461494 coverage=1.035283x rate=1.163854121985575592
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90595.741491 LP=92637.310104 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.664336 LP=17057.301396 surplus=898.585890 coverage=1.052680x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

* stETH `float` `0.025633425915716737` is **bit-identical to s114** ⇒ still **no rebase since
  26,750,230** (both armed falsifiers remain un-triggered; neither prereg re-recorded, rule 98).
* legacy `surplus` **byte-identical to s65..s114** (USDC `708.639481`, USDT `898.585890`).
* pause matrix `24 / 52 of 76`, `0 DISAGREE`; `WIRING GREEN`.

`RPC=https://eth.drpc.org python3 findings/harness/param-watch.py` at `0x1983d68` = **26,754,408**:

```
PARAM 0x1983d68 | keys=75 drift=0 new=0
withdrawManager.getWithdrawFee   9271774321361920
```

`drift=0 new=0` over 75 keys — and §3 shows exactly why this line, taken alone, is not a statement
about the fee's history.

Per-lane bound row, `fee-edge-four-pool.py 26754407` (rule 90: `blockNumber−1`):

| lane | idle | mw | X_obs | residual | mode |
|---|---|---|---|---|---|
| stETH | 2,253,863,002,827,023,955 | 31,422,566,388,619,900,294 | 2,274,955,880,340,597,205 | 0 | liquidity-bound, next `BALANCE_EXCEEDED` |
| weETH | 0 | 0 | 0 | 0 | no shares / no idle |
| USDC | 11,269,727,707 | 90,595,740,456 | 90,595,740,456 | +79,220,544,499 | **mw-payable** |
| USDT | 11,116,675,375 | 17,204,664,140 | 17,204,664,140 | +5,983,952,862 | **mw-payable** |

`NAV==mw` on all four. stETH `idle` and `X_obs` are **bit-identical to s109..s114** ⇒ **9th
confirmation of M-396**; `f* 92.827247 %` vs live fee `0.927177 %` ⇒ `91.900070 pp` below the
crossing. USDC is still `mw-payable` ⇒ the M-505 edge at **26,754,245** is **held ≥ 162 blocks to
26,754,407** (rule 147: quoted from the latest edge forward, never as a window). USDT moved
`−6,416 wei` over 98 blocks (`−65.5/blk`), continuous with `−65.5`/`−66.1` on the two preceding
spans ⇒ **drift, not a step** (rule 139).

---

## 2. OBSERVED/M-508 — the two selectors are `updateRequestFee` / `updateWithdrawFee`, NOT a propose→apply pair

S141 read `0x103cd6c8` → `0xdaf635de`, 1–2 blocks apart, sequential nonces, as *"propose → apply"*
and concluded *"a free one-block warning for any monitor"*. The **deployed** ABI (Sourcify v2,
`/v2/contract/1/0xad88…ee79?fields=abi,compilation`, 50 entries) says:

| selector | signature | event | topic0 |
|---|---|---|---|
| `0x103cd6c8` | `updateRequestFee(uint256)` | `RequestFeeUpdated(uint256)` | `0x07695b29775442d5e4836f94223aa3460d93774d5cb9e03119815f418e2a61c4` |
| `0xdaf635de` | `updateWithdrawFee(uint256)` | `WithdrawFeeUpdated(uint256)` | `0x9a1f74aeeb037eb3d45b22a56376dadd6ba6ded25ec3727e520415f6c76768a9` |

Both selectors and both topic0 values were **recomputed locally** from the signature strings (keccak),
so the match is not a copy of the ABI text. There is **no `propose`/`apply`/`pendingFee` function in
the ABI at all** — the contract has no proposal mechanism; the write path is a direct `restricted`
setter.

**What the "pair" actually is** (measured on 32 consecutive pairs, §3): the operator sets the
**request fee** and the **withdraw fee** to the **same value** in two consecutive transactions —
`nonce` gap **exactly 1 in 32/32 pairs**, block gap **1 (27 pairs) or 2 (5 pairs)**, and the two
values **equal in 32/32 pairs**. So:

* OBSERVED: `getRequestFee() == getWithdrawFee() == 9,271,774,321,361,920` at head, and equal at every
  pair.
* INFERRED: the two parameters are kept in **lockstep by the operator's script**, not by the contract.
  Nothing on-chain forces them equal (two separate setters, two separate storage values, two events).
* **FALSIFIED**: "propose → apply, a free one-block warning". A `RequestFeeUpdated` is a *heuristic*
  warning that a `WithdrawFeeUpdated` usually follows within 1–2 blocks (32/32 so far) — an
  **operational regularity of one EOA's script**, never a contract guarantee, and it warns of nothing
  the same block's mempool did not already contain.

## 3. OBSERVED/M-509 — the fee moves ~3× more often than recorded, and the count is chunk-invariant

`findings/harness/fee-event-series.py` (new) counts moves from the manager's own events over an
interval, and reads each value by `eth_call` **at that block** (the event is the *count* witness, the
call is the *value* witness — no assumption about the payload layout; §5 confirms the payload word is
the value anyway).

**Window [26,700,000, 26,754,323] — the exact window S141 states for its own series:**

```
FEE-SERIES 26754416 | withdraw_fee_moves=32 | request_fee_moves=32 | last_withdraw_move=26752987 | window=[26700000, 26754323] | events=64
```

**32 withdraw-fee moves in the window where the record said 11.** Structure of those 32 pairs:

* 64 events, **0 unpaired**; 32/32 pairs equal-valued; nonce gap 1 on 32/32; block gap 1 on 27, 2 on 5;
* **32 distinct values** (no pair re-sets the value it replaced) ⇒ every pair is a real move;
* all 64 txs from the **single** EOA `0x6d3b…e6e6`; range **0.819970 % – 1.143173 %**; direction
  19 up / 12 down / 0 flat; span 51,221 blocks.

**Controls (a count is only evidence if the instrument is shown not to truncate):**

* **chunk-invariance** — the same window at `LOG_CHUNK` = 1500 / 3000 / 6000 returns **64 events and
  32 withdraw-fee moves three times** (`fee-series-chunk-control.txt`);
* **receipt lens** — six sampled blocks (first / mid / last pair, both members) re-read through
  `eth_getBlockByNumber(full=true)` + `eth_getTransactionReceipt`: **6/6 blocks contain exactly one
  manager tx**, sender `0x6d3b…e6e6`, status `0x1`, topic0 as tabled, and the receipt log's data word
  equals the value read by `eth_call` (`receipt-lens-control.txt`);
* **positive controls** — the harness re-derives S141's own table from three known moves
  (26,738,994 → `10,410,065,415,962,150`; 26,750,308 → `8,678,091,405,638,130`; 26,752,987 →
  `9,271,774,321,361,920`): **3/3 exact**.

**The series is far longer than the recorded window.** A backward scan puts **61 further pairs inside
[26,600,000, 26,701,765]** (122 events), i.e. the tuning behaviour predates the window every earlier
tick used. `[26,400,000, 26,600,000]` returned no verdict line inside its bound and is therefore
**UNMEASURED**, not empty (rule 102). The full-history scan `[26,400,000, 26,754,440]` was started in
the background and was still running when the tick closed; it was **killed, not reported** — that file
carries an UNMEASURED note, not a zero (rule 102: a hung run is not a measurement). So the earliest
pair in the series is **not dated** this tick; what is dated is 32 pairs in
`[26,701,766, 26,752,987]` and 61 pairs in `[26,600,000, 26,701,765]`.

**INFERRED**: the fee is not a slowly-managed constant that occasionally steps — it is a
**continuously driven parameter** (~1.5 moves/day on the s114 window, and denser earlier). Every
tick that reported "fee unchanged since block N" from two samples was correct at its endpoints and
uninformative about the interval; the s115 count supersedes all of them (rule 146).

## 4. OBSERVED/M-510 — both fee setters are single-key gated; the authority's own answer, on two lenses

`findings/harness/withdraw-manager-param-authz.py` (new) at 26,754,408.

```
A. authority() = 0xa3281cd6a4b7e4d324ba06be334861e867fa7238          (18,539 B of code)
   getWithdrawFee = 9271774321361920   getRequestFee = 9271774321361920
   getWithdrawWindow = 259200          getSharesToRelease = 0
   getLastReleaseFundsTimestamp = 1798647396
```

**Lens B — the gate's own answer**, `canCall(caller, manager, selector)` (`0xb7009613`) on the
AccessManager, callers = operator EOA / random / `address(0)` / `0x…dEaD`:

| selector | operator | random | zero | dead |
|---|---|---|---|---|
| `updateWithdrawFee` `0xdaf635de` | **True/0** | False/0 | False/0 | False/0 |
| `updateRequestFee` `0x103cd6c8` | **True/0** | False/0 | False/0 | False/0 |
| `releaseFunds` `0xdf7843ae` | **True/0** | False/0 | False/0 | False/0 |
| `updateWithdrawWindow` `0x99fd908c` | False/0 | False/0 | False/0 | False/0 |
| `updatePlasmaVaultAddress` `0x2eb6be66` | False/0 | False/0 | False/0 | False/0 |
| `setAuthority` `0x7a9e5e4b` | False/0 | False/0 | False/0 | False/0 |
| `requestShares` `0xfc415e9c` | False/0 | False/0 | False/0 | False/0 |
| `proxyInitialize` `0xbd5404a8` | False/0 | False/0 | False/0 | False/0 |

**Lens C — simulated `eth_call` of each setter** (`ALLOWED` = did not revert), with the operator as
**positive control** (without which a revert column is unreadable, rules 102/121):

| function | operator | random | zero | dead |
|---|---|---|---|---|
| `updateWithdrawFee(uint256)` | **ALLOWED** | revert | revert | revert |
| `updateRequestFee(uint256)` | **ALLOWED** | revert | revert | revert |
| `requestShares(uint256)` | **ALLOWED** | **ALLOWED** | revert | **ALLOWED** |
| all five others | revert | revert | revert | revert |

The two lenses **agree on 32/32 well-formed cells**. The negative revert is self-identifying:

```
updateWithdrawFee(uint256) from 0x…dEaD:
  data = 0x068ca9d8 000…0000dead      →  0x068ca9d8 = AccessManagedUnauthorized(address)
```

— the error **carries the rejected caller in its data word** (verified for `0x…deadbe`, `0x00…00`,
`0x…dead`), so the refusal is attributable to the caller, not to the argument.

**OBSERVED/M-510b — the setter has an exact admissible range: `[0, 1e18]` inclusive.**
`updateWithdrawFee(v)` simulated from the operator:

| v | result |
|---|---|
| `0`, `1`, `1e16`, `1e17` | ACCEPTED |
| `1e18` | **ACCEPTED** |
| `1e18 + 1` | REVERT `0x264d9527` (carries the rejected value) |
| `2e18`, `type(uint256).max` | REVERT `0x264d9527` |

So `fee ≤ 1e18` is enforced **on-chain**, and the legal maximum is **exactly the value at which the
instant-withdraw model's divisor `(1 − fee)` reaches zero** — `X = ceil(idle/(1−fee))` is undefined
at `fee = 1e18` and ~`1e36` at `1e18 − 1`. This is a **bound**, not a bug: only the operator key can
reach it, and no third party can move the parameter at all (lens B/C). Recorded because the
"can the fee be pushed to 100 %?" question had never been asked of the chain.

**INFERRED**: `requestShares(uint256)` is the **only permissionless** state-changing entry point of the
eight probed — expected (it is the user's withdrawal-request entry) and consistent with S47/S80
(the swap surface, not the vault surface, is what was closed to third parties).

---

## 5. Method rules added this tick

* **(148) Two selectors seen together are not one protocol.** `0x103cd6c8` + `0xdaf635de`, adjacent
  blocks, sequential nonces, identical payload shape, looked exactly like propose→apply; the ABI says
  they are two independent setters for two different parameters. Resolve a selector against the
  **deployed** ABI (Sourcify v2) and recompute the selector locally before narrating a mechanism —
  a plausible mechanism inferred from tx ordering is a story, and the story here created a "free
  one-block warning" that does not exist as a contract property.
* **(149) A log-derived count needs a chunk-invariance control and a second lens.** The same window
  gave 11 moves in the record and 32 in the re-measurement; nothing in the earlier write-up could
  have caught it, because a truncated scan and a quiet chain produce the *same* output. Run the scan
  at two or three chunk sizes (they must agree exactly) and confirm a sample of rows through
  `eth_getTransactionReceipt`, which does not go through `eth_getLogs` at all.
* **(150) An `eth_call` from a chosen `from` is an access-control measurement only if a positive
  control is in the same table.** Every revert column here has a row where the same call from the
  privileged key returns ALLOWED; without it, "revert" is equally consistent with a wrong ABI, a
  wrong argument encoding, or a dead RPC.

## 6. What this does NOT claim

* The **reason** for the tuning is **UNKNOWN**. The direction is not even consistent with wall relief
  (`X = ceil(idle/(1−fee))` *rises* when the fee falls), and the fee has now been shown to move on
  ~1.5–4 occasions per day, so a single-cause story ("relieve the wall") would need the correlation
  measured block by block — **next tick's work**, not this one's claim.
* Whether S141's scan silently truncated or used a narrower internal window is **UNKNOWN**; the
  record states the window, the record's count disagrees with a chunk-invariant re-scan of that
  window, and that is all that is claimed.
* The custom error `0x264d9527` is named by selector only — its ABI name was **not** resolved, so the
  bound is stated as an observed accept/reject boundary, not as a named `require`.

## 7. Next tick (s116)

1. **Alarm set** + `fee-event-series.py` from the cursor (`findings/harness/fee-event-cursor.json`,
   currently 26,754,414) to head; quote the **count**, never "unchanged since".
2. **The correlation test that this tick made possible**: for the 32 dated withdraw-fee values in
   §3, read the stETH/USDC lane's `idle`, `mw`, `X_obs` **at each move's block** and test the one
   falsifiable statement available — does the fee track the lane's wall (residual sign / `f*`
   distance), or is it independent? 32 points, one row per point, no inference without the row.
3. **Finish the full-history series** in the **background** (`python3 -u … &`, `timeout`, poll, check
   `ps` before writing UNMEASURED): the count and the earliest pair are the missing dates;
   `[26,400,000, 26,600,000]` is UNMEASURED, not empty, and the s115 background run was killed unread.
4. Authority probe **due s116** (3-tick cadence from s113).
5. Do **not** re-open: S141/M-503..M-506, S140/M-498..M-502, S139/M-492..M-497, S138/M-488..M-491,
   S137/M-484..M-487, S136/M-480..M-483, S135/M-477..M-479, S134/M-473..M-476, S133/M-470..M-472,
   S132/M-467..M-469, S131/M-464..M-466, S130/M-461..M-463, S129/M-458..M-460, S128/M-453..M-457,
   S127/M-450..M-452, S126/M-448..M-449, S125/M-444..M-447, S124/M-440..M-443, S123/M-437..M-439,
   S122/M-432..M-436, S121/M-428..M-431, S120/M-424..M-427, S119/M-423, S118/M-420..M-422,
   S117/M-416..M-419, S116/M-412..M-415, S115/M-410..M-411, S114/M-405, S113/M-403..M-404,
   S112/M-400..M-409, S111/M-398..M-399, S110/M-396..M-397, S109/M-393..M-395, S108/M-391..M-392,
   S107/M-387..M-390, S106/M-383..M-386, S105/M-379..M-381, S104, S103, S102, S101, S100, S99, S98,
   S97, S96, S95, S94, S87, S85, S83, S82, S32/M-103..M-107, M-303, S28.

Raw: `findings/snapshots/s115-20270101T0222Z/` + `findings/snapshots/watch-s115-20270101T0222Z/`.
New harnesses: `findings/harness/fee-event-series.py`, `findings/harness/withdraw-manager-param-authz.py`.
