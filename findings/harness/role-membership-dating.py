#!/usr/bin/env python3
"""s85 addendum: date a role membership and attribute its granting transaction (no logs needed).

Same tick as findings/harness/access-manager-role-census.py (which enumerates the graph with a chunked
`eth_getLogs` sweep). This is the complementary route: bisect archive STATE on `hasRole` to the first (or
last) block where a membership holds, then read that block's receipts to name the granting/revoking tx
and its `from` - i.e. the next node of the authority graph - at ~25 eth_calls per edge on a 3.1 M-block
window. It is the fallback when an endpoint cannot serve the full log range (rule 84), and it is the
independent cross-check of the sweep's dates.

  --date      role:0xacct   first block with hasRole(role,acct).isMember == 1  (survives to head)
  --date-last role:0xacct   last block with it == 1                           (revoked membership)
  --deploy N                lower bound of the search window (default 23617599 = AccessManager genesis)

Both modes print the granting/revoking tx (from / to / selector) and the granter's code size.
Also decodes the creation block: the deployment-time RoleGranted set, the TargetFunctionRoleUpdated
selector->role table, the RoleAdminChanged / RoleGuardianChanged / MinimalExecutionDelay events.

Read-only: eth_call / eth_getCode / eth_getBlockReceipts / eth_getTransactionByHash only.

usage: python3 role-membership-dating.py --date 902:0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6
       python3 role-membership-dating.py --date-last 100:0xa21603c271c6f41cdc83e70a0691171ebb7db40a --deploy 23667945
       python3 role-membership-dating.py --deploy 23617599        # creation-block config decode only
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

from Crypto.Hash import keccak

MGR = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"  # stETH AM vault's WithdrawManager (S111)

ARCHIVE = os.environ.get("RPC", "https://eth.drpc.org")
LOG10K = "https://rpc.mevblocker.io"   # 10,000-block eth_getLogs window (measured s85)
LOG2K = "https://rpc.flashbots.net"    # 2,000-block fallback
UA = {"content-type": "application/json", "user-agent": "nyx-readonly/1.0"}

CONTROLS = [
    ("router", "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"),
    ("poolsTreasury", "0x558c8eb91f6fd83fc5c995572c3515e2daf7b7e0"),
    ("charlieTreasury", "0x75dc10597861b687ea1c6f955cdda0c913e2299f"),
    ("feeEOA_902holder", "0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6"),
    ("managerEOA_both", "0xb7be82790d40258fd028beef2f2007dc044f3459"),
    ("owner_EIP1967", "0xD92E9F039E4189c342b4067CC61f5d063960D248"),
    ("DeaDBeef", "0x000000000000000000000000000000000000bEEF"),
    ("withdrawManager", MGR),
    ("stEthAmmTreasury", "0x63395eDaF74a80aa1155dB7cd9BBA976a88dEe4E"),
    ("stEthAmVault", "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e"),
    ("zero", "0x0000000000000000000000000000000000000000"),
]

ROLE_NAMES = {0: "ADMIN(super)", 1: "admin-of-100", 3: "canWithdrawFrom*", 5: "ctx",
              100: "withdrawWindow+plasmaVault", 200: "releaseFunds",
              901: "updateRequestFee", 902: "updateWithdrawFee"}


def keccak_topic(sig):
    h = keccak.new(digest_bits=256)
    h.update(sig.encode())
    return "0x" + h.hexdigest()


def sel(sig):
    return keccak_topic(sig)[:10]


EVENTS = {keccak_topic(s): s for s in [
    "RoleGranted(uint64,address,uint32,uint48,bool)",   # IporFusionAccessManager (delay=uint32)
    "RoleGranted(uint64,address,uint48,uint48,bool)",   # OZ 5.1
    "RoleGranted(uint64,address,uint48,bool)",          # OZ 5.0
    "RoleRevoked(uint64,address)",
    "RoleRevoked(uint64,address,uint48,bool)",
    "RoleAdminChanged(uint64,uint64)",
    "RoleGuardianChanged(uint64,uint64)",
    "RoleGrantDelayChanged(uint64,uint32,uint48)",
    "MinimalExecutionDelayForRoleUpdated(uint64,uint256)",
    "TargetFunctionRoleUpdated(address,bytes4,uint64)",
    "TargetClosed(address,bool)",
    "TargetAdminDelayUpdated(address,uint32,uint48)",
    "LabelRole(uint64,string)",
    "Initialized(uint64)",
    "Upgraded(address)",
    "IporFusionAccessManagerInitialized()",
]}


def rpc(url, method, params, timeout=60, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=body, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out = json.loads(r.read())
            if "error" in out:
                raise RuntimeError(f"{method}: {str(out['error'])[:160]}")
            return out["result"]
        except Exception as e:  # noqa: BLE001 - retry every transport error
            last = e
            time.sleep(1.0 + i)
    raise last


def call(to, data, block="latest", frm="0x000000000000000000000000000000000000bEEF"):
    return rpc(ARCHIVE, "eth_call", [{"from": frm, "to": to, "data": data}, block])


def addr_of(topic):
    return "0x" + topic[-40:]


def words_of(data):
    h = data[2:]
    return [int(h[i:i + 64], 16) for i in range(0, len(h) - len(h) % 64, 64)]


def grants_from(logs):
    """Return (granted, revoked) lists, newest state per (role,account) built by replay."""
    grants, revokes = [], []
    for lg in logs:
        sig = EVENTS.get(lg["topics"][0], "")
        if sig.startswith("RoleGranted") or sig == "RoleRevoked(uint64,address)":
            role = int(lg["topics"][1], 16)
            acct = addr_of(lg["topics"][2])
            w = words_of(lg["data"])
            item = {"role": role, "account": acct, "words": w,
                    "block": int(lg["blockNumber"], 16), "idx": int(lg["logIndex"], 16)}
            (grants if sig.startswith("RoleGranted") else revokes).append(item)
    return grants, revokes


def replay(grants, revokes):
    state = {}
    for it in sorted(grants + [dict(r, _rev=True) for r in revokes],
                     key=lambda x: (x["block"], x["idx"])):
        key = (it["role"], it["account"].lower())
        if it.get("_rev"):
            state.pop(key, None)
        else:
            state[key] = it
    return state


def decode_creation(logs):
    out = []
    for lg in logs:
        sig = EVENTS.get(lg["topics"][0], lg["topics"][0])
        if sig.startswith("RoleGranted"):
            out.append(f"RoleGranted role={int(lg['topics'][1], 16):>4} acct={addr_of(lg['topics'][2])} "
                       f"delay/since/flags={words_of(lg['data'])}")
        elif sig == "RoleRevoked(uint64,address)":
            out.append(f"RoleRevoked role={int(lg['topics'][1], 16):>4} acct={addr_of(lg['topics'][2])}")
        elif sig == "TargetFunctionRoleUpdated(address,bytes4,uint64)":
            role = int(lg["topics"][2], 16) if len(lg["topics"]) > 2 else words_of(lg["data"])[0]
            out.append(f"TargetFunctionRole target={addr_of(lg['topics'][1])} role={role} "
                       f"selector={lg['data'][:10]}")
        elif sig in ("RoleAdminChanged(uint64,uint64)", "RoleGuardianChanged(uint64,uint64)"):
            out.append(f"{sig.split('(')[0]} role={int(lg['topics'][1], 16)} -> {int(lg['topics'][2], 16)}")
        elif sig == "MinimalExecutionDelayForRoleUpdated(uint64,uint256)":
            w = words_of(lg["data"])
            role = int(lg["topics"][1], 16) if len(lg["topics"]) > 1 else w[0]
            out.append(f"MinimalExecutionDelay role={role} delay={w[-1]}")
        elif sig == "LabelRole(uint64,string)":
            out.append(f"LabelRole role={int(lg['topics'][1], 16)}")
        else:
            out.append(f"{sig} topics={len(lg['topics'])} data_words={len(words_of(lg['data']))}")
    return out


def find_deploy(am, head):
    lo = 15_000_000
    if rpc(ARCHIVE, "eth_getCode", [am, hex(lo)]) != "0x":
        raise SystemExit("AM already deployed at lower bound; widen search")
    hi = head
    probes = 0
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        probes += 1
        if rpc(ARCHIVE, "eth_getCode", [am, hex(mid)]) == "0x":
            lo = mid
        else:
            hi = mid
    return hi, probes


def sweep(am, start, end, progress=True):
    """Chunked eth_getLogs with the AM's event topics as an OR filter (keeps chunks small)."""
    topics = [list(EVENTS)]
    out, b = [], start
    span, url = 10_000, LOG10K
    chunks = 0
    while b <= end:
        t = min(b + span - 1, end)
        flt = {"fromBlock": hex(b), "toBlock": hex(t), "address": am, "topics": topics}
        try:
            out += rpc(url, "eth_getLogs", [flt], timeout=45)
        except Exception:  # noqa: BLE001 - smaller windows
            for fb, fspan in ((LOG2K, 1_500), (ARCHIVE, 100)):
                try:
                    for x in range(b, t + 1, fspan):
                        y = min(x + fspan - 1, t)
                        out += rpc(fb, "eth_getLogs", [{"fromBlock": hex(x), "toBlock": hex(y),
                                                        "address": am, "topics": topics}], timeout=45)
                    break
                except Exception:  # noqa: BLE001
                    continue
            else:
                raise SystemExit(f"sweep failed at {b}-{t}")
        chunks += 1
        if progress and chunks % 50 == 0:
            print(f"#   ...{b}/{end} chunks={chunks} logs={len(out)}", file=sys.stderr)
        b = t + 1
    return out


