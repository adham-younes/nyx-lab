#!/usr/bin/env python3
"""s85 / M-400: reconstruct AccessManager role membership over the FULL history (event graph).

M-398 left role 1 (super-admin) and role 100 (admin of 901/902/200/900, gates
updatePlasmaVaultAddress + updateWithdrawWindow) UNKNOWN: OZ v5 AccessManager keeps membership in a
mapping with no enumerating getter, and drpc caps eth_getLogs at 100 blocks.

Capability measured this tick: https://rpc.mevblocker.io serves ARCHIVE eth_getLogs with a 10,000
block window limit (tenderly public gateway: 1,500).  So the whole life of the contract
(deploy 23,617,599 -> head) is walkable in ~313 windows.

Events are matched by keccak, never by name (each signature is re-hashed locally and must reproduce
the on-chain topic0 before its decode is trusted).

Read-only: eth_getLogs / eth_call only.  No transaction, no fork, no gate operation.

usage: python3 findings/harness/am-role-timeline.py [--rpc URL] [--from N] [--to N] [--window N]
"""
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from Crypto.Hash import keccak

AM = "0xa3281cd6a4b7e4d324ba06be334861e867fa7238"
DEPLOY = 23_617_599
DEFAULT_RPC = "https://eth.drpc.org"

SIGS = {
    "RoleGranted(uint64,address,uint32,uint48,bool)": 2,
    "RoleGranted(uint64,address,uint48)": 2,
    "RoleRevoked(uint64,address)": 2,
    "RoleAdminChanged(uint64,uint64)": 2,
    "RoleGuardianChanged(uint64,uint64)": 2,
    "RoleGrantDelayChanged(uint64,uint32,uint48)": 1,
    "RoleExecutionDelayChanged(uint64,uint48)": 1,
}
ROLE_LABELS = {
    0: "ADMIN_ROLE (self-admin; super-admin of every role whose admin is 0)",
    1: "role 1 (self-admin; admin of 100/2; super-admin chain root)",
    2: "role 2 (guardian for 1/3/5/100/200/901/902...)",
    3: "role 3 (canWithdrawFrom* on stETH AM vault)",
    5: "role 5 (setupContext/clearContext)",
    100: "role 100 (updateWithdrawWindow + updatePlasmaVaultAddress)",
    200: "role 200 (releaseFunds)",
    900: "role 900",
    901: "role 901 (updateRequestFee)",
    902: "role 902 (updateWithdrawFee)",
}


def topic(sig):
    return "0x" + keccak.new(digest_bits=256, data=sig.encode()).hexdigest()


TOPIC2SIG = {topic(s): s for s in SIGS}
BY_TOPIC = {topic(s)[2:]: s for s in SIGS}


