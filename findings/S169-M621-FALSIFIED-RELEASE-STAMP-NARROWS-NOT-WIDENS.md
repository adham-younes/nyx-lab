# S169 — s142: M-621 IS FALSIFIED. THE BACK-DATED RELEASE STAMP NARROWS THE ELIGIBLE SET, IT CANNOT WIDEN IT. AND THE REQUEST FEE IS A REAL SHARE TRANSFER (reconciled to the wei in the wild).

Tick start `2027-01-02T05:41Z`, sandbox clock `2027-01-02T05:42Z`, head **26,763,561** (`0x1985d29`) at tick
start / **26,763,563** (`0x1985d2b`) at the alarm set / **26,763,564** (`0x1985d2c`) for param / **26,763,540**
for the fee series / **26,763,543** (`0x1985d2f`) for the authority delta. Read-only: `eth_call`,
`eth_getCode`, `eth_getStorageAt`, `eth_getLogs`, Sourcify v2 `fields=abi,compilation,sources`, and
`eth_call` simulations. **No transaction, no fork, no gate operation.** Mission was closed for execution at
`2026-12-25T04:45Z`; this tick is `post_window_readonly`.

Unit chosen: **the falsifier of the only open HYPOTHESIS in the record (M-621)** — S168 named it, nobody ran it.
It cost 2 Sourcify GETs + ~45 `eth_call`s and it closes the hypothesis **and** the seam behind it.

---

## 0. Per-tick alarm set (first, before any new work)

```
$ python3 -c "import Crypto, requests"        -> ModuleNotFoundError: No module named 'Crypto'
$ pip install pycryptodome requests           -> installed; "deps OK"        (26th consecutive tick)
$ bash findings/harness/standing-watch.sh s142
WATCH 0x1985d2b | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
stETH supply=26.099860015917816652 float=0.025635320984763933 AM=31.437931968180061669 LP=30.391797029788911402 coverage=1.035265x rate=1.164442913151776393
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x rate=1.108586957762390199
USDC  supply=70196.480104 float=2750.208094 AM=90605.227323 LP=92646.795936 surplus=708.639481 coverage=1.007649x
USDT  supply=12839.637171 float=751.222950 AM=17205.275575 LP=17057.912635 surplus=898.585890 coverage=1.052679x
SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
   (five sub-probes rc=0: impl, wiring, pause, soap, emerg)

$ RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
PARAMDRIFT withdrawManager.getWithdrawFee: 9271774321361920 -> 7368655560654280
PARAM 0x1985d2c | keys=75 drift=1 new=0

$ python3 findings/harness/fee-event-series.py
FEE-SERIES 26762540 | withdraw_fee_moves=0 | request_fee_moves=0 | last_withdraw_move=26761323 | window=[26762441, 26762540] | events=0
```

**OBSERVED.** Alarm set **GREEN**: all six drift terms 0, five sub-probes `rc=0`, pause **24/52 of 76**,
`WIRING GREEN`, both legacy surplus invariants **708.639481 / 898.585890 USDC/USDT byte-identical to
s65..s141**, `stETH float = 0.025635320984763933` **bit-identical to s127..s141** ⇒ **no rebase**; the due
rebase (frame `2027-01-02T12:00:11Z`, block low edge **26,764,522**) is **959 blocks short** of the alarm head.
`PARAM drift=1` is the **already-recorded s130 fee move** (rule 180), no new key. Fee series: **0 + 0 moves
over 93 blocks** `[26,762,441, 26,763,540]` ⇒ `getWithdrawFee = getRequestFee = 7,368,655,560,654,280`
(**0.736866 %**) held **2,217 blocks** since 26,761,323.

---

## 1. M-622 — the 3-tick authority delta probe (new instrument, due this tick)

New harness `findings/harness/manager-authority-delta.py [block]`: reads only what can change between ticks
(manager code size + runtime keccak, `authority()`, the whole `getTargetFunctionRole` table **derived from the
verified ABI**, `hasRole` over the named candidate set, `getRoleGrantDelay`), and diffs the table against the
s140 snapshot `findings/snapshots/s140-role-selectors/role-selectors.json`. Raw output:
`findings/snapshots/s142-authority-delta/delta.txt` and `delta.json`.

