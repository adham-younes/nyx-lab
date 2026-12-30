# S112 — tick s85: the AccessManager role graph is fully enumerated; role 1 and role 100 sit on a 4-of-6 Safe (M-400, M-401)

Pins: standing watch `26,740,807`, param `26,740,805`, fee `26,740,804`, fee-edge `26,740,805`,
role census `26,740,811`, role timeline range `[23,617,599 .. 26,740,820]`.

Raw: `findings/snapshots/watch-s85-20261230T0442Z/`,
`findings/snapshots/s85-20261230T0443Z/{am-role-census.raw,am-role-timeline.raw,am-role-logs.json,role1-holder-shape.raw}`.

## 0. Per-tick baseline (OBSERVED, unchanged)

- `WATCH 0x1980847 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0`
  — 24 paused / 52 not-paused of 76, 0 DISAGREE, WIRING GREEN, coverage byte-identical to s65–s84
  (stETH 1.035293x, weETH 1.000000x, USDC surplus 708.639481 / USDT 898.585890).
- `PARAM 0x1980845 | keys=75 drift=0 new=0`.
- fee at 26,740,804 = `10,831,954,427,582,520` (plateau since 26,739,885); idle bit-identical
  `2,251,443,348,425,784,830`; bound `2,276,097,937,558,129,049` ⇒ no re-bisect.
- fee-edge: f* = `928,329,157,230,343,991` wad (92.832916 %), live fee 1.083195 % = 91.749720 pp
  below ⇒ alarm not tripped.

## 1. M-400 (OBSERVED) — address correction and shape of the AccessManager