def has_role(am, role, acct, block):
    r = rpc(ARCHIVE, "eth_call", [{"to": am, "data": sel("hasRole(uint64,address)")
                                    + hex(role)[2:].rjust(64, "0") + acct[2:].lower().rjust(64, "0")},
                                   hex(block)])
    if not r or r == "0x":
        return None
    return int(r[2:66], 16)          # (bool isMember, uint48 executionDelay)


def date_membership(am, role, acct, lo, hi):
    """First block in (lo, hi] where hasRole(role, acct).isMember flips to 1 (state bisection)."""
    if has_role(am, role, acct, hi) != 1:
        return None
    if has_role(am, role, acct, lo) == 1:
        return lo
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if has_role(am, role, acct, mid) == 1:
            hi = mid
        else:
            lo = mid
    return hi


def last_member_block(am, role, acct, lo, hi):
    """Last block in [lo, hi) with hasRole(role, acct).isMember == 1 (revision bisection, assumes a single
    monotone drop - verify both sides of the answer)."""
    if has_role(am, role, acct, lo) != 1:
        return None
    if has_role(am, role, acct, hi) == 1:
        return hi
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if has_role(am, role, acct, mid) == 1:
            lo = mid
        else:
            hi = mid
    return lo


def granting_tx(am, role, acct, block):
    recs = rpc(ARCHIVE, "eth_getBlockReceipts", [hex(block)])
    out = []
    for r in recs:
        for lg in r["logs"]:
            if lg["address"].lower() != am or lg["topics"][0] != keccak_topic(
                    "RoleGranted(uint64,address,uint32,uint48,bool)"):
                continue
            if int(lg["topics"][1], 16) == role and addr_of(lg["topics"][2]).lower() == acct.lower():
                t = rpc(ARCHIVE, "eth_getTransactionByHash", [r["transactionHash"]])
                out.append((r["transactionHash"], t["from"], t["to"], t["input"][:10],
                            words_of(lg["data"])))
    return out