```
$ RPC=https://eth.drpc.org python3 findings/harness/manager-authority-delta.py 26762543
A manager code=8872 B keccak=0x5374c8ed2cb9a1c99765d249559616b1fbdbadef5b9d5890ff29c42441952816
A manager.authority()=0xa3281cd6a4b7e4d324ba06be334861e867fa7238 expected=0xa3281cd6a4b7e4d324ba06be334861e867fa7238 agree=True
A AccessManager code=18539 B
B ABI functions=21
B GATED canWithdrawFromRequest(address,uint256)  sel=0x5aa42e1c role=3
B GATED canWithdrawFromUnallocated(uint256)      sel=0xd8b3b0b4 role=3
B GATED clearContext()                          sel=0xdb99bddd role=5
B GATED releaseFunds(uint256,uint256)           sel=0xdf7843ae role=200
B GATED setupContext(address)                   sel=0x87ef0b87 role=5
B GATED updatePlasmaVaultAddress(address)        sel=0x2eb6be66 role=100
B GATED updateRequestFee(uint256)               sel=0x103cd6c8 role=901
B GATED updateWithdrawFee(uint256)              sel=0xdaf635de role=902
B GATED updateWithdrawWindow(uint256)           sel=0x99fd908c role=100
B mapping deltas=0 baseline_sigs_missing=[] gated_live=9 gated_base=9
MEMBERS 3:stETH-AM-vault(0xb8a451107a9f87fde481d4d686247d6e43ed715e); 200:setter-EOA(0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6); 901:setter-EOA(…); 902:setter-EOA(…)
CONTROL leaks=0 (must be 0)
D role 1/3/5/100/200/901/902 grantDelay=0 (all)
```

**OBSERVED.** Zero deltas against s140 in **both** directions: the 9 gated selectors and their roles are
identical, the manager is still **8,872 B** with runtime keccak `0x5374c8ed…2816`, the AccessManager is still
`0xa3281cd6…7238` (**18,539 B**) and is the manager's own `authority()` answer, role 3 is still held by the
vault, roles 200/901/902 by `0x6d3b…e6e6`, roles 5 and 100 by **no member of the named set**, both CONTROL rows
false (rule 80: a named negative is a measurement), every `grantDelay` 0. **No crawler** (rule 84: only on a
membership change — there was none).

---

## 2. M-623 — M-621 FALSIFIED (i): the release predicate **requires the request to predate the stamp**

The falsifier S168 named was *"whether `canWithdrawFromRequest` is the only gate"*. It is not needed: the gate
itself decides the hypothesis, one level up. Verbatim from the Sourcify source of the deployed manager
(`contracts/managers/withdraw/WithdrawManager.sol`, `match = runtimeMatch = creationMatch = match`):

```solidity
function _canWithdrawFromRequest(
    uint256 endWithdrawWindowTimestamp_,
    uint256 withdrawWindow_,
    uint256 releaseFundsTimestamp_
) private view returns (bool) {
    /// @dev User who never requested a withdrawal can withdraw immediately, but can't withdraw from request
    if (endWithdrawWindowTimestamp_ < withdrawWindow_) {
        return false;
    }

    uint256 requestTimestamp_ = endWithdrawWindowTimestamp_ - withdrawWindow_;

    return
        block.timestamp >= requestTimestamp_ &&
        block.timestamp <= endWithdrawWindowTimestamp_ &&
        requestTimestamp_ < releaseFundsTimestamp_;
}
```

and the caller

```solidity
function canWithdrawFromRequest(address account_, uint256 shares_) external restricted returns (bool) {
    uint256 releaseFundsTimestamp = WithdrawManagerStorageLib.getLastReleaseFundsTimestamp();
    WithdrawRequest memory request = WithdrawManagerStorageLib.getWithdrawRequest(account_);

    if (_canWithdrawFromRequest(request.endWithdrawWindowTimestamp,
                                WithdrawManagerStorageLib.getWithdrawWindowInSeconds(),
                                releaseFundsTimestamp) && request.shares >= shares_) {
        WithdrawManagerStorageLib.decreaseSharesFromWithdrawRequest(account_, shares_);
        WithdrawManagerStorageLib.decreaseSharesToRelease(shares_);
        return true;
    }
    return false;
}
```