- The address carried in S111/decisions as `0xa3281cd6a4b7e4d324ba06e334861e867fa7238` is **39 hex
  characters** — a truncated transcription (rule: never reconstruct an address from a note). The real
  address, read from `WithdrawManager.authority()` (`0xbf7e214f`), is
  **`0xa3281cd6a4b7e4d324ba06be334861e867fa7238`** (40 chars, 18,539 B — matches S111's byte count).
- Shape: EIP-1967 impl/admin/beacon slots all zero, `owner()/pendingOwner()/authority()` revert,
  `ADMIN_ROLE()` = 0, storage slots 0..9 with only slot 4 = 1 ⇒ the AccessManager is an **immutable,
  non-upgradable OZ v5 AccessManager** (no proxy, no owner key above it).
- Role wiring (getters): role 0 admin 0; **role 1 admin 1, guardian 2**; role 2 admin 1, guardian 0;
  role 3 admin 0, guardian 2; role 5 admin 5; role 100 admin 1, guardian 2; role 200/900/901/902 admin
  100, guardian 2; all grant delays 0.

## 2. M-401 (OBSERVED) — the whole grant/revoke history, and who holds role 1 / role 100

Method: `https://rpc.mevblocker.io` serves **archive** `eth_getLogs` with a 10,000-block window
(drpc caps at 100; publicnode wants a token; tenderly gateway 1,500; blockpi/llamast/1rpc unusable).
313 windows over the contract's entire life, 0 failed, 131 logs, decoded by locally re-hashed
signatures (`RoleGranted(uint64,address,uint32,uint48,bool)` = `0xf98448b9…`, `RoleRevoked(uint64,address)`
= `0xf229baa5…`).

- Genesis (block 23,617,599, one tx `0x80fbc1426f…`): `ADMIN_ROLE` (0) granted to
  `0xcd05909c4a1f8e501e4ed554cef4ed5e48d9b852` and **revoked in the same tx** ⇒ role 0 has **no member
  in the entire history**; nothing is administrable through role 0.
- **role 1 (super-admin, self-administered) = exactly one account:
  `0xf6a9bd8f6dc537675d499ac1ca14f2c55d8b5569`**, granted 23,617,599, re-granted 25,630,523 with
  executionDelay 1,209,600 s (14 d) — `hasRole(1,·)` = `[1, 1209600]` at head.
- **role 100 (gates `updateWithdrawWindow` + `updatePlasmaVaultAddress`) = the same account**, grant
  history `0xa21603c271c6f41cdc83e70a0691171ebb7db40a` (23,653,568 → revoked 23,732,680) then
  `0xf6a9bd8f…5569` (23,743,177 → re-granted 25,630,523); `hasRole(100,·)` = `[1, 259200]` (3 d).
- role 902 (`updateWithdrawFee`) = `0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6` (executionDelay 0,
  granted 24,526,150 — the S98 setter EOA) **and** `0xf6a9bd8f…5569` (executionDelay 259,200 = 3 d).
  Same pattern for 901 (`updateRequestFee`) and 300.
- Other members: role 3 + 1000 = the in-scope stETH AM vault `0xb8a451107a9f87fde481d4d686247d6e43ed715e`;
  role 6 = the WithdrawManager itself; role 200/600/700 = the ops EOA `0x6d3be3f8…e6e6`;
  role 400/500/7 = `0xf73a8fb25dac424842cd096f9ac1176127241954` (13,996 B contract);
  role 601 = `0x2adf0b1f8876ef7d75bb4d7ed97de62cc1d090ce`; role 5 = `0x1bd63e383f6db15abc21d08992b6eebd8c666893`;
  role 2 (guardian) = six EOAs (see §3).
- Every graph-derived member was re-confirmed with the `hasRole` getter at head: 27/27 CONFIRMED.

## 3. M-402 (OBSERVED) — the role-1/role-100 holder is a 4-of-6 Gnosis Safe, not a hot key

`0xf6a9bd8f…5569`: 171 B, nonce 1, `VERSION()` = "1.5.0", `masterCopy()` =
`0xff51a5898e281db6dfc7855790607438df2ca44b`, `getThreshold()` = **4**, `getOwners()` = 6,
Safe nonce 624:

```
0xd01911a1a0efdde736af90b199def918749c8a92   0x5ffb51b6a68e2efc90a29e6bfb3bf317c2bb0d0c
0x9a3ad8e323cb4c7e351224077342a414fdecfb58   0x1d682c7edc203b8a17dc9b8b96cbf1e2ef5b5645
0xdd3a692864e8a1cb1549df32a3e5d09ddf21a51b   0x7e8d6204022f77a75fe49498e5dc083d5f22ad2f
```

The six owners are exactly the six accounts granted role 2 (guardian) in block 25,630,523 — the Safe
governs, the guardians can cancel scheduled operations.

## 4. HYPOTHESIS from s84 — REFUTED

s84 recorded: *"if role 1 or 100 is also a hot EOA, `updatePlasmaVaultAddress` (role 100) is a
single-key action that moves the in-scope AM valuation term."* Measured: role 1 and role 100 are held
by a 4-of-6 Safe whose role actions also carry a 3-day execution delay. **Not a single-key action.**

## 5. In-scope check (OBSERVED, negative)

`authority()` (0xbf7e214f) is absent from the code and reverts on **all 12 in-scope contracts**
(8 proxies + 4 ipTokens) ⇒ no in-scope function is gated by this AccessManager. It gates only
out-of-scope dependencies: the stETH AM vault as a *target* (roles 0/1/3/6/7/100/300/… on its
selectors) and the WithdrawManager (role 6), i.e. the Fusion layer that supplies the `maxWithdraw`
term inside `AmmTreasuryBaseV2.getLiquidityPoolBalance()`.

## 6. Verdict

OBSERVED: the authority chain above the stETH exit fee is now fully enumerated — role 0 empty,
role 1 = role 100 = one 4-of-6 Safe (14 d / 3 d execution delays), role 902 additionally on a
zero-delay ops EOA, no in-scope contract behind this AccessManager.
INFERRED: this closes the "who can move the in-scope valuation term" question as a *governance
control*, not a value discrepancy: nothing here lets a party withdraw above fair value (S110/M-396
shows a fee move only swaps which honest monotone ceiling binds).
**NOT PAYABLE. S28 verdict stands.**

## 7. Reproduce

```
RPC=https://eth.drpc.org python3 findings/harness/access-manager-role-census.py [block]
python3 findings/harness/am-role-timeline.py --rpc https://rpc.mevblocker.io \
        --window 10000 --threads 8 --out /tmp/am-role-logs.json
```
