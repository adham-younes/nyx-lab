#!/usr/bin/env python3
"""s85 / M-400: close the M-398 leftover UNKNOWN - who holds AccessManager role 1 and role 100?

S111/M-398 measured the mechanism (OZ v5 AccessManaged -> AccessManager 0xa3281cd6…7238, role 902
gates `updateWithdrawFee`) but left role 1 (super-admin of role 100) and role 100 (gates
`updatePlasmaVaultAddress` + `updateWithdrawWindow`) UNKNOWN, because OZ stores membership in a
mapping no getter enumerates.

Two independent, read-only routes are taken here:

  A. SHAPE     - is the AccessManager itself a proxy (would make the whole authority graph
                 upgradable by one key)? EIP-1967 slots, code size, Ownable getters.
  B. PARAMS    - getRoleAdmin / getRoleGuardian / getRoleGrantDelay / getRoleExecutionDelay for
                 the role ids already named (0,1,2,3,5,100,101,200,901,902).
  C. MATRIX    - hasRole(role, candidate) over every protocol-visible address (a NAMED negative is
                 a measurement; rule 80).
  D. IN-SCOPE  - does any in-scope contract itself implement AccessManaged (authority())? If none
                 does, this AccessManager gates only out-of-scope dependencies.
  E. GENESIS   - deployment block by binary search on eth_getCode, then eth_getLogs on the first
                 100 blocks of the contract's life: OZ v5 AccessManager grants ADMIN_ROLE to its
                 constructor's initialAdmin, so the genesis RoleGranted names the super-admin.
  F. RECENT    - same event decode over the last RECENT_SPAN blocks (100-block chunks), so a
                 membership change since deployment would show up as a delta.

Read-only: eth_call / eth_getCode / eth_getStorageAt / eth_getBlockByNumber / eth_getLogs only.
No transaction, no fork, no gate operation.

usage: RPC=https://eth.drpc.org python3 findings/harness/access-manager-role-census.py [block]
"""
import json
import os
import sys
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
AM = "0xa3281cd6a4b7e4d324ba06be334861e867fa7238"
MGR = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
ZERO = "0x0000000000000000000000000000000000000000"
CONTROL_EOA = "0x00000000000000000000000000000000DeaDBeef"

PROXY_OWNER = "0xD92E9F039E4189c342b4067CC61f5d063960D248"  # M-009: owner of all in-scope proxies
MANAGER_EOA = "0xb7be82790d40258fd028beef2f2007dc044f3459"  # S107: pools/charlie manager
SETTER_EOA = "0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6"   # S98: both updateWithdrawFee txs
POOLS_TREASURY = "0x558c8eb91f6fd83fc5c995572c3515e2daf7b7e0"
CHARLIE_TREASURY = "0x75dc10597861b687ea1c6f955cdda0c913e2299f"
STETH_TREASURY = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"
STETH_AM = "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e"
LEGACY_SERVICE = "0x912AE5D95BD86F4aE6E580a0fA14A124C998f337"
STETH_SERVICE = "0xcd96BA8995E6e0146df363b80e6f1F2B93fbEbBc"
WEETH_SERVICE = "0x6966defb920d4d0aa8886feddc7f84e1b1c5a318"

IN_SCOPE = [
    ("AmmStorageWeEthProxy", "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5"),
    ("AmmTreasuryWeEthProxy", "0xcC2fF2D38666723ea56c122097F6215B90d74196"),
    ("AmmTreasuryEthProxy", "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"),
    ("IporProtocolRouterProxy", ROUTER),
    ("AmmTreasuryUsdcProxy", "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"),
    ("AmmTreasuryUsdtProxy", "0x28BC58e600eF718B9E97d294098abecb8c96b687"),
    ("AmmStorageUsdcProxy", "0xB3d1c1aB4D30800162da40eb18B3024154924ba5"),
    ("AmmStorageUsdtProxy", "0x364f116352EB95033D73822bA81257B8c1f5B1CE"),
    ("ipUSDC", "0x7c0e72f431FD69560D951e4C04A4de3657621a88"),
    ("ipweETH", "0xaC5B04988BC71bEE96f8D93040777Db3ef166125"),
    ("ipstETH", "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"),
    ("ipUSDT", "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6"),
]

CANDIDATES = [
    ("proxy owner 0xD92E…D248 (M-009)", PROXY_OWNER),
    ("manager EOA 0xb7be…3459", MANAGER_EOA),
    ("fee setter EOA 0x6d3b…e6e6", SETTER_EOA),
    ("poolsTreasury 0x558c…b7e0", POOLS_TREASURY),
    ("charlieTreasury 0x75dc…299f", CHARLIE_TREASURY),
    ("router", ROUTER),
    ("stETH AmmTreasury", STETH_TREASURY),
    ("stETH AM vault", STETH_AM),
    ("legacy pools service", LEGACY_SERVICE),
    ("stETH pools service", STETH_SERVICE),
    ("weETH pools service", WEETH_SERVICE),
    ("WithdrawManager", MGR),
    ("AccessManager (self)", AM),
    ("CONTROL EOA 0x…DeaDBeef", CONTROL_EOA),
    ("zero address", ZERO),
]

