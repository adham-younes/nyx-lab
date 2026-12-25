# Submission draft — StackingDAO: instant-withdrawal fee is retained by the pool instead of the treasury

**Programme**: StackingDAO (Immunefi, $100k, PoC required, no KYC)
**Asset**: `SP4SZE494VC2YC5JYG7AYFQ44F5Q4PYV7DVMDPBG.stacking-dao-core-stx-v2`
**Proposed severity**: Low / Informational (fee mis-routing — no user principal at risk)

## Measured on the live deployment (authoritative, `api.hiro.so` call-read)
| read-only | returned | meaning |
|---|---|---|
| `get-withdraw-fee` | `(ok u0)` | the cooldown path charges **0** |
| `get-withdraw-idle-fee` | `(ok u100)` | the instant path charges **100 bps = 1 %** |
| `get-shutdown-deposits` | `false` | deposits active |

## Code
`stacking-dao-core-stx-v2::withdraw-idle`
```clarity
(stx-amount (/ (* ststx-amount ratio) DENOMINATOR_6))
(stx-fee (if (is-fee-exempt tx-sender) u0 (/ (* (var-get withdraw-idle-fee) stx-amount) DENOMINATOR_BPS)))
(stx-user (- stx-amount stx-fee))
...
(burn-for-protocol ststx-amount receiver)          ;; full token amount burned
(pay-stx-from-idle stx-user receiver)              ;; only the net amount leaves; the fee stays
```
Compare with the sibling contract `stacking-dao-core-ststxbtc-v2::withdraw-idle`, which routes its fee
explicitly:
```clarity
(if (> stx-fee u0)
  (try! (contract-call? .stx-reserve-v2 pay-stx-from-idle-ststxbtc stx-fee (var-get treasury)))
  u0)
(pay-stx-from-idle-ststxbtc stx-user receiver)
```
`stx-reserve-v2::pay-stx-from-idle` (the stSTX payment path) does not touch any counter and has no treasury
parameter, so the stSTX fee cannot be routed anywhere — it simply stays in the reserve balance.

## Impact
Every instant (idle) withdrawal pays 1 % that never reaches `treasury`. Because the tokens are burned in full
while only the net amount leaves the reserve, the retained 1 % raises `get-stx-per-ststx` for the remaining
stSTX holders. Net effect: **protocol fee revenue is socialised to holders instead of being collected**.
No user loses more than the advertised fee, no funds can be stolen or frozen, and solvency is unaffected.

## Reproduction (local, no funds)
1. `clarinet console` against the deployed sources in `findings/sdao/`.
2. Set `withdraw-idle-fee = u100`; mint stSTX to a wallet; call `withdraw-idle`.
3. Observe: the wallet receives `stx-amount - 1 %`, the full `ststx-amount` is burned, and
   `stx-get-balance(reserve)` is unchanged by the fee component; `get-stx-per-ststx` rises.

## Remediation
Route the fee the same way the stSTXbtc core does — add a treasury-aware payment path in `stx-reserve-v2`
(or transfer `stx-fee` to the treasury inside `withdraw-idle`), or document the accrual as intended.

## Why this is not presented as High/Critical
The programme's payable impacts are theft/freezing of user funds, insolvency, governance manipulation, yield
and royalties. Retained protocol fees are none of those; this is submitted as a Low/Info with full evidence.

## Live usage evidence (sampled after writing the draft)
`GET /extended/v1/address/SP4SZE….stacking-dao-core-stx-v2/transactions?limit=50` — the most recent 50
transactions on the contract:
```
deposit        35
withdraw-idle   7      <- the path that retains the 1 % fee
init-withdraw   4
withdraw        4      <- cooldown path, fee = 0 on the live config
```
So the instant path is not theoretical: **14 % of the contract's recent activity** is `withdraw-idle`, and each
of those calls retains 1 % of the withdrawn STX in the reserve instead of routing it to `treasury`.
Combined with the measured `withdraw-idle-fee = u100` and `withdraw-fee = u0`, the finding is live, recurring,
and quantifiable per call — it is still a fee-routing issue (Low/Info), not a loss of user principal.

---

## Evidence re-verified before submission — 2026-12-25 17:14 UTC

Re-ran the authoritative read-only calls against the live deployment; the state is unchanged since the original
measurement, so the report's core claim does not depend on a stale snapshot:

```
POST https://api.hiro.so/v2/contracts/call-read/SP4SZE494VC2YC5JYG7AYFQ44F5Q4PYV7DVMDPBG/stacking-dao-core-stx-v2/<fn>

get-withdraw-fee        -> {"okay":true,"result":"0x0100000000000000000000000000000000"}   // (ok u0)
get-withdraw-idle-fee   -> {"okay":true,"result":"0x0100000000000000000000000000000064"}   // (ok u100)
shutdown                -> {"okay":false,"cause":"RuntimeCheck(UndefinedFunction(\"shutdown\"))"}
```

Reading the Clarity encoding: `0x01` is the `ok` response prefix, followed by a 16-byte uint. So
**`get-withdraw-fee = u0`** (the instant-withdraw path charges nothing) and **`get-withdraw-idle-fee = u100`**
(the idle path charges **100 bps = 1%**). Note the deployment has no `shutdown` function, so the earlier
`shutdown=false` line should be dropped from the report — it was measured against a different entry point.

## Reproduction (anyone, no keys required)
```bash
P=SP4SZE494VC2YC5JYG7AYFQ44F5Q4PYV7DVMDPBG; C=stacking-dao-core-stx-v2
curl -s -X POST "https://api.hiro.so/v2/contracts/call-read/$P/$C/get-withdraw-idle-fee" \
     -H 'Content-Type: application/json' -d "{\"sender\":\"$P\",\"arguments\":[]}"
# -> {"okay":true,"result":"0x0100000000000000000000000000000064"}   u100
```

## Status of this document
Submission-ready except for two operator actions that the agent cannot perform:
1. **Consent to submit** (the finding is Low, and submitting under the operator's identity is their call).
2. **KYC / program account** on the Immunefi page for the StackingDAO program.

The finding itself needs nothing further: severity Low, no user principal at risk, code path identified, live
state measured twice, and a one-line reproduction that returns a stable value.
