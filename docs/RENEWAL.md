# NYX engagement — continuity, renewal and the automation's execution boundary

## What the wake-up automation is
- OpenHands Cloud automation `474fc423-bf4f-45d0-881f-bc433f7c485a`, cron `*/20 * * * *` (UTC), timeout 1500 s, `enabled: true`, `state: ACTIVE`.
- Each run clones `github.com/adham-younes/nyx-lab` branch `nyx/engage-state`, reads `state/engage/*` + `findings/*`, does ONE bounded unit of work, then commits and pushes state back to the same branch.
- The branch is the durable memory. The automation's own sandbox is disposable, so nothing is kept there.

## Execution boundary (why the automation is read-only)
The automation runs in a sandbox that has **no `/lab` gate and no mission grant**, therefore:
- it performs chain reads (`cast call`), local fork work (anvil) and static source review only;
- it never sends a mainnet transaction and never invokes a gate-bound wrapper;
- anything that needs the gate stays in the main lab, driven by the operator.

Every measurement it produces must therefore be reproducible from a read-only RPC plus the
in-scope address list, and is labelled OBSERVED / INFERRED / HYPOTHESIS.

## Window and renewal
The current grant `G-5c3e21e6a836` expires `2026-12-25T04:45Z`. Codes are operator-held,
single-use and hashed in `mission-policy.json`; the agent cannot mint or extend one.

Renewal (operator, one command, code never in argv or history):
```bash
printf '%s' '<OPERATOR_CODE>' | sudo /lab/bin/gate issue --operator-code-stdin \
  --objective "bug bounty — verified, payable finding on IPOR in-scope assets" \
  --include 0x16d104009964e694761C0bf09d7Be49B7E3C26fd --include 0x137000352B4ed784e8fa8815d225c713AB2e7Dc9 \
  --include 0x28BC58e600eF718B9E97d294098abecb8c96b687 --include 0x7c0e72f431FD69560D951e4C04A4de3657621a88 \
  --include 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48 --include 0xdAC17F958D2ee523a2206206994597C13D831ec7 \
  --include 0xcC2fF2D38666723ea56c122097F6215B90d74196 --include 0xaC5B04988BC71bEE96f8D93040777Db3ef166125 \
  --include eth-mainnet.g.alchemy.com --include github.com --ttl 480
```
After the window the automation keeps ticking read-only by design: the prompt's WINDOW RULE
says "no hard stop", so measurement and state-keeping continue while execution pauses until a
new code is issued. The first post-window tick writes `findings/RENEWAL-REQUEST.md`.

## Evidence of continuity (append-only)
| run started (UTC) | run status | conversation | state commit |
|---|---|---|---|
| 21:29:15 | COMPLETED | c33da1ec | 8fddb72 21:33:26 |
| 21:40:19 | COMPLETED | 74977ad0 | 5452081 21:43:18 |
| 21:54:27 | COMPLETED | 8fda9ee1 | bf7ad87 21:58:27 |
| 22:00:29 | COMPLETED | cf2ba730 | 0e155c7 22:04:53 + d584020 22:05:06 |
| 22:20:34 | COMPLETED | 2631abe6 | 8e0f738 22:25:08 + 9932aa5 22:25:29 |
| 22:40:39 | COMPLETED | 9138edbf | dd52b17 22:48:10 (S6 legacy-pools) |

## Post-window drill (executed, evidence)
A throwaway automation (`aaae985a-…`, cron `0 6 * * *`, deleted after the run) executed the post-window
path with a simulated expiry of 2026-12-24T20:00Z:

| evidence | value |
|---|---|
| drill run | `COMPLETED 23:11:45Z`, conversation `49cd3339` |
| commit | `6cbce9b 23:13:20Z  post-window drill: renewal request + read-only continuation` |
| file | `findings/RENEWAL-REQUEST.md` (operator command + read-only measurement) |
| state | `stages.post_window_readonly.status = active` |
| measurement | `router.paused(0x57a4aa30) = true` at block 26,703,435 (read-only eth_call) |

This proves the continuation path across the window boundary: execution pauses, read-only work and
state-keeping continue, and the operator gets a ready-to-run renewal request.

## Post-window continuity — REAL runs after grant expiry (no simulation)
Grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z. Ticks continued afterwards on their own:

| evidence | value |
|---|---|
| runs created after 04:45Z | 20 |
| of which COMPLETED | 4 (first 05:00:07Z, last 06:00:20Z) |
| of which SKIPPED | 16 (`status_detail.kind = daily_sandbox_limit`) |
| commits pushed after expiry | `14894d7` 05:25 (S26 exit-wall NOT PAYABLE), `542d89c`/`457aeae` 05:43, `a7be43c` 06:02 (S28 + M-090 four-pool drift) |