ROLES = [0, 1, 2, 3, 5, 100, 101, 200, 900, 901, 902]

EIP1967 = {
    "impl": "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc",
    "admin": "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103",
    "beacon": "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50",
}

EVENTS = (
    "RoleGranted(uint64,address,uint48)",
    "RoleGranted(uint64,address,uint32)",
    "RoleRevoked(uint64,address,uint48)",
    "RoleRevoked(uint64,address,uint32)",
    "RoleAdminChanged(uint64,uint64)",
    "RoleGuardianChanged(uint64,uint64)",
    "RoleGrantDelayChanged(uint64,uint32,uint48)",
    "RoleGrantDelayChanged(uint64,uint32)",
    "TargetClosed(address,bool)",
    "TargetFunctionRoleUpdated(address,bytes4,uint64)",
    "TargetAdminDelayUpdated(address,uint32,uint48)",
)

RECENT_SPAN = 2000


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                             "user-agent": "curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def sel(sig):
    return "0x" + keccak.new(digest_bits=256, data=sig.encode()).hexdigest()[:8]


def topic(sig):
    return "0x" + keccak.new(digest_bits=256, data=sig.encode()).hexdigest()


def call(to, data, block, frm=ZERO):
    return rpc("eth_call", [{"from": frm, "to": to, "data": data}, hex(block)])


def w(v):
    return hex(v)[2:].rjust(64, "0")


def words(ret):
    h = ret[2:]
    return [int(h[i:i + 64], 16) for i in range(0, len(h), 64)]


def show(ret):
    if not ret or ret == "0x":
        return "0x (empty)"
    ws = words(ret)
    if len(ws) > 1:
        return "[" + ", ".join(str(x) for x in ws) + "]"
    v = ws[0]
    out = f"uint={v}"
    if v >= 2 ** 100:
        out += f"  addr=0x{v:040x}"
    return out


def ok_call(to, data, block, frm=ZERO):
    try:
        return True, call(to, data, block, frm=frm)
    except Exception as e:  # noqa: BLE001 - revert data is the measurement
        return False, str(e).replace("eth_call: ", "")


def code_at(addr, block):
    return rpc("eth_getCode", [addr, hex(block)])


def deployment_block(addr, lo, hi):
    """First block at which addr has code, by binary search (archive reads)."""
    if code_at(addr, lo) != "0x":
        return lo, 0
    if code_at(addr, hi) == "0x":
        return None, -1
    steps = 0
    while hi - lo > 1:
        mid = (lo + hi) // 2
        steps += 1
        if code_at(addr, mid) == "0x":
            lo = mid
        else:
            hi = mid
    return hi, steps


def decode_events(logs, known):
    out = []
    for lg in logs:
        t0 = lg["topics"][0].lower()
        name = known.get(t0, t0)
        topics = [int(t, 16) for t in lg["topics"][1:]]
        data = lg["data"][2:]
        dws = [int(data[i:i + 64], 16) for i in range(0, len(data), 64)]
        out.append((int(lg["blockNumber"], 16), lg.get("transactionHash", ""), name, topics, dws))
    return out


def scan_logs(addr, frm, to, known, chunk=100):
    logs, calls, failed = [], 0, []
    b = frm
    while b <= to:
        end = min(b + chunk - 1, to)
        try:
            logs += rpc("eth_getLogs", [{"address": addr, "fromBlock": hex(b), "toBlock": hex(end)}])
            calls += 1
        except Exception as e:  # noqa: BLE001
            failed.append((b, end, str(e)[:120]))
        b = end + 1
    return logs, calls, failed


