# H2 — ENSv2 funding paths (the surface where value actually moves)

## `_checkFundingCall` (HCAOwnerAndSessionValidator, 893–927) — **sound**
A funding pull must be exactly two adjacent executions:
```
[i]   permit(owner, spender, value, …)        arg0 == state.owner, arg1 == state.account, value != 0
[i+1] transferFrom(owner, to, amount)         arg0 == state.owner, arg1 == state.account, amount == value
```
Enforced: `callData.length == 4 + 7*32` for permit and `4 + 3*32` for the transfer (no trailing-data tricks);
`state.permitted` / `state.transferred` make each half single-use; `index != state.permitIndex + 1` rejects any
interleaving. Funds can therefore only travel **owner -> the HCA**, in one amount, once per policy evaluation.

## `HCAFundingSessionValidator` — **sound on every entry point**
| entry | behaviour |
|---|---|
| `isValidSignatureWithSender(sender, …)` | `sender != PERMIT2 && sender != INTENT_EXECUTOR -> UnauthorizedCaller`; the session config is read from `_sessions[msg.sender]`, i.e. **keyed by the account being funded**, so one account cannot borrow another's session |
| `verifyExecution(...)` | always reverts `InvalidSession()` — the emissary path is closed |
| `validateUserOp(...)` | always returns `VALIDATION_FAILED` — intent-only, no 4337 escape hatch |
| `_validateConfig` | `sessionKey != 0`, `permissionId` must match the installed one, `block.timestamp > validUntil -> SessionExpired` |

The session is a fixed envelope, single-purpose, account-scoped and time-boxed, and there is no code path that
releases funds the owner has not permitted.

## Verdict
The two funding surfaces are the ones a bug would have to break to steal user value, and both are closed:
money can only be pulled **from the owner into the HCA**, exactly the amount the owner signed, once per permit,
with the spender pinned to the account.

## Remaining queue
`_validateFundingClaim` / `_validateFundingOperation` bodies (300–470), `_checkRegistrationExecutions` /
`_checkResolverBinding` (627–800), `EnhancedAccessControl` (486) census, `PermissionedRegistry` (718).
No ENSv2 finding yet.
