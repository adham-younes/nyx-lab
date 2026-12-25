# H1 — ENSv2 HCA validator: entry points mapped, first two guards verified

## Module shape (`src/hca/`, 2,083 lines)
`HCAOwnerAndSessionValidator` (1,058) is the ERC-7579 validation module for a Hybrid Contract Account.
Two external entry points only:

| entry | gate | what it authorises |
|---|---|---|
| `isValidSignatureWithSender(sender, hash, data)` | `sender != INTENT_EXECUTOR -> CallerNotIntentExecutor` | ERC-1271. `data.length == SIGNATURE_LENGTH` -> plain owner ECDSA against `ownerAndSessionNonce().owner`; otherwise -> a fixed session envelope |
| `validateUserOp(userOp, userOpHash)` | `userOp.sender != msg.sender -> VALIDATION_FAILED` | ERC-4337 owner signature via `HCASignatureLib.isValidUserOpSignature` |

`_validateFixedSession` dispatches on `data[0]` to exactly two modes (`PERMIT2_ENABLE`, `REFUND_ENABLE`) and
reverts `InvalidSessionData` otherwise — no default-open branch.

## Guards read and judged sound
1. **`_checkGasRefund(proof, gasRefund)`** — a session may only be reimbursed if
   `token == proof.refundToken && exchangeRate != 0 && exchangeRate <= maxRefundExchangeRate &&
    refundAmount != 0 && refundAmount <= maxRefundAmount && gasOverhead <= maxRefundGasOverhead`, with a
   dedicated zero-token branch that forbids any rate/overhead. The packed `overhead` word is split as
   `amount = overhead >> 128`, `gas = uint128(overhead)`. Every field the executor controls is bounded by a
   value the owner signed. **sound.**
2. **`_sessionAuthorizationSalt`** — the reusable multi-chain authorisation is a keccak over
   `(sessionNonce, validUntil, resolver, refundToken, maxRefundExchangeRate, maxRefundGasOverhead,
   maxRefundAmount)`; every economically relevant term is inside the hash, so a session cannot be re-pointed at
   a different resolver, token or cap without invalidating the owner's signature. **sound.**

## Next, in order (each a candidate for a payable finding)
1. `_validatePermit2SessionEnable` / `_validatePermit2Destination` / `_singleChainDigest` (333–562) — Permit2
   route binding and the multi-chain replay domain.
2. `_checkFundingCall` (893) and `HCAFundingSessionValidator` (615) — funding must never release more than it
   locked, and the funding session must not outlive `validUntil`.
3. `_decodeSessionEnableProof` (845) — the tail-length arithmetic that decides where `packedSessions` and
   `ownerSignature` slices start (classic off-by-one surface in Solidity calldata parsing).
4. `_checkRegistrationExecutions` / `_checkResolverBinding` (627–800) — policy bypass via a crafted call.
5. Then `EnhancedAccessControl` census and `PermissionedRegistry`.

## Status
First pass only: entry points and two guards. No finding yet on ENSv2 — this is the starting baseline that a
later pass builds on. Nothing here is claimed as a vulnerability.
