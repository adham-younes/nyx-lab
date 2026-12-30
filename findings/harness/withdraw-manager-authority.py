#!/usr/bin/env python3
"""s84 / M-395: resolve the WithdrawManager (0xad88f84c…) fee authority read-only.

S109/M-395 left the authority that can call `updateWithdrawFee(uint256)` UNKNOWN because the
contract reverts on owner()/getOwner()/admin()/getAdmin()/governance().  That only proves those
five selectors are absent, not that the authority is unreadable.  This probe answers three
falsifiable questions at one pin, with eth_call only (no tx, no fork):

  A. SHAPE   - is 0xad88f84c a proxy? (EIP-1967 impl/admin/beacon slots, code size)
  B. GETTERS - which authority-shaped getters exist? (keccak of each signature searched in the
               deployed code, then called; a present selector + a return value names the holder)
  C. ROLE    - who passes the `updateWithdrawFee` gate?  eth_call from=<candidate> with a
               value that differs from the current fee (so a same-value guard cannot mask the
               answer), plus an EOA control that must revert (rule 72: the control proves the
               gate is real, not that the call is unguarded).

usage: RPC=https://eth.drpc.org python3 withdraw-manager-authority.py [block]
       default block = latest-1 (pinned).  Report only; exit 0.
"""
import json
import os
import sys
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
MGR = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
POOLS_TREASURY = "0x558c8eb91f6fd83fc5c995572c3515e2daf7b7e0"
STETH_TREASURY = "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"
STETH_AM = "0xB8a451107A9f87FDe481D4D686247D6e43Ed715e"

SETTER_EOA = "0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6"   # S98/M-356: both setter txs
MANAGER_EOA = "0xb7be82790d40258fd028beef2f2007dc044f3459"  # S107: pools/charlie manager
CONTROL_EOA = "0x00000000000000000000000000000000DeaDBeef"
ZERO = "0x0000000000000000000000000000000000000000"

EIP1967 = {
    "impl": "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc",
    "admin": "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103",
    "beacon": "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50",
}

GETTERS = (
    "getPauser()", "pauser()", "owner()", "getOwner()", "admin()", "getAdmin()",
    "governance()", "getGovernance()", "getRouter()", "router()", "getIpToken()",
    "getAsset()", "asset()", "getAmmTreasury()", "getWithdrawFee()",
    "getSharesToRelease()", "getMaxWithdraw()", "maxWithdraw()", "paused()",
    "getVersion()", "getIpTokenExchangeRate()", "getAssetManagement()",
    "pendingOwner()", "DEFAULT_ADMIN_ROLE()", "getRoleAdmin(bytes32)",
)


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


def call(to, data, block, frm=ZERO):
    return rpc("eth_call", [{"from": frm, "to": to, "data": data}, hex(block)])


def w(v):
    return hex(v)[2:].rjust(64, "0")


def decode_addr(word):
    if len(word) < 64:
        return None
    if word[:24] != "0" * 24:
        return None
    return "0x" + word[24:]


def word_list(ret):
    h = ret[2:]
    return [int(h[i:i + 64], 16) for i in range(0, len(h), 64)]


def show(ret):
    """Label a return by BOTH readings (rule 54: never guess the type).

    A multi-word return is printed word by word - collapsing it into one integer makes
    (true, 0) look like 2**256 and silently misreports the answer (found in this tick).
    """
    if not ret or ret == "0x":
        return "0x (empty)"
    ws = word_list(ret)
    if len(ws) > 1:
        return "[" + ", ".join(str(x) for x in ws) + "]"
    v = ws[0]
    out = f"uint={v}"
    if v >= 2 ** 100:                # addresses are ~2**160; smaller values are quantities
        out += f"  addr=0x{v:040x}"
    return out


def call_ok(to, data, block, frm=ZERO):
    try:
        return True, call(to, data, block, frm=frm)
    except Exception as e:  # noqa: BLE001 - revert data is the measurement
        return False, str(e).replace("eth_call: ", "")


