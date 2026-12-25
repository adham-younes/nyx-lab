# H3 — ENSv2 registration policy engine + resolver call policy

## `_checkRegistrationExecutions` (627–760) — read in full
Every execution must first satisfy `execution.value == 0` (no ETH leaves the account), then falls into exactly
one branch:

| branch | condition | what is enforced |
|---|---|---|
| funding | `target == fundingToken` and selector is `permit`/`transferFrom` | `_checkFundingCall` (adjacency + amount equality + single use) |
| commit | `selector == commit` | `_isAuthorizedRegistrar(target, state)` |
| register | `selector == register` | authorized registrar **and** `registrant == owner`, `subregistry == 0`, `resolver == allowedResolver`, plus the resolver must exist or be deployed in this same batch |
| resolver | `target == allowedResolver` | `_checkResolverCall(callData)` — target is pinned to the session's resolver |
| reverse | `target == DEFAULT_REVERSE_REGISTRAR_HCA_ADAPTER` | selector must be `setNameWithHCA` and `allowedResolver != 0` |
| otherwise | — | `ActionNotAllowed` |

The important negative property holds: the session **cannot** register a name to anyone but the owner, cannot
create a subregistry, cannot point the name at a resolver other than the one the owner bound to the session, and
cannot attach value. Every economically meaningful field of `register` is pinned.

## `HCAResolverPolicyLib.checkCall` (94–103) — the remaining open question
```solidity
bytes4 callSelector = HCAExecutionLib.selector(callData);
if (callSelector == IMulticallable.multicall.selector) {
    _checkCalls(abi.decode(HCAExecutionLib.callArgs(callData), (bytes[])));
    return;
}
if (!_isRecordSelector(callSelector)) revert ActionNotAllowed(address(0), callSelector);
```
Record setters are checked by selector, and a `multicall` is unwrapped and its inner calls are re-checked. The one
thing still to prove is what `_checkCalls` does with the inner entries: if the resolver's multicall is the
self-call form (`bytes[]`, resolver calling itself) this is airtight; if any accepted multicall form carries a
per-entry **target**, the policy must reject non-self targets explicitly, because otherwise a session could make
the session-bound resolver call an arbitrary contract. This is the single most promising remaining lead on
ENSv2 and the next thing to read (`HCAResolverPolicyLib._checkCalls`, lines 60–94).

## Status
ENSv2: 10 surfaces read, all sound, **no finding**. Queue: `_checkCalls` (60–94), `checkDeployment` (115–165),
`_validateFundingClaim`/`_validateFundingOperation` bodies, `EnhancedAccessControl` census (486),
`PermissionedRegistry` (718).