def main():
    block = int(sys.argv[1], 0) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16) - 1
    print(f"# access-manager-role-census rpc={RPC} block={block} am={AM}")
    known = {topic(s): s for s in EVENTS}

    # ---- A. shape ----------------------------------------------------------
    code = code_at(AM, block)
    print(f"A. AccessManager code size = {len(code) // 2 - 1} bytes")
    for k, slot in EIP1967.items():
        v = rpc("eth_getStorageAt", [AM, slot, hex(block)])
        addrf = "0x" + v[2:][24:] if int(v, 16) and int(v, 16) < 2 ** 160 else ""
        print(f"   EIP1967 {k:6s} = {v}" + (f"  (address {addrf})" if addrf else "  (empty)"))
    print("   Ownable/authority getters:")
    for sig in ("owner()", "pendingOwner()", "authority()", "ADMIN_ROLE()",
                "MIN_SETBACK_DELAY()", "EXPIRATION()"):
        ok, ret = ok_call(AM, sel(sig), block)
        print(f"      {sig:20s} -> {show(ret) if ok else 'REVERT ' + ret[:80]}")
    print("   storage slots 0..9 (nonzero):")
    for i in range(10):
        v = rpc("eth_getStorageAt", [AM, hex(i), hex(block)])
        if int(v, 16):
            print(f"      slot {i} = {v}")

    # ---- B. role parameters ------------------------------------------------
    print("B. role parameters (getRoleAdmin / getRoleGuardian / getRoleGrantDelay / getRoleExecutionDelay):")
    params = {}
    for role in ROLES:
        row = {}
        for sig in ("getRoleAdmin(uint64)", "getRoleGuardian(uint64)",
                    "getRoleGrantDelay(uint64)", "getRoleExecutionDelay(uint64)"):
            ok, ret = ok_call(AM, sel(sig) + w(role), block)
            row[sig.split("(")[0]] = int(ret, 16) if ok and ret != "0x" else None
        params[role] = row
        print(f"   role {role:3d} admin={row['getRoleAdmin']} guardian={row['getRoleGuardian']}"
              f" grantDelay={row['getRoleGrantDelay']} execDelay={row['getRoleExecutionDelay']}")

    # ---- C. membership matrix ---------------------------------------------
    print("C. hasRole(role, account) -> (isMember, executionDelay):")
    members = {r: [] for r in ROLES}
    for label, who in CANDIDATES:
        cells = []
        for role in ROLES:
            ok, ret = ok_call(AM, sel("hasRole(uint64,address)") + w(role) + w(int(who, 16)), block)
            if ok and ret != "0x":
                ws = words(ret)
                if ws and ws[0]:
                    members[role].append(label)
                    cells.append(f"{role}:MEMBER{ws[1:] if len(ws) > 1 else ''}")
        print(f"   {label:34s} {' '.join(cells) if cells else '-'}")
    print("   membership summary:")
    for role in ROLES:
        print(f"      role {role:3d} ({len(members[role])} found): {members[role] or 'none of the candidates'}")

    # ---- D. in-scope AccessManaged census ----------------------------------
    print("D. does any in-scope contract implement AccessManaged (authority())?")
    for name, addr in IN_SCOPE:
        body = code_at(addr, block).lower()
        ok, ret = ok_call(addr, sel("authority()"), block)
        res = show(ret) if ok else "REVERT " + ret[:40]
        print(f"   {name:26s} selector_in_code={'Y' if sel('authority()')[2:] in body else 'n'}"
              f" -> {res}")

    # ---- E. genesis ---------------------------------------------------------
    print(f"E. deployment block of {AM} (binary search on eth_getCode, window 15,000,000..{block}):")
    deploy, steps = deployment_block(AM, 15_000_000, block)
    print(f"   deploy_block={deploy} steps={steps}" if deploy else "   NOT FOUND in window (older than 15M)")
    genesis = []
    if deploy:
        logs, calls, failed = scan_logs(AM, deploy, min(deploy + 99, block), known)
        genesis = decode_events(logs, known)
        print(f"   genesis window [{deploy}, {min(deploy + 99, block)}]: calls={calls}"
              f" logs={len(logs)} failed={failed}")
        for bn, tx, name, topics, dws in genesis:
            print(f"      {bn} {tx[:10]} {name} topics={topics} data={dws}")

    # ---- F. recent ---------------------------------------------------------
    if block > 100:
        frm = block - RECENT_SPAN
        print(f"F. recent window [{frm}, {block}] (100-block chunks):")
        logs, calls, failed = scan_logs(AM, frm, block, known)
        recent = decode_events(logs, known)
        print(f"   calls={calls} logs={len(logs)} failed={failed[:3]}")
        for bn, tx, name, topics, dws in recent:
            print(f"      {bn} {tx[:10]} {name} topics={topics} data={dws}")
        if not recent and not failed:
            print("   no AccessManager event in the window (membership/graph unchanged for "
                  f"{RECENT_SPAN} blocks)")

    # ---- verdict -----------------------------------------------------------
    print("VERDICT")
    for role in (0, 1, 2, 100):
        print(f"   role {role:3d}: candidates_found={members[role] or 'NONE'}"
              f" admin={params[role]['getRoleAdmin']} guardian={params[role]['getRoleGuardian']}")
    granted = [g for g in genesis if g[2].startswith("RoleGranted")]
    if granted:
        print("   GENESIS grant(s) (initial admin): "
              + "; ".join(f"role={t[0]} account=0x{t[1]:040x} since={d}" for _, _, _, t, d in granted))
    else:
        print("   GENESIS grants: none decoded in the first 100 blocks (proxy? or constructor "
              "does not emit) - membership stays UNKNOWN from events")


if __name__ == "__main__":
    main()
