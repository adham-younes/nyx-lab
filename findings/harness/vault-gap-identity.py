#!/usr/bin/env python3
"""S91 / M-319: what is the exit-wall gap (withdraw bound - idle stETH)?

S90 refuted the "gap = unrealized management fee" label with two same-block inequalities but left the
identity UNKNOWN. This probe runs two cheap, falsifiable tests in ONE block pin:

  A. SELECTOR PRESENCE in the vault runtime code, for candidate liquidity/fee getters. The control is
     getUnrealizedManagementFee() -- it is known to exist (S90 read it), so if the scan does not find it
     the scan itself is broken and every "absent" verdict is void. Any candidate found is then CALLED in
     the same block and tested for byte-equality with the gap.

  B. STORAGE SCAN: eth_getStorageAt over slots 0..N, searching for a word equal to the measured bound,
     the gap, or the idle stock. Controls: totalSupply (an ERC20 field that must be stored somewhere)
     proves the scan can find a known quantity; totalAssets/idle are controls for computed vs stored.

Read-only: eth_call / eth_getCode / eth_getStorageAt / eth_blockNumber only. No transaction, no fork.

usage: python3 vault-gap-identity.py [pin_block] [slots]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

rpc = nav.rpc
keccak256 = nav.keccak256

VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
TREASURY = "0x63395edaf74a80aa1155db7cd9bba976a88dee4e"
STETH = "0xae7ab96520de3a18e5e111b5eaab095312d7fe84"

CANDIDATES = [
    "getUnrealizedManagementFee()",          # positive control: known present
    "getUnrealizedPerformanceFee()",
    "getUnrealizedFees()",
    "getUnrealizedFee()",
    "getLiquidBalance()",
    "getLiquidAssets()",
    "liquidBalance()",
    "getTotalIdle()",
    "totalIdle()",
    "idle()",
    "getInstantWithdrawLimit()",
    "getPendingWithdrawals()",
    "totalPendingWithdrawals()",
    "getPendingFees()",
    "getConfiguration()",
    "getVaultConfiguration()",
    "lastFeeUpdate()",
    "managementFee()",
    "performanceFee()",
    "feeRecipient()",
    "getTotalAssetsInFuse()",
    "getFuseLiquidity()",
]


def sel_bytes(sig):
    return keccak256(sig.encode())[:4]


def sel(sig):
    return "0x" + sel_bytes(sig).hex()


def enc_uint(x):
    return hex(int(x))[2:].rjust(64, "0")


def enc_addr(a):
    return a.lower()[2:].rjust(64, "0")


def call_raw(to, data, block, frm=None):
    p = {"to": to, "data": data}
    if frm:
        p["from"] = frm
    try:
        return rpc("eth_call", [p, block]), None
    except RuntimeError as e:
        return None, str(e)[:120]


def u(to, sig, args=(), block="latest", frm=None):
    r, err = call_raw(to, sel(sig) + "".join(args), block, frm)
    if err:
        return "ERR:" + err[:60]
    return int(r, 16) if r not in ("0x", "") else 0


def bisect_bound(block):
    """largest withdraw(assets) from the treasury that does not revert, at `block`"""
    def ok(x):
        r, err = call_raw(VAULT, sel("withdraw(uint256,address,address)") + enc_uint(x) +
                          enc_addr(TREASURY) + enc_addr(TREASURY), block, TREASURY)
        return err is None

    lo, hi = 1, 31 * 10**18
    if not ok(lo):
        return None, None
    if ok(hi):
        return None, None
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if ok(mid):
            lo = mid
        else:
            hi = mid
    return lo, hi


def scan_code(code_hex, sigs):
    body = code_hex[2:].lower()
    out = {}
    for s in sigs:
        s4 = sel_bytes(s)
        fwd = s4.hex()
        rev = ((1 << 32) - int.from_bytes(s4, "big")).to_bytes(4, "big").hex()
        out[s] = ("PRESENT" if fwd in body else "absent") + \
                 ("/negated" if rev in body and fwd not in body else "")
    return out


def main():
    slots = int(sys.argv[2]) if len(sys.argv) > 2 else 64
    head = int(rpc("eth_blockNumber", []), 16)
    blk = sys.argv[1] if len(sys.argv) > 1 else str(head)
    bh = hex(int(blk)) if blk.isdigit() else blk
    print(f"# head={head} pin={bh} vault={VAULT}")

    idle = u(STETH, "balanceOf(address)", [enc_addr(VAULT)], bh)
    ta = u(VAULT, "totalAssets()", [], bh)
    ts = u(VAULT, "totalSupply()", [], bh)
    sh = u(VAULT, "balanceOf(address)", [enc_addr(TREASURY)], bh)
    mw = u(VAULT, "maxWithdraw(address)", [enc_addr(TREASURY)], bh)
    print(f"# idle={idle} totalAssets={ta} totalSupply={ts} treasuryShares={sh} maxWithdraw={mw}")

    bound, first_rev = bisect_bound(bh)
    print(f"# withdraw bound={bound} first_reverting={first_rev}")
    if bound is None:
        print("# ABORT: bracket invalid")
        return
    gap = bound - idle
    print(f"# gap = bound - idle = {gap} ({gap/1e18:.18f} stETH)")

    # A. selector presence + same-block equality
    code = rpc("eth_getCode", [VAULT, bh])
    print(f"\n## A. selector presence in vault code ({len(code)//2} bytes)")
    table = scan_code(code, CANDIDATES)
    for s, v in table.items():
        line = f"   {v:18s} {s}"
        if v.startswith("PRESENT"):
            val = u(VAULT, s, [], bh)
            eq = ""
            if isinstance(val, int):
                eq = " == gap" if val == gap else ""
                if val == gap - u(VAULT, "getUnrealizedManagementFee()", [], bh) and s != "getUnrealizedManagementFee()":
                    eq += " == gap-mgmt"
            line += f"  -> {val}{eq}"
        print(line)

    # B. storage scan
    print(f"\n## B. storage scan slots 0..{slots-1} at {bh}")
    targets = {"bound": bound, "gap": gap, "idle": idle, "totalAssets": ta, "totalSupply": ts}
    found = {k: [] for k in targets}
    for i in range(slots):
        w = rpc("eth_getStorageAt", [VAULT, hex(i), bh])
        if not isinstance(w, str) or not w.startswith("0x"):
            continue
        v = int(w, 16)
        for k, t in targets.items():
            if isinstance(t, int) and v == t:
                found[k].append(i)
    for k, lst in found.items():
        print(f"   {k:12s} value={targets[k]} -> slots {lst if lst else 'NONE'}")


if __name__ == "__main__":
    main()
