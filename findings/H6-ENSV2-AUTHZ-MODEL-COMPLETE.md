# H6 — ENSv2 authorisation model, fully resolved (the last open question closed)

## Correction to the earlier framing: roles are keyed on the **argument**, not the name
The resolver's own documentation states the exact check for a setter:
```
setText(<name>, "key", <value>) checks, for ROLE_SET_TEXT:
  1. resource("key")     -> permission for that key only
  2. ROOT_RESOURCE       -> permission for any key
```
and the modifier confirms it is a single lookup, no traversal:
```solidity
modifier onlyRoles(uint256 resource, uint256 roleBitmap) { _checkRoles(resource, roleBitmap, msg.sender); _; }
modifier onlyRootRoles(uint256 roleBitmap)               { _checkRoles(ROOT_RESOURCE, roleBitmap, msg.sender); _; }
```
So there is no "child-name role walk" to break: grants are per *record argument* (text key, coin type, content
type, interface id) or global via root. My earlier worry — that a session might climb from a child name to a
parent — does not apply, because names are never the resource.

## What then prevents a session from writing another party's records?
Not the role check — the **deployment topology**:
1. The resolver is a **per-account proxy**: `resolverAddress(account, salt, factory, proxyLogic)` is derived from
   the HCA address and a caller-bound salt, and `checkDeployment` (H3) requires byte-exact calldata equal to
   `deployProxy(implementation, salt, initialize(grants, calls))` at exactly that derived address.
2. A name resolves through the resolver recorded for it in the registry. Another party's name points at **their**
   resolver, so a record written inside this HCA's resolver is invisible to it.
3. The HCA's session can only call the resolver bound to the session (H3), and only inside its own resolver, with
   `linkToNode` restricted to that same instance.

So the security property is: *writes are argument-authorised, and instance-isolated.* Both halves are enforced in
different contracts, and each is fail-closed.

## ENSv2 after 14 surfaces — no finding
Entry points · gas refund · session salt · calldata decoder · Permit2 destination · multichain auth · funding call ·
funding validator · registration policy · resolver multicall · resolver deployment binding · resolver setters ·
EAC role algebra · authorisation model (this pass).

**Six hypotheses refuted** (refund inflation, session replay, multicall pivot, foreign-name write, ancestor
escalation, role-walk escape). Remaining unread: `PermissionedRegistry` (718), `_validateFundingClaim` /
`_validateFundingOperation` bodies (~170), `rewards`-equivalent plumbing.

## Note for the operator
Nothing in ENSv2 has produced a defect in 14 surfaces. The remaining 890 lines are the least exposed part of the
system (registry bookkeeping and claim decoding already covered at the boundary). If the next pass also comes back
clean, the honest conclusion is that this target requires a different approach — fuzzing/invariant testing against
the Foundry harness rather than further manual reading.