def main():
    block = int(sys.argv[1], 0) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16) - 1
    print(f"# withdraw-manager-authority rpc={RPC} block={block} mgr={MGR}")

    # ---- A. shape -----------------------------------------------------------
    code = rpc("eth_getCode", [MGR, hex(block)])
    print(f"A. code size = {len(code) // 2 - 1} bytes")
    for k, v in EIP1967.items():
        a = decode_addr(v[2:]) if int(v, 16) else None
        slot = rpc("eth_getStorageAt", [MGR, v, hex(block)])
        a = decode_addr(slot[2:]) if int(slot, 16) else None
        print(f"   EIP1967 {k:6s} = {slot}" + (f"  (address {a})" if a else "  (empty)"))
    body = code.lower()
    for label, who in (("setter EOA 0x6d3b…e6e6", SETTER_EOA), ("manager EOA 0xb7be…3459", MANAGER_EOA)):
        print(f"   code contains {label} as PUSH20 constant: {'Y' if who[2:].lower() in body else 'n'}")

    # ---- B. storage scan + getter census ------------------------------------
    print("B. storage slots 0..47 (nonzero):")
    for i in range(48):
        v = rpc("eth_getStorageAt", [MGR, hex(i), hex(block)])
        if int(v, 16):
            a = decode_addr(v[2:])
            print(f"   slot {i:2d} = {v}" + (f"  (address {a})" if a else ""))

    print("B. getter census (selector present in code? -> eth_call result):")
    present = []
    for sig in GETTERS:
        s = sel(sig)
        in_code = s[2:] in body
        ok, ret = call_ok(MGR, s, block)
        res = show(ret) if ok else "REVERT " + ret[:160]
        if in_code:
            present.append(sig)
        print(f"   {sig:34s} sel={s} in_code={'Y' if in_code else 'n'} -> {res}")
    print(f"   selectors present in code: {present}")

    # ---- C. who passes the updateWithdrawFee gate ---------------------------
    ok, ret = call_ok(MGR, sel("getWithdrawFee()"), block)
    if not ok:
        print(f"C. getWithdrawFee() failed: {ret}")
        return
    fee = int(ret, 16)
    print(f"C. live fee = {fee} ({fee / 1e16:.6f} %); probing updateWithdrawFee(fee+1) and (fee)")
    candidates = [
        ("setter EOA 0x6d3b…e6e6 (S98 tx sender)", SETTER_EOA),
        ("manager EOA 0xb7be…3459 (S107)", MANAGER_EOA),
        ("router", ROUTER),
        ("poolsTreasury 0x558c…b7e0", POOLS_TREASURY),
        ("stETH AmmTreasury 0x6339…eE4E", STETH_TREASURY),
        ("stETH AM vault 0xB8a4…715E", STETH_AM),
        ("CONTROL EOA 0x…DeaDBeef", CONTROL_EOA),
        ("zero address", ZERO),
    ]
    for label, who in candidates:
        row = []
        for argname, arg in (("fee+1", fee + 1), ("fee", fee)):
            ok, out = call_ok(MGR, sel("updateWithdrawFee(uint256)") + w(arg), block, frm=who)
            row.append(f"{argname}: OK" if ok else f"{argname}: REVERT {out[:80]}")
        print(f"   {label:42s} {' | '.join(row)}")

    # ---- D. pause surface ---------------------------------------------------
    print("D. pause()/unpause() gate (does the fee setter share the pause authority?):")
    for label, who in candidates:
        row = []
        for sig in ("pause()", "unpause()"):
            ok, out = call_ok(MGR, sel(sig), block, frm=who)
            row.append(f"{sig}: OK" if ok else f"{sig}: REVERT {out[:60]}")
        print(f"   {label:42s} {' | '.join(row)}")

    # ---- E. resolve the OZ AccessManager authority --------------------------
    ok, ret = call_ok(MGR, sel("authority()"), block)
    print(f"E. authority() -> {show(ret) if ok else 'REVERT ' + ret[:120]}")
    if not ok or int(ret, 16) == 0:
        return
    am = "0x" + ret[2:][24:]
    print(f"   AccessManager = {am}  (code {len(rpc('eth_getCode', [am, hex(block)])) // 2 - 1} bytes)")
    tgt, selector = MGR, sel("updateWithdrawFee(uint256)")
    ok, ret = call_ok(am, sel("getTargetFunctionRole(address,bytes4)") + w(int(tgt, 16)) + selector[2:].ljust(64, "0"), block)
    role = int(ret, 16) if ok else None
    print(f"   getTargetFunctionRole(mgr, updateWithdrawFee) -> {'role=' + str(role) if ok else 'REVERT ' + ret[:120]}")
    for name in ("isTargetClosed(address)", "getTargetAdminDelay(address)"):
        ok, ret = call_ok(am, sel(name) + w(int(tgt, 16)), block)
        print(f"   {name:28s} -> {show(ret) if ok else 'REVERT ' + ret[:100]}")
    if role is not None:
        for name in ("getRoleGrantDelay(uint64)", "getRoleAdmin(uint64)", "getRoleGuardian(uint64)"):
            ok, ret = call_ok(am, sel(name) + w(role), block)
            print(f"   {name:28s}(role={role}) -> {show(ret) if ok else 'REVERT ' + ret[:100]}")
        print("   canCall(caller, mgr, updateWithdrawFee) -> (immediate, delay):")
        for label, who in candidates:
            data = (sel("canCall(address,address,bytes4)") + w(int(who, 16)) + w(int(tgt, 16))
                    + selector[2:].ljust(64, "0"))
            ok, ret = call_ok(am, data, block)
            print(f"      {label:42s} -> {show(ret) if ok else 'REVERT ' + ret[:80]}")
        print("   hasRole(role, account) -> (isMember, since, currentDelay, pendingDelay):")
        for label, who in candidates:
            ok, ret = call_ok(am, sel("hasRole(uint64,address)") + w(role) + w(int(who, 16)), block)
            print(f"      {label:42s} -> {show(ret) if ok else 'REVERT ' + ret[:80]}")

        # ---- F. does the same key also hold the role's ADMIN role? ----------
        admin_role = None
        ok, ret = call_ok(am, sel("getRoleAdmin(uint64)") + w(role), block)
        if ok:
            admin_role = int(ret, 16)
        if admin_role is not None:
            print(f"F. role {role} admin role = {admin_role}; parameters and membership:")
            for name in ("getRoleGrantDelay(uint64)", "getRoleAdmin(uint64)", "getRoleGuardian(uint64)"):
                ok, ret = call_ok(am, sel(name) + w(admin_role), block)
                print(f"   {name:28s}(role={admin_role}) -> {show(ret) if ok else 'REVERT ' + ret[:100]}")
            for label, who in candidates:
                ok, ret = call_ok(am, sel("hasRole(uint64,address)") + w(admin_role) + w(int(who, 16)), block)
                print(f"   hasRole({admin_role}, {label:34s}) -> {show(ret) if ok else 'REVERT ' + ret[:80]}")


    # ---- G. full role-gated selector surface (bytecode dispatch -> AccessManager) ----
    push4 = set()
    raw = bytes.fromhex(code[2:])
    i = 0
    while i < len(raw):
        op = raw[i]
        if op == 0x63 and i + 4 < len(raw):
            push4.add(raw[i + 1:i + 5].hex())
        i += 1 + (op - 0x5f if 0x60 <= op <= 0x7f else 0)
    print(f"G. PUSH4 constants in code: {len(push4)}; asking getTargetFunctionRole for each:")
    gated = []
    for cand in sorted(push4):
        data = sel("getTargetFunctionRole(address,bytes4)") + w(int(MGR, 16)) + cand.ljust(64, "0")
        ok, ret = call_ok(am, data, block)
        if ok and int(ret, 16):
            r = int(ret, 16)
            gated.append((cand, r))
    for cand, r in gated:
        ok, ret = call_ok(am, sel("getRoleGrantDelay(uint64)") + w(r), block)
        gd = int(ret, 16) if ok else "?"
        ok, ret = call_ok(am, sel("getRoleAdmin(uint64)") + w(r), block)
        ad = int(ret, 16) if ok else "?"
        print(f"   0x{cand} role={r} grantDelay={gd} adminRole={ad}")
    print(f"   role-gated selectors: {len(gated)} of {len(push4)} PUSH4 constants "
          f"(unmatched constants answer role 0)")


if __name__ == "__main__":
    main()
