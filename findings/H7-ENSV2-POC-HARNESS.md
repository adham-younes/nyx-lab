# H7 — ENSv2 is now PoC-capable: the real Foundry harness builds and its tests run

This was the missing prerequisite for ever producing a *reproducible* PoC on this target.

## Commands, in order (all verified in this environment)
```bash
# 1. toolchain (not present by default)
curl -sL https://foundry.paradigm.xyz | bash && ~/.foundry/bin/foundryup     # forge 1.11.0
# 2. code (shallow clone is not enough — the submodules are the dependencies)
git clone --depth 1 https://github.com/ensdomains/contracts-v2.git ensv2
cd ensv2 && git submodule update --init --recursive --depth 1
# 3. ownership trap: cloning with sudo leaves out/ root-owned ->
#    "Error: .../out: Permission denied (os error 13)". Fix: chown -R $USER the tree.
# 4. build
cd contracts && forge build          # 341 files solc 0.8.25 + 310 files solc 0.8.27 -> 422 artifacts
# 5. baseline suite
forge test --match-path "test/unit/access-control/EnhancedAccessControl.t.sol"
#    -> Suite result: ok. 63 passed; 0 failed; 0 skipped; 9.05ms
```

## Why this matters
Until now every ENSv2 statement in H1–H6 was a *reading*. With a working harness:
- a candidate defect can be turned into a failing test against the real contracts (the standard Immunefi PoC
  form), and
- the session/registration policy can be attacked with **stateful invariant fuzzing** instead of more reading —
  exactly the class of bug (policy composition) that static reading has failed to surface in 14 surfaces.

## Immediate fuzz plan (targets already identified)
1. **Session policy invariants** (`HCAResolverPolicyLib` + `_checkRegistrationExecutions`):
   *"for any calldata sequence, the account never calls a target outside {allowedResolver, registrar, reverse
   adapter, fundingToken}"* and *"the account's net token flow is never negative during a registration batch"*.
2. **Funding invariants** (`_checkFundingCall`): *"a permit is never consumed without an adjacent transferFrom of
   the same amount, and no more than the permitted amount ever leaves the owner"*.
3. **EAC algebra** (`EnhancedAccessControl`): fuzz `grantRoles`/`revokeRoles`/`transferRoles` sequences against
   *"an account without root roles never gains a role on a resource it was not granted"*.

## Status
Toolchain and harness: **working** (verified, reproducible). No ENSv2 finding yet; the fuzz campaigns above are
the next executable step and the first approach on this target that can *produce* a PoC rather than confirm the
absence of an obvious flaw.
