# NYX · 8-HOUR BUG-BOUNTY BLOCK — EXECUTION PLAN v1
Owner: agent (scope/target/strategy). Operator role: issue mission code, submit report.
Goal (binary): **a verified, reproducible finding on a live in-scope asset of a program that pays.**
Anything else = 0. No fabricated reports.

## Target selection (my call)
Primary: **IPOR** (Immunefi, no KYC, PoC required, Primacy of Impact, 13 ETH assets).
  Why: AMM/Treasury accounting + oracle pricing + storage/wallet separation = my strongest classes.
  Repo: IPOR-Labs/ipor-protocol (cloned, /opt/work/ipor-protocol); verify commit matches deployed proxies.
Backup A: Zest Protocol V2 (32 assets, Clarity/Stacks) — only if primary is dry; language risk accepted.
Backup B: fresh-launch Immunefi program with source in scope.
Out of scope, always: mainnet exploitation with real funds, DoS, third-party infra, out-of-scope assets.

## Stage plan (8h, budgets are hard caps)
| # | Stage | Budget | Artifact (must exist or stage failed) |
|---|---|---|---|
| 0 | Prep: toolchain (forge/cast/anvil/slither), RPC, build, tests | 0:20 | `S0-env.txt` |
| 1 | Map: contracts, roles, externals, upgradeability, money flows | 1:00 | `S1-SCOPE-MAP.md` |
| 2 | Static: slither/aderyn/semgrep + triage to candidates | 1:00 | `S2-candidates.md` |
| 3 | Manual deep-dive on top candidates (accounting/oracle/access/sig) | 2:00 | `S3-findings-CAND.md` |
| 4 | Fork PoC: anvil fork, forge tests per candidate | 1:30 | `S4-poc-<id>.t.sol` + results |
| 5 | Invariant fuzzing on accounting core | 1:10 | `S5-invariants.md` |
| 6 | Consolidate: verified vs hypothesis, report draft | 0:40 | `S6-report-<id>.md` |
| 7 | Checkpoint: resume state, next block plan, evidence index | 0:20 | updated `engage.sh` state |

Rules: stage over budget by >25% => write backlog entry, checkpoint, move on. Never silent-loop a technique 3x.

## Continuous-run mechanics (survives pod death, context loss)
- Runner: `tmux`/`systemd` script driving stages sequentially; each stage writes `engage.sh stage`.
- Heartbeat: `echo $(date -u +%s) > state/engage/heartbeat` every 60s; stale >300s = dead, restart.
- State of record: `/lab/state/engage/{state.json,decisions.md}` + `PLAN-8H.md` + evidence tree.
- Resume procedure for a cold start: `engage.sh brief` -> read `next` -> run it. Nothing else needed.
- Evidence: every tool run -> `/lab/outbox/evidence/<date>/<grant>/<ts>-<tool>/` (stdout, stderr, meta).
- Context discipline: read briefs/tops/greps only; bulk output to files; per-stage summary <=20 lines;
  new conversation allowed at any stage boundary (state is on disk, not in context).
- Anti-drift: no target outside the mission's `--include` list; no scope expansion without a written decision.

## Mission shape (operator action, once)
```
printf '%s' '<CODE>' | /lab/bin/gate issue --operator-code-stdin \
  --objective "Bug bounty: verified finding on IPOR in-scope assets (Immunefi, PoC required)" \
  --include 0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5 \
  --include 0xaC5B04988BC71bEE96f8D93040777Db3ef166125 \
  --include 0xcC2fF2D38666723ea56c122097F6215B90d74196 \
  --include 0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E \
  --include 0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c \
  --include 0x16d104009964e694761C0bf09d7Be49B7E3C26fd \
  --include 0x137000352B4ed784e8fa8815d225c713AB2e7Dc9 \
  --include 0x28BC58e600eF718B9E97d294098abecb8c96b687 \
  --include 0xB3d1c1aB4D30800162da40eb18B3024154924ba5 \
  --include 0x364f116352EB95033D73822bA81257B8c1f5B1CE \
  --include 0x7c0e72f431FD69560D951e4C04A4de3657621a88 \
  --include ethereum-rpc.publicnode.com --include github.com \
  --ttl 480
```
Read-only interaction with the chain (eth_call/getCode) is safe and is not exploitation.
Exploit attempts run ONLY against a local anvil fork of mainnet.

## RPC (measured 2026-12-24)
- `ethereum-rpc.publicnode.com` OK (block 0x1977344), `eth.drpc.org` OK, `cloudflare-eth.com` OK.
- Operator Alchemy ETH URL as pasted is NOT authenticated (`$ALCHEMY_-1` unexpanded). Need the literal key.
- Operator Alchemy Solana key: valid, unused by this engagement.

## Exit criteria
- Verified: PoC reproduces from clean fork state + impact maps to in-scope impact + report draft ready -> operator submits.
- Dry: 8h elapsed, zero verified -> block 2 goes to Backup A/B, decision journaled. No report is ever sent on a hypothesis.
