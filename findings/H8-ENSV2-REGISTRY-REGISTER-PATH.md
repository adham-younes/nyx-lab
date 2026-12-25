# H8 — ENSv2 PermissionedRegistry: register path

## Mapping (718 lines, `src/registry/PermissionedRegistry.sol`)
`hasRoles(anyId, …)` is **not** EAC inheritance — it converts the id to a per-name resource and does a single
lookup: `super.hasRoles(getResource(anyId), roleBitmap, account)`. Combined with H5 (`_effectiveRoles` = root ∪
exact resource, no traversal), every name is an isolated authorisation domain.

Public write entry points and their guards:

| function | guard |
|---|---|
| `setURI` | `onlyRootRoles(ROLE_SET_URI)` |
| `setParent` | `onlyRootRoles(ROLE_SET_PARENT)` |
| `register(label, owner, registry, resolver, roleBitmap, expiry)` | delegates to `_register(..., checkRoles: true)` |
| `unregister(anyId)` | `_checkExpiryAndTokenRoles(anyId, ROLE_UNREGISTER)` — expiry **and** token role on that name |
| `renew(anyId, newExpiry)` | role-gated (same helper family) |
| `grantRoles` / `revokeRoles` | per-name, via EAC on the derived resource |

## `_register` — the takeover-critical branch
```solidity
if (_isExpired(entry.expiry)) {
    if (checkRoles) _checkRoles(ROOT_RESOURCE, ROLE_REGISTRAR, msg.sender);
    if (owner == address(0) && roleBitmap != 0)
        revert EACCannotGrantRoles(ROOT_RESOURCE, roleBitmap, msg.sender);   // strict
```
An **expired** name can only be re-registered by a holder of the root `ROLE_REGISTRAR` role, and the call cannot
mint roles onto a zero owner — so the "revive an expired name and hand yourself its roles" pattern is closed.

## Still to read (the remaining takeover surface)
The **non-expired** branch of `_register` (what permits registering over a live entry — presumably a
`ROLE_REGISTER_RESERVED`-style check and a reservation test), plus `_update` (522) for transfer semantics and
`renew`'s price interaction. That is now the single remaining takeover question in this contract.