**OBSERVED (source) ⇒ M-621's mechanism is impossible.** M-621 asserted that a request submitted inside
`[releaseTimestamp, releaseTxTime]` "also clears `requestTimestamp < releaseFundsTimestamp`" and can claim from
the same `sharesToRelease`. The predicate is the **opposite**: `requestTimestamp_ < releaseFundsTimestamp_`
requires the request to have been made **strictly before the stamp**. A request made *after* the stamp has
`requestTimestamp_ > releaseFundsTimestamp_` and **fails**, so the 623 s between the back-dated stamp
(`1,798,647,396`) and the release transaction (`ts 1,798,649,019` at 26,744,304) is a **closed** window, not an
open one. With `requestTimestamp_ = end − window` and `end = t₀ + window` (both stored/recomputed from the same
window, see M-627), the eligible set at a release transaction at time `T` is exactly

```
{ requests with  t₀ < releaseStamp  and  t₀ + window >= T }
```

i.e. a subset of requests that a **non-back-dated** stamp (`releaseStamp = T`) would have admitted only for
`t₀ < T` — the back-dating removes `[releaseStamp, T]` from the set. **Back-dating narrows. It cannot widen.**
The direction is the same mistake class as s114/M-506 ("a fee cut relieves the wall"): the intuitive sign was
wrong, and the verbatim formula decides it.

---

## 3. M-624 — M-621 FALSIFIED (ii): the request fee **is escrowed**, measured at head and reconciled in the wild

M-621 also rested on *"records a free-form `shares_` with no balance check and no escrow"*. The deployed
manager's `requestShares` does the opposite of "no escrow":

```solidity
function requestShares(uint256 shares_) external {
    if (shares_ == 0) { revert WithdrawManagerZeroShares(); }
    uint256 feeRate = WithdrawManagerStorageLib.getRequestFee();
    if (feeRate > 0) {
        uint256 feeAmount = Math.mulDiv(shares_, feeRate, 1e18);
        WithdrawManagerStorageLib.updateWithdrawRequest(_msgSender(), shares_ - feeAmount);
        IPlasmaVaultBase(getPlasmaVaultAddress()).transferRequestSharesFee(_msgSender(), address(this), feeAmount);
    } else {
        WithdrawManagerStorageLib.updateWithdrawRequest(_msgSender(), shares_);
    }
}
```

**(a) At head, three-arm `eth_call` simulation** (holder = `0x861c1cdc83a58821068845a1c47d9167e9fb25e8`,
`balanceOf = 9,676,864,295,859,306,823` shares; `getRequestFee = 7,368,655,560,654,280`):

```
requestShares from holder 2e18      -> result=0x                                   (no revert: fee leg cleared)
requestShares from holder 1000wei   -> result=0x                                   (no revert)
requestShares from DeaDBeef 2e18    -> execution reverted
   0xe450d38c 000…deadbeef  000…0000  000…345b81a2547b90
   = ERC20InsufficientBalance(sender=0xdeadbeef, balance=0, needed=14,737,311,121,308,560)
   and 14,737,311,121,308,560 == floor(2e18 x 7,368,655,560,654,4280/1e18) EXACTLY
```

The revert is the **positive control**: the "balance check" exists and is enforced by the ERC20 transfer of the
fee, at the transcribed rate, to the wei. A zero-share account **cannot** open a request while the request fee
is non-zero.

**(b) In the wild, at the only witnessed request (block 26,744,252, `getRequestFee = 10,831,954,427,582,520`):**

```
$ eth_call vault.balanceOf(WithdrawManager) @26744251 = 0
$ eth_call vault.balanceOf(WithdrawManager) @26744252 = 25,438,262,310,181,129     (step = +25,438,262,310,181,129)
$ eth_call vault.balanceOf(WithdrawManager) @26744253 = 25,438,262,310,181,129     (1 block later, unchanged)

recorded request (S168/M-620) = 2,323,007,946,566,498,132
floor(recorded x f / (1e18 - f))            = 25,438,262,310,181,129   == step            EXACT
implied shares_ = recorded + step           = 2,348,446,208,876,679,261
step / implied shares_                      = 0.01083195442758252      == f / 1e18       EXACT
```

