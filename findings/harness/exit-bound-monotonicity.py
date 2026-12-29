#!/usr/bin/env python3
"""S94 / M-336: is the stETH vault's withdraw() bound MONOTONE in the amount?

Every published exit-wall bound (S26, S88-S93) came from a bisection that assumes
"reverts above the bound, succeeds below it". That assumption was never tested, and it
is load-bearing: with two independent pins the ratio bound/idle is identical to 21
significant digits and the gap K moved byte-proportionally with a third-party redeem
(decisions s67), i.e. bound = c * idle. A proportional bound is what a bisection
produces when success is NON-monotone (the loop finds *a* success, not the ceiling).

This probe tests monotonicity directly, in one block pin:

  A. exact points: 1, idle/2, idle-1, idle, idle+1, idle+1e15, published bound,
     published bound + 1, hi=31e18  -> print OK / REVERT <selector + reason>
  B. a sweep of 24 points in [idle, idle * 1.012] to look for the success set's shape
  C. determinism: withdraw(1) and withdraw(bound) three times each
  D. same-block controls: idle == stETH.balanceOf(vault), sharesOf -> getPooledEthByShares,
     maxWithdraw(treasury), totalAssets/totalSupply, so the pin is self-describing.

Read-only: eth_call only. No transaction, no fork.
usage: python3 exit-bound-monotonicity.py [block]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

rpc = nav.rpc
keccak256 = nav.keccak256

VAULT = "0xb8a451107a9f87fde481d4d686247d6e43ed715e"
TREASURY = "0x63395edaf74a80aa1155db7cd9bba976a88dee4e"
STETH = "0xae7ab96520de3a18e5e111b5eaab095312d7fe84"

PUBLISHED_BOUND = 2261824454870887824   # S92/M-329, converged, 26,733,479 and 26,733,565
HI = 31 * 10 ** 18


def sel(sig):
    return "0x" + keccak256(sig.encode()).hex()[:8]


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
        return None, str(e)[:400]


def u(to, sig, args=(), block="latest", frm=None):
    r, err = call_raw(to, sel(sig) + "".join(args), block, frm)
    if err:
        return "ERR:" + err[:80]
    return int(r, 16) if r not in ("0x", "") else 0


def decode_revert(err):
    """pull the revert payload out of an rpc error string and name it."""
    if not err:
        return "OK"
    low = err.lower()
    for marker in ("execution reverted:", "execution reverted", "revert"):
        i = low.find(marker)
        if i >= 0:
            rest = err[i + len(marker):].strip()
            return rest[:180] if rest else "REVERT (no data)"
    return err[:180]


def withdraw(vault, amount, block, frm):
    r, err = call_raw(vault, sel("withdraw(uint256,address,address)") +
                      enc_uint(amount) + enc_addr(frm) + enc_addr(frm), block, frm)
    return (not err), decode_revert(err)


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    if arg and arg != "latest":
        block = hex(int(arg))
        bh = int(arg)
    else:
        bh = int(rpc("eth_blockNumber", []), 16)
        block = hex(bh)
    print(f"# block={bh} ({block}) vault={VAULT} treasury={TREASURY}")

    idle = u(STETH, "balanceOf(address)", [enc_addr(VAULT)], block)
    shares = u(STETH, "sharesOf(address)", [enc_addr(VAULT)], block)
    pooled = u(STETH, "getPooledEthByShares(uint256)", [enc_uint(shares)], block)
    mw = u(VAULT, "maxWithdraw(address)", [enc_addr(TREASURY)], block)
    ta = u(VAULT, "totalAssets()", (), block)
    ts = u(VAULT, "totalSupply()", (), block)
    cta = u(VAULT, "convertToAssets(uint256)", [enc_uint(1 * 10 ** 18)], block)
    print(f"## D. same-block controls")
    print(f"   idle stETH in vault        = {idle}")
    print(f"   stETH.sharesOf(vault)      = {shares}")
    print(f"   getPooledEthByShares(sh)   = {pooled}   (balanceOf control: {'MATCH' if pooled == idle else 'DIFF'})")
    print(f"   maxWithdraw(treasury)      = {mw}")
    print(f"   totalAssets / totalSupply  = {ta} / {ts}")
    print(f"   convertToAssets(1e18)      = {cta}")

    if not isinstance(idle, int):
        print("!! idle unreadable, aborting")
        return 1

    print(f"\n## A. exact withdrawal points (from=treasury, receiver=treasury)")
    pts = [
        ("1", 1),
        ("idle/2", idle // 2),
        ("idle-1", idle - 1),
        ("idle", idle),
        ("idle+1", idle + 1),
        ("idle+1e15", idle + 10 ** 15),
        ("published bound", PUBLISHED_BOUND),
        ("published bound+1", PUBLISHED_BOUND + 1),
        ("idle*1.005", idle * 1005 // 1000),
        ("idle*1.011", idle * 1011 // 1000),
        ("idle*1.012", idle * 1012 // 1000),
        ("hi=31e18", HI),
    ]
    res = {}
    for name, amt in pts:
        ok, why = withdraw(VAULT, amt, block, TREASURY)
        res[name] = ok
        print(f"   {name:<18} {amt:>22} -> {'OK' if ok else 'REVERT ' + why}")

    print(f"\n## B. sweep [idle .. idle*1.012], 24 points (success-set shape)")
    lo, hi = idle, idle * 1012 // 1000
    succ, fail = [], []
    for i in range(25):
        amt = lo + (hi - lo) * i // 24
        ok, why = withdraw(VAULT, amt, block, TREASURY)
        (succ if ok else fail).append(amt)
        tag = "OK    " if ok else "REVERT"
        print(f"   {tag} {amt:>22}  (idle{'+' if amt >= idle else '-'}{abs(amt - idle)})  {'' if ok else why[:90]}")
    print(f"   sweep: {len(succ)} OK / {len(fail)} REVERT")
    if succ and fail and min(succ) > max(fail):
        print("   VERDICT: NON-MONOTONE - a larger amount succeeds where a smaller one reverts")
    elif succ and fail:
        print("   VERDICT: monotone on this sweep (failures are the upper tail)")
    else:
        print("   VERDICT: sweep degenerate (all one outcome)")

    print(f"\n## C. determinism (3x each)")
    for name, amt in (("1", 1), ("published bound", PUBLISHED_BOUND)):
        outs = [withdraw(VAULT, amt, block, TREASURY)[0] for _ in range(3)]
        print(f"   withdraw({name}) -> {outs}")

    print("\n## E. derived")
    print(f"   published bound - idle = {PUBLISHED_BOUND - idle}")
    print(f"   ratio published_bound/idle = {PUBLISHED_BOUND / idle:.20f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
