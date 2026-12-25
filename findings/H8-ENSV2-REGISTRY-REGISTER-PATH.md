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

---

## Non-expired branch read — takeover is closed
```solidity
} else {                                        // entry NOT expired
    if (prevOwner != address(0))      revert LabelAlreadyRegistered(label);  // cannot overwrite REGISTERED
    else if (owner == address(0))     revert LabelAlreadyReserved(label);    // cannot overwrite RESERVED
    if (checkRoles) _checkRoles(ROOT_RESOURCE, ROLE_REGISTER_RESERVED, msg.sender);
    if (expiry == 0) expiry = entry.expiry;      // inherit the reservation's expiry
    roleBitmap |= ROLE_WAS_RESERVED;             // remembered on the token
}
```
Three states, three outcomes, no fourth path: a **live** name reverts; a **reserved** name can only be claimed by
a root `ROLE_REGISTER_RESERVED` holder; an **expired** name only by a root `ROLE_REGISTRAR` holder (previous
section). The "register over someone else's name" primitive does not exist in this contract.

## `_update` — transfer semantics sound
```solidity
if ((_getRoles(resource, from) & ROLE_CAN_TRANSFER_ADMIN) == 0) revert TransferDisallowed(tokenId, from);
else if (safe && !isOnlyAssignee(tokenId, UNEMANCIPATED_ROLE_BITMAP, from)) revert TransferUnsafeWithMultipleAssignees(…);
else if (amounts[i] > 0) _transferRoles(resource, from, to, false);
```
A transfer requires the transfer-admin role **on that name**, a *safe* transfer additionally requires `from` to be
the sole assignee of the unemancipated roles (so a name cannot be sold while co-admins remain attached), and the
roles are then moved `from -> to`. The seller does not retain control of what they sold.

## ENSv2 — 17 surfaces read, no finding
… plus the registry register/transfer paths above. The remaining unread code is the funding-claim bodies
(~170 lines) whose boundary checks are already covered by H2, and `renew`'s price plumbing.

**Takeover primitives checked and absent:** session escalation, foreign-name record write, multicall pivot,
ancestor role inheritance, expired-name revival, live-name overwrite, reserved-name claim without role, transfer
that leaves the seller in control.