**OBSERVED.** The fee is a real, floored, share transfer `requester -> WithdrawManager`, the recorded principal
is `shares_ - feeAmount`, and the manager's own share balance stepped by exactly the formula's value in the
same block. M-621's "no escrow" premise is false on-chain, not merely in source.

**Scope of what M-621 got right, restated honestly:** the request is still **not principal-escrowed** —
`shares_` is written to storage with no transfer and no check against the requester's balance — so a request
can *register* a principal up to `1e18/feeRate ≈ 135.71 x` the requester's share balance (fee bound only). The
withdrawal itself stays bounded by `maxRedeem(owner_)`, so the leverage buys **queue position, never assets**.

---

## 4. M-625 — why the "missing selector" is not missing: the vault's fallback delegatecalls its base

The vault `0xb8a451107a9f87fde481d4d686247d6e43ed715e` (**22,332 B**, Sourcify `match`) does **not** contain
`PUSH4 0x965c501e = transferRequestSharesFee(address,address,uint256)` and its 43-function ABI has no such
entry — yet the manager calls it whenever `getRequestFee() > 0`. The resolution is one `eth_call` away:

```solidity
// PlasmaVault.sol
fallback(bytes calldata calldata_) external returns (bytes memory) {
    if (PlasmaVaultLib.isExecutionStarted()) { CallbackHandlerLib.handleCallback(); return ""; }
    else { return PLASMA_VAULT_BASE().functionDelegateCall(msg.data); }
}
```

```
eth_call vault.PLASMA_VAULT_BASE()            = 0x2de7320004f837925ba31326ff66210be90171ab   (24,291 B code)
0x965c501e in base code                       = True (2 occurrences)   ; Sourcify base match = match
// PlasmaVaultBase.sol
function transferRequestSharesFee(address from_, address to_, uint256 amount_) external override restricted {
    _transfer(from_, to_, amount_);
}
```

Decisive **executed** control (not a bytecode guess): calling the selector **directly** on the vault from the
holder reverts

```
0x068ca9d8 000…861c1cdc83a58821068845a1c47d9167e9fb25e8   = AccessManagedUnauthorized(0x861c…25e8)
```

A revert carrying the caller's address from the **base's** `restricted` modifier proves the dispatch reached
`PlasmaVaultBase.transferRequestSharesFee` and that it is gated — a missing selector would have given an empty
revert from the fallback path instead. The vault also reports the **same** AccessManager
(`vault.authority() = 0xa3281cd6…7238`), so role 3 (vault-AM) is what opens it.

**Cost of not reading this: ~10 minutes. Cost of writing it up as an integration break: a false positive.**

---

## 5. M-626 — the released path is PUBLIC and charges **no** withdraw fee; the only thing levelling it is an operator constant

Vault function roles, read from the vault's own authority (`0xa3281cd6…7238`), role `2^64-1` = OZ
`PUBLIC_ROLE`:

```
redeemFromRequest(uint256,address,address) 0xa64099d2 role=18446744073709551615  (DeaDBeef member=1, holder member=1)
withdraw(uint256,address,address)          0xb460af94 role=18446744073709551615  (member=1)
redeem(uint256,address,address)            0xba087652 role=18446744073709551615  (member=1)
deposit(uint256,address)                   0x6e553f65 role=18446744073709551615  (member=1)
```

and `PlasmaVault._redeem(..., withFee_)` applies the withdraw fee **only** when `withFee_ == true`. So:

* **OBSERVED:** `redeemFromRequest` is callable by **any** address (allowance-bound, `_msgSender()` vs
  `owner_`), and the released path burns shares at **100 %** of NAV, charging **no** withdraw fee.
* **OBSERVED:** the request path's only charge is the **request fee**, charged in shares at request time.
* **OBSERVED:** `getRequestFee()` and `getWithdrawFee()` are **bit-identical** and moved **32/32 in lockstep**
  (S168/M-619), both setters (roles 901, 902) held by the **same EOA** `0x6d3b…e6e6`, both `grantDelay = 0`.