def main():
    args = sys.argv[1:]

    if "--date-last" in args:
        spec = args[args.index("--date-last") + 1]
        role_s, acct = spec.split(":")
        role = int(role_s)
        am = "0x" + call(MGR, sel("authority()"))[-40:]
        head = int(rpc(ARCHIVE, "eth_blockNumber", []), 16)
        lo = int(args[args.index("--deploy") + 1]) if "--deploy" in args else 23_617_599
        blk = last_member_block(am, role, acct, lo, head)
        print(f"# date-last role={role} acct={acct}")
        print(f"# last member block: {blk}  member(blk)={has_role(am, role, acct, blk) if blk else None} "
              f"member(blk+1)={has_role(am, role, acct, blk + 1) if blk else None}")
        if blk:
            recs = rpc(ARCHIVE, "eth_getBlockReceipts", [hex(blk + 1)])
            for r in recs:
                for lg in r["logs"]:
                    if lg["address"].lower() == am and lg["topics"][0] == keccak_topic(
                            "RoleRevoked(uint64,address)") and int(lg["topics"][1], 16) == role \
                            and addr_of(lg["topics"][2]).lower() == acct.lower():
                        t = rpc(ARCHIVE, "eth_getTransactionByHash", [r["transactionHash"]])
                        print(f"# revoke tx {r['transactionHash']} from={t['from']} to={t['to']} "
                              f"selector={t['input'][:10]}")
        return 0

    if "--date" in args:
        spec = args[args.index("--date") + 1]
        role_s, acct = spec.split(":")
        role = int(role_s)
        auth = call(MGR, sel("authority()"))
        am = "0x" + auth[-40:]
        head = int(args[args.index("--head") + 1], 16) if "--head" in args else \
            int(rpc(ARCHIVE, "eth_blockNumber", []), 16)
        lo = int(args[args.index("--deploy") + 1]) if "--deploy" in args else 23_617_599
        blk = date_membership(am, role, acct, lo, head)
        print(f"# date role={role} acct={acct} am={am} window=({lo},{head}]")
        print(f"# first member block: {blk}  (member at head: {has_role(am, role, acct, head)}, "
              f"delay at head: ", end="")
        r = rpc(ARCHIVE, "eth_call", [{"to": am, "data": sel("hasRole(uint64,address)")
                                        + hex(role)[2:].rjust(64, "0") + acct[2:].lower().rjust(64, "0")},
                                       "latest"])
        print(f"{int(r[66:], 16) if r and r != '0x' else '?'})")
        if blk is None:
            print("# never a member in the window")
            return 1
        for tx, frm, to, s4, w in granting_tx(am, role, acct, blk):
            print(f"# grant tx {tx} from={frm} to={to} selector={s4} delay/since/flags={w}")
            print(f"# granter code bytes {(len(rpc(ARCHIVE, 'eth_getCode', [frm, 'latest'])) - 2) // 2}")
        return 0

    do_sweep = "--sweep" in args
    head = int(args[args.index("--head") + 1], 16) if "--head" in args else \
        int(rpc(ARCHIVE, "eth_blockNumber", []), 16)

    auth = call(MGR, sel("authority()"))
    am = "0x" + auth[-40:]
    code = rpc(ARCHIVE, "eth_getCode", [am, "latest"])
    print(f"# access-manager role census  mgr={MGR}\n# authority() -> {am}  code={(len(code) - 2) // 2} B  head={head}")

    if "--deploy" in args:
        deploy = int(args[args.index("--deploy") + 1])
        probes = 0
    else:
        deploy = find_deploy(am, head)
        probes = -1
    print(f"# deploy block {deploy}  (binary probes {probes})")

    recs = rpc(ARCHIVE, "eth_getBlockReceipts", [hex(deploy)])
    creation = [lg for r in recs for lg in r["logs"] if lg["address"].lower() == am]
    creators = sorted({r["transactionHash"] for r in recs
                       for lg in r["logs"] if lg["address"].lower() == am})
    print(f"# creation block: {len(recs)} receipts, {len(creation)} AM logs, txs={creators}")
    for tx in creators:
        t = rpc(ARCHIVE, "eth_getTransactionByHash", [tx])
        print(f"# creator tx from={t['from']} to={t['to']} nonce={int(t['nonce'], 16)} selector={t['input'][:10]}")

    print("\n## deployment-time config (decoded creation-block logs)")
    for line in decode_creation(creation):
        print("  " + line)

    g0, r0 = grants_from(creation)
    state0 = replay(g0, r0)
    print(f"\n## members after the creation tx: {len(state0)}")

    logs = creation
    if do_sweep:
        t0 = time.time()
        logs = sweep(am, deploy, head)
        print(f"\n## sweep [{deploy},{head}] -> {len(logs)} logs in {time.time() - t0:.1f}s via {LOG10K} (10k chunks)")
        unknown = sorted({lg["topics"][0] for lg in logs if lg["topics"][0] not in EVENTS})
        print(f"# unknown topic0 ({len(unknown)}): {unknown}")

    grants, revokes = grants_from(logs)
    state = replay(grants, revokes)
    print("\n## grant/revoke timeline")
    for it in sorted(grants + [dict(r, _rev=True) for r in revokes], key=lambda x: (x["block"], x["idx"])):
        print(f"  blk {it['block']:>9} log {it['idx']:>3} {'REVOKE' if it.get('_rev') else 'grant '} "
              f"role={it['role']:>4} {it['account']}")
    print(f"\n## role -> members (event replay, {len(grants)} grants / {len(revokes)} revokes)")

    by_role = {}
    for it in grants + revokes:
        by_role.setdefault(it["role"], set())
    for (role, acct) in state:
        by_role.setdefault(role, set()).add(acct)
    for role in sorted(by_role):
        name = ROLE_NAMES.get(role, "")
        mem = sorted(a for (r, a) in state if r == role)
        print(f"  role {role:>4} {name:32s} n={len(mem)} {mem}")

    print("\n## hasRole cross-check at head (event state vs chain)")
    bad = 0
    accts = sorted({a for (_, a) in state} | {a.lower() for _, a in CONTROLS})
    for role in sorted(by_role):
        row = []
        for a in accts:
            r = rpc(ARCHIVE, "eth_call", [{"to": am, "data": sel("hasRole(uint64,address)")
                                            + hex(role)[2:].rjust(64, "0") + a[2:].lower().rjust(64, "0")},
                                           "latest"])
            on = int(r[2:66], 16) if r and r != "0x" else 0   # hasRole -> (bool isMember, uint48 delay)
            ev = 1 if (role, a.lower()) in state else 0
            if on != ev:
                bad += 1
                row.append(f"MISMATCH {a} chain={on} events={ev}")
            elif on:
                row.append(f"member {a}")
        print(f"  role {role:>4}: " + ("; ".join(row) if row else "no member among touched+controls"))
    print(f"\nVERDICT: {'CONSISTENT' if bad == 0 else f'{bad} MISMATCH'} | "
          f"roles={len(by_role)} accounts_touched={len(accts)}")
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
