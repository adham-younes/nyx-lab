# S106 — the deployed dispatch surface equals the verified ABI on 12/12 in-scope contracts, and the 8 proxies carry zero selectors (M-383 … M-386)

Tick `s79`, 2026-12-30T02:4xZ (sandbox clock). Stage `post_window_readonly` (grant `G-5c3e21e6a836`
expired 2026-12-25T04:45Z).
**Read-only: `eth_getCode` / `eth_call` / `eth_blockNumber` + Sourcify v2 metadata. No transaction, no fork,
no gate.**
Pins: 26,740,213 / 26,740,223 / 26,740,224 (RPC `https://eth.drpc.org`; the bytecode was re-pulled at each
pin and the result reproduced identically).
Harness (new, one command): `python3 findings/harness/dispatch-vs-abi.py [--probe]`.
Raw: `findings/snapshots/s79-20261230T0243Z/{dispatch-vs-abi-final.txt, dispatch-vs-abi-run2.txt,
dispatch-vs-abi-v3-probe.txt, dispatch-vs-abi-v1-SUPERSEDED-bytescan.txt}` +
`findings/snapshots/watch-s79-20261230T0241Z/`.

Per-tick watch (first command of the tick, unchanged shape):

```
WATCH 0x19805ed | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025630026264454309 AM=31.413679730764972686 LP=30.367539497653512786 coverage=1.035293x rate=1.163513500805480114
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90582.330550 LP=92623.899163 surplus=708.639481 coverage=1.007651x
USDT  supply=12839.637171 float=751.222950 AM=17203.356662 LP=17055.993722 surplus=898.585890 coverage=1.052684x

# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
```

(OBSERVED: USDC surplus 708.639481 / USDT surplus 898.585890 are bit-identical to the wei since M-045;
only the stETH `AM` term moved, −1.47e-9 stETH against the s78 pin = the vault's own accrual, direction
matches every previous pin.)

Per-tick fee (`RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py`): `getWithdrawFee()` =
**10,831,954,427,582,520** at pins 26,739,935 / 26,740,204 (plateau since the s76 step at 26,739,885), `idle`
bit-identical `2,251,443,348,425,784,830`, `bound` unchanged `2,276,097,937,558,129,049` ⇒ **no re-bisect**.

---

## M-383 (OBSERVED) — every selector the deployed bytecode dispatches is in the verified ABI; nothing is hidden

Method: opcode-aligned walk of the runtime (skip PUSH1..PUSH32 immediates), collect each `PUSH4` immediate
and mark it **dispatched** only when the following opcodes are a comparison (`EQ`, or `DUP1|DUP2` + `EQ|GT|LT`);
then pull the verified ABI (Sourcify v2, `?fields=abi,compilation`), compute canonical 4-byte selectors
(tuples **expanded**), and diff.

| contract (implementation) | runtime | PUSH4 constants | dispatched | ABI functions | in both | ABI-only | bytecode-only |
|---|---|---|---|---|---|---|---|
| IporProtocolRouterEthereum `0xcc735caf…61d6` | 20,089 B | 36 | 35 | 35 | **35** | 0 | — |
| AmmTreasuryBaseV2 stETH `0x30ae182c…153c` | 12,812 B | 33 | 25 | 25 | **25** | 0 | — |
| AmmTreasuryBaseV2 weETH `0xb1c0ccb1…f0c0` | 12,812 B | 33 | 25 | 25 | **25** | 0 | — |
| AmmTreasury legacy USDC `0x866d6c95…eb49` | 13,027 B | 29 | 22 | 22 | **22** | 0 | — |
| AmmTreasury legacy USDT `0xabcb3ad4…a82b` | 13,027 B | 29 | 22 | 22 | **22** | 0 | — |
| AmmStorage legacy USDC `0x91c35e8e…6ab1` | 24,312 B | 47 | 41 | 40 | **40** | 0 | `0xffffffff` |
| AmmStorage legacy USDT `0x622827f7…3f2e` | 24,312 B | 47 | 41 | 40 | **40** | 0 | `0xffffffff` |
| AmmStorageBaseV1 weETH `0x4f4f1613…ef8c` | 24,117 B | 29 | 27 | 26 | **26** | 0 | `0xffffffff` |
| AmmStorageBaseV1 stETH `0x95257efe…a281` | 19,928 B | 33 | 27 | 26 | **26** | 0 | `0xffffffff` |
| ipUSDC `0x7c0e72f4…1a88` | 4,412 B | 21 | 19 | 19 | **19** | 0 | — |
| ipUSDT `0x9Bd21770…edC6` | 4,412 B | 21 | 19 | 19 | **19** | 0 | — |
| ipweETH `0xaC5B0498…6125` | 5,577 B | 20 | 20 | 20 | **20** | 0 | — |
| ipstETH `0xc40431b6…1F0c` | 4,027 B | 22 | 20 | 20 | **20** | 0 | — |

OBSERVED: **ABI-only is empty and bytecode-only is empty on 12/12** apart from the mask `0xffffffff`
(§M-385). There is **no dispatched selector that the verified ABI does not describe** on any in-scope
contract, at three consecutive pins.