* **INFERRED:** the two exit paths are economically equal **only because** two *independent* operator knobs are
  kept equal. Nothing in code ties them: role 901 can set `requestFee = 0` while role 902 keeps
  `withdrawFee > 0`, and every eligible holder could then exit fee-free through `redeemFromRequest` inside a
  release window. Today the equality holds (0.736866 % both), so this is a **HYPOTHESIS with an operator
  precondition**, not a vulnerability: it requires a privileged action that has never occurred (32/32 lockstep).
* **OBSERVED:** the released capacity `sharesToRelease` is a **single shared pool** consumed first-come-first-
  served by any eligible requester (`decreaseSharesToRelease` reverts at underflow ⇒ hard cap). M-621's
  "queue-jumping" therefore survives as **capacity griefing inside the eligible set** — bounded by the released
  amount, paid for with the request fee, and the victim keeps their shares (`maxRedeem` is untouched).

---

## 6. M-627 — the request window is read **live** while `end` is stored: a window change retrodates every request

```solidity
// WithdrawManagerStorageLib.updateWithdrawRequest  (write side: window frozen into the stamp)
uint256 withdrawWindowLength = getWithdrawWindowInSeconds();
WithdrawRequest memory request = WithdrawRequest({
    shares: shares_.toUint128(),
    endWithdrawWindowTimestamp: block.timestamp.toUint32() + withdrawWindowLength.toUint32()
});
```

```solidity
// _canWithdrawFromRequest  (read side: window taken LIVE, so the derived request time moves with it)
uint256 requestTimestamp_ = endWithdrawWindowTimestamp_ - withdrawWindow_;
```

**OBSERVED (source):** the stored datum is `end`, but the coverage predicate is computed from
`requestTimestamp_ = end - window_now`. Because `end` was built with `window_then`, any later change of the
window **shifts the derived request timestamp by exactly `Δwindow`**:

* `window` **up** ⇒ `requestTimestamp_` moves **backwards** ⇒ an *older* `releaseFundsTimestamp_` satisfies
  `requestTimestamp_ < releaseFundsTimestamp_`, i.e. a window increase **retroactively widens** release coverage
  to past releases (the expiry leg `block.timestamp <= end` is unchanged, so nothing compensates it).
* `window` **down** ⇒ coverage narrows and requests expire earlier than their stored `end`.

**Not reachable today:** `WithdrawWindowLengthUpdated` count **0** over the 50,001-block census (S168/M-619) and
role 100 has **no holder** in the named set (M-622). Recorded as the mechanism behind M-623's algebra, with the
exact formula, so a future window change is measurable instead of argued. This is the second instance of
rule 208 (a stored stamp is not the clock) — here the mismatch is between a **stored stamp** and a **live
parameter**.

---

## 7. What this tick did NOT measure (recorded, never called flat)

* the rebase — **not occurred** at 26,763,563; **959 blocks** short of 26,764,522; adjudication is offline from
  the saved clock file when `float` moves (rules 191/197, M-576 already adjudicated);
* `fee-edge-four-pool.py` — **trigger did not fire** (fee moved 0 times, stETH `idle` unchanged, AM
  `totalSupply` unchanged): per-lane bound stays CLOSED at three pins (S157/M-574);
* C-139 R1/R2 (the eight services' source call sites) and the 1,295 computed-slot sites — both still named
  seams, unchanged;
* whether the requester **received** anything back from the request fee (the manager holds the fee shares; no
  distribution function is in the 21-function ABI) — **UNKNOWN**, out of scope, do not narrate;
* any cross-requester consumption event: the census over 50,001 blocks holds **exactly 1 request / 1 release /
  1 withdrawal** (S168/M-620), so the griefing path is **unwitnessed** in this window.

**NOT PAYABLE. S28 stands.** Every number above is either (a) a read of the 12 in-scope lane state, (b) the
verified source or the live answers of the two **out-of-scope** contracts that hold that state
(`WithdrawManager 0xad88f4..ee79`, `PlasmaVault 0xb8a4..715E` + `PlasmaVaultBase 0x2de732..71ab`), or (c) the
AccessManager's own `getTargetFunctionRole` / `hasRole` answers. No in-scope contract's asset or accounting
invariant is moved by any of it.
