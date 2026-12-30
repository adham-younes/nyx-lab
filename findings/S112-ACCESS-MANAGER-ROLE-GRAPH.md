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

---

## 8. Addendum (same tick, second independent run) — creation-block config, canCall matrix, state-bisection cross-check

A parallel s85 run (snapshots `s85-20261230T0505Z/`) reached the same §2–§4 conclusions by a different
route (state bisection instead of log sweep) and measured three things the sweep does not carry.
Harness: `findings/harness/role-membership-dating.py`.

### 8.1 The deployment-time configuration, decoded from the creation block (OBSERVED)

Genesis block 23,617,599 contains **202 receipts**; every log from the AccessManager (`0xa3281cd6…7238`)
belongs to the single tx `0x80fbc1426f26b071473d710a5b96a5b22fc39fdf665742854a2bb8352f33e424`
(`from=0xa21603c2…b40a`, `to=0xcd05909c4a1f8e501e4ed554cef4ed5e48d9b852` — a 163 B deployer/factory,
`nonce=662`, selector `0xfad77464`). 243 logs, every topic identified (openchain/4byte), 0 unknown:
12 `RoleGranted`, 1 `RoleRevoked`, **72 `TargetFunctionRoleUpdated`**, 64 `RoleGuardianChanged`,
20 `RoleAdminChanged`, 72 `MinimalExecutionDelayForRoleUpdated`, 1 `Initialized(uint64)`,
1 `IporFusionAccessManagerInitialized()` — i.e. the contract is IPOR Fusion's
`IporFusionAccessManager` (role ids = `Roles.sol`: 1 OWNER, 2 GUARDIAN, 3 TECH_PLASMA_VAULT,
4 IPOR_DAO, 5/6/7 technical, 100 ATOMIST, 200 ALPHA, 300 FUSE_MANAGER, 400/500 fee managers,
600/601 rewards, 700, 800 WHITELIST, 900, 901 REQUEST_FEE, **902 WITHDRAW_FEE**,
1000 UPDATE_MARKETS_BALANCES, 1200 PRICE_ORACLE).

Deployment grants (all executionDelay 0): `ADMIN_ROLE`→factory **then revoked in the same tx** (§2
confirms no member ever); `OWNER`+`IPOR_DAO`→Safe `0xf6a9bd8f…5569`; `TECH_PLASMA_VAULT` and
`UPDATE_MARKETS_BALANCES`→the AM vault `0xb8a45110…715e`; `TECH_WITHDRAW_MANAGER`→the WithdrawManager;
`400/500/7`→`0xf73a8fb2…1954`; `5`→`0x1bd63e38…6893`; `601`→`0x2adf0b1f…90ce`.
`TargetFunctionRoleUpdated` on the **vault** (resolved with openchain): role 200 →
`execute((address,bytes)[])` `0xbaae8abf`; role 1000 → `updateMarketsBalances(uint256[])` `0xe9a2e778`;
role 1 → `setMinimalExecutionDelaysForRoles(uint64[],uint256[])`; role 100 → `setTotalSupplyCap`,
`setPriceOracleMiddleware`, `setupMarketsLimits`, `convertToPublicVault`, `enableTransferShares`,
`activate/deactivateMarketsLimits`; role 7 → `transfer`/`transferFrom`; 800 →
`deposit`/`mint`/`depositWithPermit`; PUBLIC_ROLE → `withdraw`/`redeem`/`redeemFromRequest`.
On the WithdrawManager the map reproduces S111 exactly (100 → `updatePlasmaVaultAddress` `0x2eb6be66` +
`updateWithdrawWindow` `0x99fd908c`; 200 → `releaseFunds`; 3 → `canWithdrawFrom*`; 901/902 → the fee setters).

### 8.2 `canCall` at head — the exact authorization answer (OBSERVED)

`canCall(caller,target,selector)` → `(bool immediate, uint32 delay)`:

```
ops EOA 0x6d3be3f8…e6e6  -> vault.execute                     (1,0)  immediate
ops EOA                  -> vault.updateMarketsBalances       (1,0)  immediate
ops EOA                  -> mgr.updateWithdrawFee             (1,0)  immediate
ops EOA                  -> mgr.updateRequestFee              (1,0)  immediate
ops EOA                  -> mgr.releaseFunds                  (1,0)  immediate
ops EOA                  -> mgr.updateWithdrawWindow          (0,0)  denied (needs role 100)
Safe 0xf6a9bd8f…5569     -> vault.execute                     (0,0)  denied (holds 100, not 200)
Safe                     -> vault.setPriceOracleMiddleware     (0,259200)  schedule + 3 d
0x…DeaDBeef              -> vault.execute / mgr.updateWithdrawFee       (0,0)  denied (control)
```

So the zero-delay lever belongs to the single 0-byte EOA (role 200 `execute` + role 1000
`updateMarketsBalances` + roles 901/902), while the multisig reaches the ATOMIST selectors only through
a scheduled 3-day operation. This sharpens §4: the s84 hypothesis is refuted for role 1/100, but a
different single key does hold an immediate NAV-moving surface on the third-party vault.

### 8.3 Independent dating (state bisection + the granting tx's `from`) — agrees with §2

```
role  902 -> ops EOA   first member 24,526,150  tx 0x2b1d13c5… from 0xa21603c2 (Safe execTransaction)
role 1000 -> ops EOA   first member 23,667,951  tx 0x54ca94c1… direct grantRole(0x25c471a0) from 0xa21603c2
role  200 -> ops EOA   first member 23,667,946  tx 0x5ea5eb3e… direct grantRole from 0xa21603c2
role  600 -> ops EOA   first member 23,667,948  tx 0x4be22376… direct grantRole from 0xa21603c2
role  700 -> ops EOA   first member 23,667,950  tx 0xcefb7284… direct grantRole from 0xa21603c2
role  100 -> Safe      first member 23,743,177  tx 0xb16798c2… Safe execTransaction from 0xcd6f9596
role  100 -> deployer  last  member 23,732,679  tx 0x9f79a5a4… self-call renounce (0xfe0776f5)
```

The deployer EOA `0xa21603c2…b40a` (0 bytes, nonce 919 today) held **100 + 300 + 1200** at block
23,667,945 (measured by point query at that block) — it minted the four ops roles in a 2025-10-27 burst
and renounced ATOMIST 65 days later; the Safe minted 901/902 on 2026-02-24. Dates agree with §2 to the
block (the revocation appears at 23,732,680 in the log sweep, i.e. the next block after the last
member block, as expected).

### 8.4 Method limits recorded

A `hasRole` bisection finds only memberships that **survive to head**; a revoked one needs the
`--date-last` mode plus a block where it is known to hold (rule 83). A full-history log sweep is a
budget item: this run measured the endpoint windows (mevblocker 10k, tenderly 1.5k, flashbots 2k but
pruned at 25 M, drpc 100, nodies 50, blockrazor 25) and abandoned its own 313-chunk sweep when
throughput fell below 1 chunk / 3 s — no partial graph is kept (rule 84). The §2 sweep (8 threads,
0 failures) supersedes it and is the authoritative enumeration.