This also settles one consistency question left implicit since S45: the four
`updateStorageWhen{Open,Close}Swap{Pay,Receive}FixedInternal(tuple,…)` mutators **are** present in the
deployed storage dispatch tables (they only looked "absent" in the first, broken pass — §M-386), which
matches S45's measurement that they answer `IPOR_008 CALLER_NOT_IPOR_PROTOCOL_ROUTER` from an EOA.

## M-384 (OBSERVED) — the 8 in-scope proxies contain ZERO PUSH4: no proxy-level function exists

| proxy | own runtime | PUSH4 | dispatched |
|---|---|---|---|
| IporProtocolRouterProxy `0x16d1…26fd` | 177 B | 0 | 0 |
| AmmTreasuryEthProxy `0x6339…eE4E` | 177 B | 0 | 0 |
| AmmTreasuryWeEthProxy `0xcC2f…4196` | 183 B | 0 | 0 |
| AmmTreasuryUsdcProxy `0x1370…7Dc9` | 680 B | 0 | 0 |
| AmmTreasuryUsdtProxy `0x28BC…b687` | 680 B | 0 | 0 |
| AmmStorageUsdcProxy `0xB3d1…4bA5` | 680 B | 0 | 0 |
| AmmStorageUsdtProxy `0x364f…B1CE` | 680 B | 0 | 0 |
| AmmStorageWeEthProxy `0x77Fe…e3B5` | 183 B | 0 | 0 |

OBSERVED: the proxy shims are pure forwarders; **every** call — including `upgradeToAndCall` — is delegated
to the implementation, so the upgrade authority is the implementation's `Ownable` check, not a proxy-level
`admin`. This is the structural fact behind S2e's "admin slot 0 ⇒ UUPS" reading, now measured on the code
itself. INFERRED: no "transparent proxy admin" address exists to impersonate, and no proxy-level selector
can be reached without going through the impl's dispatch (which M-383 shows is fully ABI-described).

## M-385 (OBSERVED, negative control) — the only non-ABI "selector" is an unsigned bounds mask

`0xffffffff` appears in all four storages as
`63 ffffffff 82 11 15 61xxxx` = `PUSH4 0xffffffff; DUP3; GT; ISZERO; PUSH2 <dest>` — i.e. `require(x <= type(uint32).max)`
style arithmetic (the `uint32` fields of the swap structs), **not** a dispatch comparison (a dispatch
comparison is followed by a jump, not by `GT; ISZERO`). Behavioural control on all four storages, `from
0x…dEaD`, at the same pin:

```
probe 0xffffffff: revert {'code':3,'message':'execution reverted','data':'0x'}
control 0xdeadbeef: revert {'code':3,'message':'execution reverted','data':'0x'}
control 0x12345678: revert {'code':3,'message':'execution reverted','data':'0x'}
```

OBSERVED: indistinguishable from a random selector ⇒ nothing answers it differently from an unrecognised
selector, i.e. no hidden entry point behind the mask constant.

## M-386 (OBSERVED, method validation — and the false-positive trap caught in the same tick)

The first pass of the harness scanned **byte-wise** (not opcode-aligned) and computed ABI signatures from
`type` strings without expanding tuples. It printed, per storage, **4 "missing" ABI functions** (the
`…Internal(tuple,…)` mutators) and **3–5 "hidden" selectors** per treasury/storage (e.g. `578063f8`,
`b460af94`, `db4216bf`, `93127f21`, `a1181142`) — every one of them an artefact of reading a `PUSH4`
immediate that began mid-opcode or a tuple selector hashed as `tuple` instead of `(uint256,uint256)`.
Raw kept: `dispatch-vs-abi-v1-SUPERSEDED-bytescan.txt`.

The corrected pass is validated by **recall against the ABI as ground truth** (last column of the M-383
table): it recovers *every* function selector of *every* contract from bytecode alone — 35/35, 25/25, 25/25,
22/22, 22/22, 40/40, 40/40, 26/26, 26/26, 19/19, 19/19, 20/20, 20/20. If the compiled dispatcher had extra
comparisons, the same walk would have listed them as bytecode-only.

---

## METHOD (binding, extends the set)

- (**69**) **A selector census must be opcode-aligned and its ABI side must be canonical.** A byte-wise
  `PUSH4` scan and tuple-less signatures manufacture both phantom hidden selectors and phantom missing
  functions — six of each appeared in this tick before correction (§M-386).
- (**70**) **A "nothing is hidden" result is only evidence if the extractor recovers 100 % of the ABI
  selectors.** Recall is the positive control; without it, an empty diff means "we matched nothing", not
  "nothing is there" (§M-386, last column of M-383).

## Verdict

OBSERVED: the reachable entry-point set of all 12 in-scope contracts is **exactly** their verified ABI, and
the 8 proxies add **no** entry point of their own. The class "undocumented / un-ABI'd / backdoor selector
reachable by an EOA" is **CLOSED** for the current build at head 26,740,224.

No payability change: this removes a class and adds no candidate. S28's verdict (no payable finding) stands.
