# S87 — s60: the two remaining negated dispatch keys are MEASURED router routes (bookkeeping row
# closed); watch green at a new pin. No finding.

Tick s60 (sandbox clock 2026-12-29T02:0xZ). Stage `post_window_readonly` (grant `G-5c3e21e6a836`
expired 2026-12-25T04:45Z; renewal operator-held, `findings/RENEWAL-REQUEST.md`). **Read-only tick:
`eth_call` / `eth_blockNumber` only. No transaction, no fork write, no gate operation, no wrapper.**
In-scope target only (router `0x16d1…26fd`).

## 0. The watch (one command, quoted verbatim)

```
env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s60
WATCH 0x197e953 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025628328806696185 AM=31.405562873291350624 LP=30.359420942722132606 coverage=1.035303x rate=1.163202443392665301
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90577.020171 LP=92618.588784 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17202.710787 LP=17055.347847 surplus=898.585890 coverage=1.052686x
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

OBSERVED: all six terms zero at block 26,732,883 (`0x197e953`). No impl drift, no wiring drift, SOAP
still zero on all four pools, no rate mismatch, no pause disagreement, emergency branch still
owner-only. Raw: `findings/snapshots/watch-s60-20261229T0205Z/`. s59 was `WATCH 0x197e8df | …` with the
same six zeros; only the block moved.

## 1. The open row (from S86/M-310): two negated keys never route-tested

S86 found seven negated dispatch constants in the router runtime (`2^32 - selector`). Five were mapped
to the close-swap / exchange-rate selectors and route-tested (M-309b). Two were named but never called:

| negated key | selector | interface function |
|---|---|---|
| `0xd24423a6` | `0x2dbbdc5a` | `IAmmOpenSwapLens.getAmmOpenSwapServicePoolConfiguration(address)` |
| `0x5379ea9f` | `0xac861561` | `IAmmPoolsService.getAmmPoolServiceConfiguration(address)` |

OBSERVED (keccak, local): both selectors reproduce from those exact signatures —
`0x2dbbdc5a` = `getAmmOpenSwapServicePoolConfiguration(address)`,
`0xac861561` = `getAmmPoolServiceConfiguration(address)` (the 2-arg overload `0xa06279ec` is NOT the
key). Harness: `findings/harness/router-negated-route-test.py`.

## 2. Route matrix (read-only `eth_call`, block `0x197e954` = 26,732,884)

Raw: `findings/snapshots/router-negated-s60/route.txt`.

```
## from EOA 0x..dEaD
   0xac861561  getAmmPoolServiceConfiguration(USDC)           -> REVERT Error(Address: low-level delegate call failed)
   0xac861561  getAmmPoolServiceConfiguration(0)              -> REVERT Error(IPOR_017)
   0x2dbbdc5a  getAmmOpenSwapServicePoolConfiguration(USDC)   -> REVERT Error(Address: low-level delegate call failed)
   0x2dbbdc5a  getAmmOpenSwapServicePoolConfiguration(0)      -> REVERT Error(IPOR_017)
   0xdeadbeef  CONTROL deadbeef                               -> REVERT Error(IPOR_012)
## from OWNER 0xD92E
   (identical to the EOA rows — no owner gate on these getters)
## arg-length control (same 32-byte USDC arg, unrouted / near-miss selectors)
   0xdeadbeef +arg -> REVERT Error(IPOR_012)
   0xac861560  +arg -> REVERT Error(IPOR_012)   # 0xac861561 - 1
   0x2dbbdc59  +arg -> REVERT Error(IPOR_012)   # 0x2dbbdc5a - 1
```

### Verdict (OBSERVED)
- **Both negated keys are genuine router dispatch keys.** The `asset=0` row returns `IPOR_017`
  (the service's own asset-support check), not `IPOR_012` (ROUTER_INVALID_SIGNATURE). Same calldata
  length, only the selector differs; the `-1` near-miss and `0xdeadbeef` both return `IPOR_012`. So the
  router routed these calls into a service and the service executed its validation — the two S86
  constants are not dead code.
- **Neither getter works *through* the router**, and that is expected, not a bug (INFERRED): the router
  forwards via `delegatecall`, so the getter reads the router's storage, where the pool-config mapping
  is empty; for a non-zero asset the config dereference reverts and OZ `Address.functionDelegateCall`
  wraps it as `Address: low-level delegate call failed`. `asset=0` short-circuits to `IPOR_017` before
  that dereference. These are service-local config getters (read the service's own storage), which is
  why the earlier direct-call measurement (S21/M-059: `getAmmPoolServiceConfiguration(USDC)` works when
  called **directly** on the pools service) succeeds while the router path reverts.
- **No owner gate, no value moved, no state change.** Both calls are `view`; the only difference between
  the EOA and owner identities is none. No new attacker surface.

## 3. Conclusion

OBSERVED: the router dispatch census is now fully route-tested — 7/7 negated keys confirmed as real
dispatch keys, 5 by M-309b, these 2 here. This was bookkeeping; it adds **no** finding and does not
change the S28 engagement verdict (no payable candidate). The router subsystem has no open question
left; the per-tick watch diff is the standing deliverable.

## 4. Run integrity

| run | calls | failures |
|---|---|---|
| `standing-watch.sh s60` (impl + wiring + pause + soap4 + emergency) | ~430 | 0 |
| `router-negated-route-test.py` (4 selectors × 2 identities + control) | 10 | 0 |
| arg-length control (3 selectors) | 3 | 0 |

RPC notes: `pycryptodome` had to be reinstalled in this fresh sandbox for keccak (the first watch run
failed `ModuleNotFoundError: No module named 'Crypto'` in 4/5 sub-harnesses and produced an EMPTY WATCH
line — a missing-dependency failure, not a chain observation; the line was only trusted after the
reinstall and a clean re-run). drpc returned `403 Forbidden` on one `eth_call` batch; the 3-endpoint
retry (drpc → publicnode → mevblocker) covered it.