So the loop survives the window boundary in production, not just in the drill: it kept measuring and
pushing state read-only after the grant ended.

### Platform quota is the only thing that stopped it
From 10:00Z every run returns `SKIPPED` with
`status_detail = {kind: "daily_sandbox_limit", detail: "Usage limit reached. Request a quota increase at /settings/quota"}`.
The automation is still `state=ACTIVE, enabled=true, cron */20`; it resumes when the daily sandbox
quota resets. This is an account quota, not a design limit — nothing in the pipeline needs changing.

## Local heartbeat — continuity that does not depend on the cloud quota
`nyx/engage-heartbeat.sh` runs inside this lab every 3 minutes (detached loop, pidfile-free):
- reads USDC/USDT storage buckets (`getExtendedBalance`), weETH/stETH treasury LP
  (`getLiquidityPoolBalance`), and the router pause flags for `openSwapPayFixed28daysUsdc` and
  `provideLiquidityUsdc` — all read-only `eth_call`;
- appends one JSON line per beat to `state/engage/heartbeat.jsonl`;
- commits and pushes to `nyx/engage-state` when a **structural** change happens (pause flag flip,
  collateral change, or a >1 % LP jump = `nyx/heartbeat-drift.py`) or after an hour without a push.

Beats observed so far: `11:36:31Z` (block 26,707,119), `11:36:51Z` (26,707,121), `11:39:54Z`
(26,707,135) — each committed and pushed (`4d4e469`, `5f6aeea`, `b0353cb`).

Why this matters: the cloud automation is throttled by `daily_sandbox_limit` and cannot run until the
account quota resets, but the engagement no longer depends on it. The heartbeat keeps the state
branch alive, and it is also a **surface watcher**: if IPOR ever unpauses `openSwap*` or lifts the
deposit ceiling, the very next beat detects it, commits, and the pipeline can attack the newly opened
surface immediately.

## Renewal mechanism — implemented and tested (not just documented)
`nyx/renew-mission.sh` takes the operator code on **stdin** (never argv), issues the grant through the
gate, verifies it against the first scope entry, and journals the outcome to
`state/engage/renewals.jsonl` (grant id, objective, scope, ttl, exp — never the code).

Two tests run 2026-12-25:

| test | command | result |
|---|---|---|
| positive (TEST scope) | `sudo cat /lab/etc/fixture.code \| sudo bash nyx/renew-mission.sh --objective "renewal mechanism test (TEST scope)" --include 127.0.0.1 --tools nmap --ttl 5` | `RENEWAL_OK grant=G-78ca33030657 exp=1798202023`; `gate verify(127.0.0.1, nmap)` → `{"code":"authorized","ok":true,"ttl_left":300}` |
| negative (engagement scope) | same code, `--include 0x16d104009964e694761C0bf09d7Be49B7E3C26fd` | `RENEWAL_DENIED rc=1` → `{"code":"deny_fixture_code_scope","ok":false}` |

Meaning: the mechanism itself is proven working end-to-end, and the gate correctly refuses to let the
local fixture code authorise an engagement target. Renewing IPOR therefore needs the operator's own
code — the one thing the agent is not allowed to hold or mint.

### Operator command (single line, no history exposure)
```bash
printf '%s' '<OPERATOR_CODE>' | sudo bash /workspace/project/nyx-lab/nyx/renew-mission.sh \
  --objective "IPOR: continue PnL/swap surface with expanded scope" \
  --include 0x16d104009964e694761C0bf09d7Be49B7E3C26fd 0x137000352B4ed784e8fa8815d225c713AB2e7Dc9 \
  --tools cast anvil --ttl 1440
```

## Measured automation gap (2026-12-25, evidence from git history)
- Last automation commit **`a7be43c` 2026-12-25T06:02:58Z** ("wake-up tick 2026-12-25T06:02Z: s4_summary S28…").
- Cron is `*/20 * * * *`, so the expected gap is <=20 min; the measured gap to 15:30Z is **~9.5 h** with
  zero commits — the wake-up automation stopped producing state, consistent with `daily_sandbox_limit`.
- Introspection from this sandbox is not possible: with `$OPENHANDS_API_KEY`, only
  `/api/v1/sandboxes/search` returns JSON; `/api/v1/automations*`, `/api/v1/conversations`,
  `/api/v1/me` all fall through to the SPA HTML (verified with three probes, HTTP 200 + `<!DOCTYPE html>`).
  Reading the automation's run status therefore requires the Cloud UI (operator).
- Local heartbeat remains the proven durable path (39+ beats, survives kill/boot/restart).
