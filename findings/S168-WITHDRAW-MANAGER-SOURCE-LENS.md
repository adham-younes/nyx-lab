# S168 — THE SOURCE LENS ON THE WITHDRAW MANAGER: M-615 IS FALSIFIED, AND THE WHOLE REQUEST→RELEASE→WITHDRAW LIFECYCLE IS WITNESSED TO RESIDUAL 0

Tick s141, start `2027-01-02T05:21Z`. Alarm set at head **26,762,696** (`0x1985cc8`), `param-watch` / `fee-event-series` at **26,762,440**, source lens at **26,762,454** / **26,762,456**, block timestamps at 26,762,456 (`2027-01-02T05:25:35Z`).
Read-only: Sourcify v2 `GET` + `eth_call` / `eth_getStorageAt` / `eth_getCode` / `eth_getLogs` / `eth_getBlockByNumber`. **No transaction, no fork, no gate operation.** Scope: the manager is an **out-of-scope dependency**; nothing below is a candidate (S28 stands).

Chosen unit: brief item (k)(iii) / the natural s141 unit — **fetch the manager's verified SOURCE and decide HYPOTHESIS M-615 by reading the executed code**, a lens whose blind spot differs from disassembly (rule 169, rule 204).

```
cd /workspace/project/nyx-lab
bash findings/harness/standing-watch.sh s141
RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
python3 findings/harness/fee-event-series.py
RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io \
  python3 findings/harness/withdraw-manager-source-lens.py        # new harness
```
Raw: `findings/snapshots/s141-source-lens/26762456/source-lens.json`.

---

## 1. Alarm set — OBSERVED, green, and one PARAM datum is the recorded one

`WATCH 0x1985cc8 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0`, five sub-probes `rc=0`, pause **24/52 of 76** state-changing selectors, `WIRING GREEN`. Legacy surplus invariants **byte-identical to s65..s140**: USDC `708.639481`, USDT `898.585890`. stETH `float` = **0.025635320984763933**, bit-identical to s129..s140 ⇒ **no rebase since 26,757,377**; the pre-registered rebase (window `12:21:35Z..12:23:11Z`, blocks `~[26,764,522, 26,764,551]`, estimator span block-time 12.05798 s/blk) had **not** occurred and is **1,826 blocks short** of the low edge at 26,762,696.

`PARAM 0x1985cc8 | keys=75 drift=1 new=0` — drift is the **already-recorded s130** `withdrawManager.getWithdrawFee` move `9,271,774,321,361,920 → 7,368,655,560,654,280` (rule 180).

`FEE-SERIES 26762440 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=26761323 | window=[26762348, 26762440] | events=0` ⇒ **0 moves over 93 blocks**; fee **0.736866 %** (`7,368,655,560,654,280`) set at **26,761,323** has now held **1,117** blocks. (Quote the count, rule 146.)

`import Crypto, requests` — **both absent at container start, 25th consecutive tick** (s117..s141); installed (`pycryptodome 4.x`, `requests 2.34.2`) before the set.

---

## 2. M-617 (OBSERVED) — the manager IS Sourcify-verified, and every ERC-7201 slot constant recomputes

`match = runtimeMatch = creationMatch = match`, `verifiedAt` present, **26 source files** served, including `lib/ipor-fusion/contracts/managers/withdraw/{WithdrawManager,WithdrawManagerStorageLib}.sol` and `managers/context/{ContextClient,ContextClientStorageLib,IContextClient}.sol`. This is a **source lens**, not an ABI lens.

`L1 SLOT … 6/6 match=True` — each hardcoded constant re-derived locally as `keccak256(abi.encode(uint256(keccak256(ns)) − 1)) & ~0xff`:

| namespace | constant | recompute |
|---|---|---|
| `io.ipor.withdraw.manager.withdraw.window.in.seconds` | `0xc98a13e0…7c00` | match |
| `io.ipor.withdraw.manager.wirgdraw.requests` | `0x5f79d61c…9f00` | match |
| `io.ipor.withdraw.manager.requests.fee` | `0x97f346e0…2400` | match |
| `io.ipor.withdraw.manager.withdraw.fee` | `0x1dc9c20e…6600` | match |
| `io.ipor.withdraw.manager.plasma.vault` | `0xeb1948ad…9400` | match |
| `io.ipor.context.client.sender.storage` | `0x68262fe0…8b00` | match |