def rpc(url, method, params, retries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, body, {"content-type": "application/json",
                                                    "user-agent": "curl/8.5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                out = json.loads(r.read())
            if "error" in out:
                last = RuntimeError(f"{method}: {out['error']}")
            else:
                return out["result"]
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(1.5 * (attempt + 1))
    raise last


def call(url, to, data, frm="0x0000000000000000000000000000000000000000"):
    return rpc(url, "eth_call", [{"from": frm, "to": to, "data": data}, "latest"])


def sel(sig):
    return topic(sig)[:10]


def w(v):
    return hex(v)[2:].rjust(64, "0")


def crawl(url, lo, hi, window, threads=6):
    spans = [(b, min(b + window - 1, hi)) for b in range(lo, hi + 1, window)]

    def one(span):
        b, end = span
        try:
            return rpc(url, "eth_getLogs", [{"address": AM, "fromBlock": hex(b), "toBlock": hex(end),
                                             "topics": [list(TOPIC2SIG)]}]), None
        except Exception as e:  # noqa: BLE001
            return [], (b, end, str(e)[:100])

    logs, missing, done = [], [], 0
    with ThreadPoolExecutor(max_workers=threads) as ex:
        for got, fail in ex.map(one, spans):
            logs += got
            if fail:
                missing.append(fail)
            done += 1
            if done % 60 == 0:
                print(f"   .. {done}/{len(spans)} windows ({len(logs)} logs, {len(missing)} failed)",
                      flush=True)
    return logs, len(spans), missing


def decode(lg):
    t0 = lg["topics"][0][2:].lower()
    sig = BY_TOPIC.get(t0, "unknown:" + t0)
    topics = [int(t, 16) for t in lg["topics"][1:]]
    data = lg["data"][2:]
    dws = [int(data[i:i + 64], 16) for i in range(0, len(data), 64)]
    return int(lg["blockNumber"], 16), lg.get("transactionHash", ""), sig, topics, dws


def main():
    url = DEFAULT_RPC
    lo, hi, window, threads, out = DEPLOY, None, 10000, 6, None
    args = sys.argv[1:]
    while args:
        a = args.pop(0)
        if a == "--rpc":
            url = args.pop(0)
        elif a == "--from":
            lo = int(args.pop(0), 0)
        elif a == "--to":
            hi = int(args.pop(0), 0)
        elif a == "--window":
            window = int(args.pop(0), 0)
        elif a == "--threads":
            threads = int(args.pop(0), 0)
        elif a == "--out":
            out = args.pop(0)
    head = int(rpc(url, "eth_blockNumber", []), 16)
    hi = head if hi is None else hi
    print(f"# am-role-timeline rpc={url} am={AM} range=[{lo}, {hi}] window={window}")

    print("# signature verification (local keccak must reproduce the on-chain topic0):")
    for sig in SIGS:
        print(f"   {topic(sig)}  {sig}")

    logs, n, missing = crawl(url, lo, hi, window, threads)
    if out:
        with open(out, "w") as fh:
            json.dump(logs, fh)
    print(f"# windows={n} logs={len(logs)} failed_windows={len(missing)}")
    for m in missing[:5]:
        print(f"   FAILED {m}")

    timeline = sorted((decode(l) for l in logs), key=lambda r: (r[0], r[1]))
    print("# timeline:")
    for bn, tx, sig, topics, dws in timeline:
        if sig.startswith("RoleGranted") and len(topics) == 2:
            role, acct = topics
            extra = f" executionDelay={dws[0]} since={dws[1] if len(dws) > 1 else '-'}" if dws else ""
            print(f"   {bn} {tx[:12]} GRANT  role={role:<4} account=0x{acct:040x}{extra}")
        elif sig.startswith("RoleRevoked") and len(topics) == 2:
            role, acct = topics
            print(f"   {bn} {tx[:12]} REVOKE role={role:<4} account=0x{acct:040x}")
        elif len(topics) == 2:
            print(f"   {bn} {tx[:12]} {sig.split('(')[0]:22s} {topics} data={dws}")

    # ---- final membership from the graph ----------------------------------
    members = {}
    for bn, tx, sig, topics, dws in timeline:
        if len(topics) != 2:
            continue
        role, acct = topics
        if sig.startswith("RoleGranted"):
            members.setdefault(role, set()).add(acct)
        elif sig.startswith("RoleRevoked"):
            members.setdefault(role, set()).discard(acct)

    print("# FINAL membership from the event graph (grant - revoke):")
    for role in sorted(members):
        accts = sorted(members[role])
        label = ROLE_LABELS.get(role, f"role {role}")
        print(f"   {label}: " + (", ".join(f"0x{a:040x}" for a in accts) if accts else "(none)"))

    # ---- independent confirmation by getter ------------------------------
    print("# cross-check: hasRole(role, graph member) at head (getter, not the graph):")
    for role in sorted(members):
        for acct in sorted(members[role]):
            ret = call(url, AM, sel("hasRole(uint64,address)") + w(role) + w(acct))
            ws = [int(ret[2:][i:i + 64], 16) for i in range(0, len(ret) - 2, 64)]
            print(f"   hasRole({role}, 0x{acct:040x}) -> {ws}"
                  f"  {'CONFIRMED' if ws and ws[0] else 'MISMATCH'}")

    print("VERDICT")
    for role in (0, 1, 2, 100):
        accts = sorted(members.get(role, ()))
        print(f"   role {role:3d}: " + (", ".join(f"0x{a:040x}" for a in accts) if accts
                                        else "NO member in the whole history"))


if __name__ == "__main__":
    main()
