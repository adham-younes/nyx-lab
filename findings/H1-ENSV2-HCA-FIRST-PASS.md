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

---

## Second pass — calldata decoding and Permit2 binding (read line by line)

### `_decodeSessionEnableProof(data, tailLength)` (845–888) — **sound**
Every slice is preceded by a length check that dominates it:
```solidity
if (data.length <= proofOffset + _SESSION_PROOF_BASE_LENGTH + tailLength) return (…, 0);
uint256 chainCount = uint8(data[proofOffset + HEADER - 1]);          // <= 255
uint256 signatureOffset = sessionsOffset + chainCount * AUTHORIZATION_ENTRY_LENGTH;
proofEnd = signatureOffset + HCASignatureLib.SIGNATURE_LENGTH;
if (proofEnd + tailLength >= data.length) return (…, 0);             // strict, conservative
packedSessions  = data[sessionsOffset:signatureOffset];
ownerSignature  = data[signatureOffset:proofEnd];
```
`chainCount` is an attacker-controlled byte that scales `signatureOffset`, but the computation happens **before**
any slice and the failure mode is a zeroed `proofEnd` (callers must reject), not an out-of-bounds read. The proof
fields (fixed 109-byte layout) all sit below `proofEnd`, which the check has already proven in range. No
off-by-one, no unchecked arithmetic that reaches a slice.

### `_validatePermit2Destination(...)` (508–558) — **sound**
Cross-chain legs must satisfy, in one place: `sourceChainId != 0 && sourceChainId != block.chainid`;
`claimData.length == CLAIM_DATA_LENGTH`; non-zero `claimData[0:20]`; two discriminator bytes == 1;
`claim.deadline >= now`; `claim.fillExpiry >= now`; `claim.recipient == msg.sender`;
`claim.targetChainId == block.chainid`; `tokenOut != 0`; `amountOut != 0`; ERC-1271 mode only;
`isBatchPaymentToken(operation.executions, claim.tokenOut)`; and finally **both**
`operationHash == claimData[346:378]` **and** `digest(claimData, claim, sourceChainId, PERMIT2) == expectedDigest`.
The operation executed is the operation hashed into the signed claim, and the claim is bound to the source chain
id and to this Permit2 address — a captured authorisation cannot be re-pointed at another chain, another
operation, or another recipient.

### `_validateMultiChainSessionAuthorization(...)` (483–506) — **sound**
Delegates to `HCASmartSessionLib.validateMultiChainAuthorization` and distinguishes `InvalidSelection` (malformed
selector -> `InvalidSessionData`) from any other non-`Valid` status (-> `InvalidSigner`). No path returns success
for an unknown status.

## Verdict of this pass
Three more surfaces read, all sound. No ENSv2 finding yet. Remaining queue unchanged and still the best leads:
`_checkFundingCall` (893) + `HCAFundingSessionValidator` (615 lines), `_checkRegistrationExecutions` /
`_checkResolverBinding` (627–800), then the `EnhancedAccessControl` census.