INFERRED: the storage reads in §4 read the slots the source means, not a guessed offset. (The `wirgdraw` misspelling is in the protocol's own namespace string and is reproduced by the recompute — a wrong slot would not have matched.)

---

## 3. M-618 (OBSERVED) — **HYPOTHESIS M-615 IS FALSIFIED**, by source body AND by call-site census AND by live state

M-615 (s140) was: *"if `canWithdrawFromRequest` depends on a context that only the holder-less role-5 `setupContext` can set, the request-withdrawal path is inert."*

Three independent answers, all NO:

1. **Source body** — `canWithdrawFromRequest(address account_, uint256 shares_)` reads `getLastReleaseFundsTimestamp()`, `getWithdrawRequest(account_)`, `getWithdrawWindowInSeconds()`, calls `_canWithdrawFromRequest(...)` and `request.shares >= shares_`. **It never touches the context**: `ctx=0`, `acct_param=1` in the L2 call-site table. The account is a **parameter**, not `_msgSender()`.
2. **Call-site census** — `setupContext` / `clearContext` are `restricted` and have **zero internal call sites** in the manager's own source; the only context reader in the whole file is `_msgSender()`, overridden as `return _getSenderFromContext();`.
3. **The fallback, read verbatim from `ContextClientStorageLib`** —
   `getSenderFromContext() { address sender = getContextSender(); if (sender == address(0)) { return msg.sender; } return sender; }`
   ⇒ an unset context is **not a gate, it is a caller-attribution override**, and when unset `_msgSender() == msg.sender`.

Live state, `eth_getStorageAt(manager, 0x68262fe0…8b00)` at 26,762,456 = `0x00…00` ⇒ `contextSender = address(0)` ⇒ **the override is not in effect right now**. `ContextSet(address)` count over the 50,001-block window = **0**. Over the same window `WithdrawRequestUpdated` = **2** — the path is *used*, which is the end-to-end falsifier in §5.

INFERRED: the holder-less role 5 makes `setupContext`/`clearContext` uncallable, which makes **only the delegated-attribution feature** dead (a contract cannot `requestShares` on another account's behalf). It makes **the request-withdrawal path live**, not inert. Rule 206's corollary stands, with its sign corrected: a holder-less role is a reachability fact about *that function*, never about its neighbours — an inherited fallback can turn "no permission" into "default behaviour".

---

## 4. M-619 (OBSERVED) — the deployed state machine, read from the manager's own getters at 26,762,456

| getter | value | reading |
|---|---|---|
| `getWithdrawWindow()` | **259,200** | 3 days exactly |
| `getRequestFee()` | **7,368,655,560,654,280** | 0.736866 % (1e18 = 100 %) |
| `getWithdrawFee()` | **7,368,655,560,654,280** | **identical to the request fee** |
| `getLastReleaseFundsTimestamp()` | **1,798,647,396** | `2026-12-30T16:16:36Z` |
| `getSharesToRelease()` | **0** | nothing outstanding |
| `getPlasmaVaultAddress()` | `0xb8a451107a9f87fde481d4d686247d6e43ed715e` | the stETH AM vault |
| code size | **8,872 B** | = s140 (no impl drift) |
| first block with code | **23,617,599** | binary search on `eth_getCode` |

`L4` census over `[26,712,454, 26,762,456]` (**50,001 blocks**, 0 failed chunks, **68 events**):
`WithdrawFeeUpdated = 32`, `RequestFeeUpdated = 32`, `ReleaseFundsUpdated = 2`, `WithdrawRequestUpdated = 2`, `WithdrawWindowLengthUpdated = 0`, `ContextSet = 0`, `ContextCleared = 0`.

INFERRED: the two fee knobs move **in lockstep (32/32)**, which is why their two getters are currently bit-identical — in practice they are one operator decision, not two. 32 fee moves in ~7 days vs **0** in the last 93 blocks is the standing record of s130/s153, not a contradiction: fee setting is bursty.

---

## 5. M-620 (OBSERVED) — the complete lifecycle, witnessed: request → release → withdraw, reconciling to **0 wei**

Four events, all from the manager, decoded from raw `data` (`L4b PAYLOADS 4`), with block timestamps measured:

| block | UTC | event | payload |
|---|---|---|---|
| 26,744,252 | 2026-12-30T16:16:35Z | `WithdrawRequestUpdated` | account `0xf9039d4f…10c4`, **shares = 2,323,007,946,566,498,132**, end = **1,798,906,595** |
| 26,744,304 | 2026-12-30T16:26:59Z | `ReleaseFundsUpdated` | releaseTimestamp = **1,798,647,396**, sharesToRelease = **2,323,007,946,566,498,132** |
| 26,744,468 | 2026-12-30T17:00:11Z | `ReleaseFundsUpdated` | releaseTimestamp = 1,798,647,396, **sharesToRelease = 0** |
| 26,744,468 | 2026-12-30T17:00:11Z | `WithdrawRequestUpdated` | same account, **shares = 0**, end **unchanged** 1,798,906,595 |

Reconciliation, all exact:
* window: `1,798,906,595 − 1,798,647,395 = 259,200` **exactly** the live `getWithdrawWindow()` ⇒ the request's `endWithdrawWindowTimestamp` is `requestTimestamp + window` to the second (`updateWithdrawRequest`, `block.timestamp.toUint32() + window`).
* `requestTimestamp = 1,798,906,595 − 259,200 = 1,798,647,395` = the request block's own timestamp ⇒ the request was made in the first second of its window.
* **releaseTimestamp = requestTimestamp + 1** = `1,798,647,396`. `_canWithdrawFromRequest` requires the **strict** `requestTimestamp_ < releaseFundsTimestamp_`, so this is the **tightest possible** release that covers the request (boundary margin **1 s**), and it is **623 s in the past** relative to its own block (the `releaseFunds` guard is `timestamp_ < block.timestamp`).
* released amount == requested amount **exactly** (`2,323,007,946,566,498,132`), and the release is then reduced to **0** in the same tx that zeroes the request ⇒ **no residual**, and `getSharesToRelease() = 0` today agrees.
* withdraw happened at 1,798,650,011 ∈ `[1,798,647,395, 1,798,906,595]` ⇒ inside the window.
* the request's `endWithdrawWindow` surviving the zeroing is exactly `decreaseSharesFromWithdrawRequest` (which rewrites `shares` only) — the source, the event shape and the storage read agree.

UNKNOWN (not measured, not inferred): whether the requester's `shares_` was recorded net of the request fee (the event shows the recorded value; the caller's input is not in the log), and whether the 1-second release margin is produced by the protocol's own relayer code or chosen by the operator operationally.

---

## 6. M-621 (HYPOTHESIS, new, cheap, **not** a candidate) — the release covers by *timestamp*, and requests are free, so the coverage interval is wider than the tx

Because the release is stamped `requestTimestamp + 1` while the release **tx** lands 623 s later, and because `requestShares` is `external` **without `restricted`** (OBSERVED, L2: `restricted=0`) and records a **free-form** `shares_` with **no balance check and no escrow** (`updateWithdrawRequest` only writes `{shares, end}`), any account that submits a request inside `[releaseTimestamp, releaseTxTime]` also satisfies `requestTimestamp < releaseFundsTimestamp` and can claim from the same `sharesToRelease` pool. `decreaseSharesToRelease` reverts below zero, so the exposure is bounded by the released amount, and the claimer must actually own and burn vault shares ⇒ **queue-jumping / capacity griefing, not theft**, and both contracts are out of scope.
FALSIFIER (one bounded measurement, not armed): read the out-of-scope `PlasmaVault._withdraw`/`maxWithdraw` body at `0xb8a4…715E` and check whether `canWithdrawFromRequest` is the *only* gate between a request and an instant withdrawal. Until that is read, this stays a hypothesis (rules 130/204).

---

## 7. Verdict

**NOT PAYABLE. S28 stands.** Every quantity in this tick is (a) an **out-of-scope** dependency's verified source and own getters, (b) its event log, or (c) the timing of its own two transactions. No in-scope (AMM treasury / storage / router / ipUSDT) state was read as a consequence of it, and no in-scope mechanism changed.

What the tick buys: the record's last named open seam of the source family is now **decided, not deferred** — M-615 falsified by three lenses and contradicted by a live end-to-end witness, and the request/release arithmetic is pinned exactly (window to the second, release margin to the second, shares to 0 wei).
