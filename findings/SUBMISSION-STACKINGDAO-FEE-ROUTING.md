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
