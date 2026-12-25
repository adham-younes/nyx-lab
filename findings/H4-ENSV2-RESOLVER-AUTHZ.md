# H4 — ENSv2 resolver authorisation (the layer the session policy delegates to)

## Every record setter is role-gated
`PermissionedResolver` guards each write with a role on a resource derived from the name:
```
setABI        onlyRoles(resource(name), ROLE_SET_ABI)
setAddress    onlyRoles(resource(name), ROLE_SET_ADDRESS)
setData       onlyRoles(resource(key),  ROLE_SET_DATA)
setText       onlyRoles(resource(key),  ROLE_SET_TEXT)
setContenthash / setName / setInterface / linkToNode / linkToRecord   onlyRootRoles(…)
```
The contract documents the hierarchy it checks (name, then ancestors) and exposes
`hasRootRoles(ROLE_CAN_NAME, namer)` for the naming path.

## Resource derivation
```solidity
function resource(string calldata s) internal pure returns (uint256) { return uint256(keccak256(bytes(s))); }
function resource(uint256 x) … { keccak256(abi.encodePacked(x)) }
function resource(bytes4 x)  … { keccak256(abi.encodePacked(x)) }
```
Each resource is the keccak of the **exact** value supplied by the caller. That direction is safe by
construction: a caller cannot reach another party's resource without a keccak collision, so a crafted name
encoding cannot *grant* a role on someone else's name. The failure mode of a non-canonical encoding is a
lookup on a resource nobody holds, i.e. a revert on the caller's own action (fail-closed), not a privilege gain.

## Why this matters for the session policy
`HCAResolverPolicyLib` (H3) pins the session to one resolver and a closed selector whitelist but does not pin the
`name` argument. The defence is therefore exactly this layer: the HCA only holds roles on the names it registered,
so even if a session passes a foreign name to `setAddress`, the resolver's `onlyRoles` rejects it. The two layers
compose correctly — the policy layer cannot be used to reach a name the resolver will authorise.

## Open question carried forward
Whether the ancestor walk (`foo.bar.eth` -> `bar.eth` -> `eth`) can grant a session rights over a **parent** whose
resource the HCA does not hold. Answering it needs `EnhancedAccessControl.hasRoles` + the resolver's
`_checkRoles` walk, which are the remaining ~490 lines of this pair. Not claimed either way.

## Status
ENSv2: 12 surfaces read, all sound, **no finding**. Remaining: `EnhancedAccessControl` (486) + the role-walk in
`PermissionedResolverLib`, `PermissionedRegistry` (718), funding-claim bodies.
