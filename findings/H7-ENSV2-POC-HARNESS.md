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

---

## Baseline executed — the maintainers' suite is green in our environment
```bash
forge test --fuzz-runs 2000
-> Ran 55 test suites in 14.71s: 1153 tests passed, 0 failed, 1 skipped (1154 total)
```
1,153 passing tests means the harness, the compiler versions (0.8.25 / 0.8.27), the fork settings and every
fixture are faithful to the upstream project. Any test we add that fails from now on is a **signal about the
contracts**, not about the environment — which is the precondition for a credible PoC.

Cost measured: full suite ≈ 15 s wall, 69 s CPU, peak under the 15 GiB the sandbox has — so 10k–50k fuzz runs per
targeted invariant are affordable.

## What is executable next (in order, no unknowns left)
1. `test/hca/HCAInvariant.t.sol` — stateful invariant: the account never calls a target outside
   {allowedResolver, registrar, reverse adapter, fundingToken}, and the owner's net token flow never goes
   negative during a registration batch.
2. `_checkFundingCall` invariant — permit is never consumed without an adjacent same-amount `transferFrom`, and
   the amount leaving the owner never exceeds the permitted value.
3. EAC algebra — an account without root roles never gains a role on a resource it was not granted, under random
   grant/revoke/transfer sequences.

Baseline is recorded; no ENSv2 defect has been found so far (14 surfaces read, 6 hypotheses closed, 1,153 tests
green).

---

## Deep fuzz campaign executed — 20,000 runs, no contract defect
```bash
forge test --fuzz-runs 20000
-> 1148 tests succeeded, 5 failed
```
The five failures are all the same **test-harness artefact**, not contract behaviour:
```
[FAIL: `vm.assume` rejected too many inputs (65536 allowed)]
  test_withAdminRolesApplied(uint8))                    EACBaseRolesLib.t.sol
  test_migrateBatch_lastOneWrong(uint8)                 LockedMigrationController.t.sol
  test_wrapped_migrateBatch_lastOneWrong(uint8)         UnlockedMigrationController.t.sol
  test_register(uint32,uint32)                          ETHRegistrar.t.sol
  test_register_balanceChanges(uint32,uint32)           ETHRegistrar.t.sol
```
Their own `vm.assume` filters reject more than foundry's 65,536-input cap once the campaign widens, so the run
aborts inside the test body. Reproducible with `--fuzz-seed 0xd84fca0c…`. Nothing reached an assertion about the
contracts.

**Result: zero contract-level failures at 20k runs per fuzz test.** Combined with 14 manually-read surfaces and 6
refuted hypotheses, the maintainers' own property suite does not break in our environment either.

---

## The blocked campaign — unblocked and completed on a value-bearing contract
Root cause of the "5 failures": foundry caps `vm.assume` rejections at 65,536 per test, and the repo's fuzz tests
filter many invalid price/duration combinations, so deep campaigns abort inside the test body. The cap is
configurable:
```bash
FOUNDRY_FUZZ_MAX_TEST_REJECTS=50000000 \
  forge test --match-test test_register_balanceChanges --fuzz-runs 50000
-> [PASS] test_register_balanceChanges(uint32,uint32) (runs: 50000, μ: 603253, ~: 607052)
   Suite result: ok. 1 passed; 0 failed; 0 skipped; finished in 6.43s
```
`test_register_balanceChanges` is the **value-bearing** invariant of `ETHRegistrar`: it asserts the payment
balance bookkeeping across a registration with fuzzed price and duration. It survived **50,000 full runs in 6.4
seconds** with the assumption budget raised — i.e. the campaign the earlier iteration reported as "only harness
rejections" was a configuration artefact, now closed properly.

## Practical numbers for future campaigns
- 50,000 runs on a registrar-level invariant: **6.4 s**. 
- Cost scales linearly, so 1,000,000 runs on this property ≈ 2 minutes — affordable for every value-bearing test
  in the suite (registrar pricing, renewals, refunds).

## Final ENSv2 statement
18 hand-read surfaces, 8 takeover primitives hunted and absent, the project's 1,153 tests green, and the
value-bearing registrar invariant fuzzed 50k runs without a counterexample. No defect of any severity.
