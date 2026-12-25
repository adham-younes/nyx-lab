# H5 — ENSv2 EnhancedAccessControl role model (closes the escalation hypothesis)

## The decisive line
```solidity
function _effectiveRoles(uint256 resource, address account) private view returns (uint256) {
    return _getRoles(ROOT_RESOURCE, account) | _getRoles(resource, account);
}
function hasRoles(uint256 resource, uint256 roleBitmap, address account) public view returns (bool) {
    return _effectiveRoles(resource, account) & roleBitmap == roleBitmap;
}
```
Effective roles are **exactly** `root roles ∪ the roles held on that precise resource`. There is **no parent or
ancestor inheritance in the access-control core**. Two consequences:

1. Holding a role on a child resource can never confer a role on a parent — the "walk up the name" escalation I
   hypothesised is impossible at this layer. The failure mode of a resource the caller does not hold is a
   revert (fail-closed).
2. The only universal grant is a root role, and root roles are granted explicitly at resolver initialisation
   (`ROLE_CAN_NAME | ROLE_CAN_NAME_ADMIN` for the naming path; `ROLE_LINK` for the link setters). A universal
   grant is therefore visible and deliberate, not a side effect of a hierarchy.

## Composition with the session policy (H3) and the resolver (H4)
- The session policy pins the resolver address and a closed selector whitelist but not the `name` argument.
- The resolver derives the resource as `keccak256` of the exact supplied value and requires the role on it.
- The resolver instance itself is **per-account** (`resolverAddress(account, salt, factory, proxyLogic)` — a
  proxy derived from the HCA and a caller-bound salt), so even a root-gated `linkToNode` executed by this HCA can
  only create links inside this HCA's own resolver, which no other name resolves through.

Three layers, each fail-closed, and they compose: the session cannot name a foreign resource, cannot reach a
foreign resolver, and a link written by the account cannot affect a name that resolves elsewhere.

## Status — ENSv2 13 surfaces read, no finding
Entry points · gas refund · session salt · calldata decoder · Permit2 destination · multichain auth · funding call ·
funding validator · registration policy · resolver multicall · resolver deployment binding · resolver setters ·
EAC role model. Remaining: the resolver's per-name role walk (parent→child traversal used for subnames),
`PermissionedRegistry` (718), `_validateFundingClaim`/`_validateFundingOperation` bodies (~170).

## Honest assessment
Five successive hypotheses on ENSv2 (`refund inflation`, `session replay`, `multicall pivot`, `foreign-name write`,
`ancestor escalation`) were each refuted by reading the code that would have had to be broken. The contracts are
written defensively: every attacker-controlled field is bounded by an owner-signed value, every decoder checks
lengths before slicing, and every authorisation path fails closed.
