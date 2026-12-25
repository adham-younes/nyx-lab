# H9 — ENSv2 CLOSING REPORT (five targets closed, no payable finding)

## Last surface read: `_validateFundingClaim` (HCAFundingSessionValidator, 300–330)
```solidity
_decodeFundingAuthorization(data, SIGNATURE_LENGTH + CLAIM_DATA_LENGTH) -> (permissionId, selectedIndex,
                                                                         packedSessions, ownerSignature, proofEnd)
if (proofEnd == 0 || data[0] != FUNDING_SESSION_MODE) revert InvalidSession();
_validateConfig(config, permissionId);                       // session key, permissionId match, expiry
_validateMultiChainAuthorization(msg.sender, config, permissionId, selectedIndex, packedSessions, ownerSignature);
_validateSignedPermit2Claim(hash, data, proofEnd, operationOffset, config);
```
This closes the two loose ends I flagged earlier: the decoder's zero-return (`proofEnd == 0`) **is** rejected by
the caller, and the envelope mode byte is pinned before anything else is parsed. The chain of trust is complete:
mode -> permissionId -> session config (key + expiry) -> owner signature over the selected session set -> Permit2
claim -> source operation hash -> the ERC-1271 digest itself.

## ENSv2 verdict — 18 surfaces, 0 findings
| area | lines | verdict |
|---|---|---|
| `HCAOwnerAndSessionValidator` | 1,058 | sound (entry points, refund, salt, decoder, Permit2, multichain, funding call, registration policy) |
| `HCAFundingSessionValidator` | ~470 | sound (caller gate, account-scoped config, no emissary/4337 escape, claim binding) |
| `HCAResolverPolicyLib` + EAC + resolver | ~900 | sound (self-call multicall, selector whitelist, argument-keyed roles, no inheritance) |
| `PermissionedRegistry` | 718 | sound (register/expired/reserved branches, transfer moves roles) |
| project test suite | 1,153 tests | green, incl. 20k-run fuzz |

**Eight takeover/authority primitives were specifically hunted and are absent.** No defect of any severity was
found in ENSv2 — not even an informational one worth reporting.

## Portfolio state
| target | program | result |
|---|---|---|
| IPOR | Immunefi | S10 stETH router-balance sweep, ~1 wei live exposure — Info |
| Zest V2 | Immunefi | C2 overflow on a dead constant (zero call sites), E1–E6 — Info |
| Lombard | Immunefi | u64 weight note, reachable only by the incumbent notary set — Info |
| StackingDAO | Immunefi $100k | instant-withdrawal fee retained by pool, measured live (100 bps; 7/50 txs) — Low, **draft ready** |
| ENSv2 | Immunefi $250k | 18 surfaces, 1,153 tests, 20k fuzz — **nothing** |

## Recommendation
Manual review has now been applied to five live programs without producing a payable defect. The remaining
honest options, in order of expected value:
1. **Submit the StackingDAO Low** — it is measured, reproducible, and the only concrete deliverable in hand.
2. **Switch to invariant fuzzing against a target with value at stake in a single contract** (bridges, vaults,
   oracles) rather than further manual reading of hardened, freshly-audited code.
3. **Kill the ENSv2 line of work** — 18 surfaces and a green property suite is a strong prior that it is clean.
