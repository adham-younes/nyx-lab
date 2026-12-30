#!/usr/bin/env python3
"""S104 / s77: close M-365's "a non-instant market leg fell" clause, and attribute the DAI 0.424x
exit ceiling to a LIQUIDITY wall rather than the ERC-4626 value check.

M-365 (S100) observed the DAI instant-withdraw bound rise +4,702,406,656 wei over 2,010 blocks with
`idle` bit-identical and gross (net + unrealized fee) flat, and INFERRED: "instant liquidity rose
4.70e9 wei with gross flat => a non-instant market leg fell by the same amount."

This probe tests that at the two S100 pins (26,737,600 / 26,739,610):

  A. per-market inventory: every non-zero `totalAssetsInMarket(id)` over ids 1..64 + 200000..200005,
     plus `idle`, the rewardsClaimManager term and the fee -> are any *stored* legs different?
  B. the two DAI withdraw walls, decoded from revert data:
       - value wall : ERC-4626 ERC4626ExceededMaxWithdraw(owner, assets, maxAssets) via a
         debug_traceCall of withdraw(3*maxWithdraw); maxAssets = the inside maxWithdraw.
       - liquidity wall : withdraw(bound) ok vs withdraw(bound+1) reverts `Dai/insufficient`
         (the token runs out during the market drain), with from = the treasury (the share owner).
     If bound+1 reverts `Dai/insufficient` and not 0xfe9cceec, the 0.424 ceiling is liquidity.

Read-only: eth_call / debug_traceCall (callTracer) / eth_getStorageAt only. No transaction, no fork.
usage: RPC=https://eth.drpc.org python3 dai-leg-inventory.py [pin ...]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel, call, as_int, word, addr_word = nav.sel, nav.call, nav.as_int, nav.word, nav.addr_word
RPC = os.environ.get("RPC", "https://eth.drpc.org")
nav.RPC = RPC

VAULT = "0x20e934c725b6703f0ac696f1689008057db9ac44"
TREASURY = "0xed7d74aa7eb1f12f83da36dfac1de2257b4e7523"
DAI = "0x6B175474E89094C44Da98b954EedeAC495271d0F"
# PLASMA_VAULT_REWARDS_CLAIM_MANAGER_ADDRESS, 47-source build (see S97/M-352)
S_RCM = "0x08c469289c3f85d9b575f3ae9be6831541ff770a06ea135aa343a4de7c962d00"

# S100/M-363 instant-withdraw bounds at the two pins (from the engagement record)
BOUND = {26737600: 2634863864092645476517, 26739610: 2634863864097347883173}

MARKET_IDS = list(range(1, 65)) + list(range(200000, 200006))


def u(to, sig, args=(), block=None):
    r, err = call(to, sel(sig) + "".join(args), block), None
    return as_int(r)


def call_from(to, data, frm, block):
    return nav.rpc("eth_call", [{"from": frm, "to": to, "data": data}, hex(block)])


def withdraw_ok(amount, pin):
    data = sel("withdraw(uint256,address,address)") + word(amount) + addr_word(TREASURY) + addr_word(TREASURY)
    try:
        call_from(VAULT, data, TREASURY, pin)
        return True, None
    except Exception as e:
        return False, str(e)[:90]


def frames(node, acc=None):
    acc = acc if acc is not None else []
    acc.append(node)
    for c in node.get("calls") or []:
        frames(c, acc)
    return acc


def erc4626_inside(pin):
    """maxAssets carried by ERC4626ExceededMaxWithdraw on a deliberately-oversized withdraw."""
    mw = u(VAULT, "maxWithdraw(address)", [addr_word(TREASURY)], pin)
    data = sel("withdraw(uint256,address,address)") + word(3 * mw) + addr_word(TREASURY) + addr_word(TREASURY)
    tr = nav.rpc("debug_traceCall", [{"to": VAULT, "from": TREASURY, "data": data},
                                     hex(pin), {"tracer": "callTracer"}])
    out = tr.get("output") or ""
    if out[:10] != "0xfe9cceec":
        return mw, None, f"no ERC4626 revert (err={tr.get('error')}, out={out[:10]})"
    assets = int(out[10 + 64:10 + 128], 16)
    max_assets = int(out[10 + 128:10 + 192], 16)
    return mw, max_assets, f"assets={assets}"


def main():
    pins = [int(a) for a in sys.argv[1:]] or [26737600, 26739610]
    print(f"# S104 dai-leg-inventory rpc={RPC} vault={VAULT} treasury={TREASURY}")
    inv = {}
    for pin in pins:
        print(f"\n===== pin {pin}")
        idle = u(DAI, "balanceOf(address)", [addr_word(VAULT)], pin)
        ta = u(VAULT, "totalAssets()", [], pin)
        fee = u(VAULT, "getUnrealizedManagementFee()", [], pin)
        rcm_addr = "0x" + hex(int(nav.rpc("eth_getStorageAt", [VAULT, S_RCM, hex(pin)]), 16))[2:].rjust(40, "0")[-40:]
        rcm = u(rcm_addr, "balanceOf()", [], pin)
        mk = {}
        for mid in MARKET_IDS:
            v = u(VAULT, "totalAssetsInMarket(uint256)", [hex(mid)[2:].rjust(64, "0")], pin)
            if v:
                mk[mid] = v
        inv[pin] = (idle, ta, fee, rcm, mk)
        print(f"  idle (DAI.balanceOf(vault)) = {idle}")
        print(f"  non-zero totalAssetsInMarket = {mk}")
        print(f"  rewardsClaimManager {rcm_addr} balanceOf() = {rcm}")
        print(f"  unrealizedManagementFee      = {fee}")
        print(f"  totalAssets()                = {ta}")
        print(f"  identity idle+markets+rcm-fee == totalAssets : {idle + sum(mk.values()) + rcm - fee} "
              f"residual {ta - (idle + sum(mk.values()) + rcm - fee)}")
        mw, inside, note = erc4626_inside(pin)
        print(f"  [value wall] maxWithdraw(public)={mw}  ERC4626 inside maxAssets={inside}  ({note})")
        if inside:
            print(f"               slack inside-public = {inside - mw} wei  (ratio {inside / mw:.6f})")
        b = BOUND.get(pin)
        if b:
            ok0, _ = withdraw_ok(b - 1, pin)
            ok1, e1 = withdraw_ok(b, pin)
            ok2, e2 = withdraw_ok(b + 1, pin)
            print(f"  [liquidity wall] withdraw(bound-1)={ok0}  withdraw(bound)={ok1}  withdraw(bound+1)={ok2}"
                  f"  reason(bound+1)={e2}")
    if len(pins) >= 2:
        a, z = pins[0], pins[-1]
        ia, ta, fa, ra, ma = inv[a]
        iz, tz, fz, rz, mz = inv[z]
        print(f"\n===== delta {a} -> {z}  ({z - a} blocks)")
        print(f"  delta idle        = {iz - ia}")
        for mid in sorted(set(ma) | set(mz)):
            print(f"  delta market[{mid:>6}] = {mz.get(mid, 0) - ma.get(mid, 0)}"
                  f"   ({ma.get(mid, 0)} -> {mz.get(mid, 0)})")
        print(f"  delta rcm         = {rz - ra}")
        print(f"  delta fee         = {fz - fa}")
        print(f"  delta totalAssets = {tz - ta}")
        print(f"  => any stored leg (idle / markets / rcm) non-zero delta? "
              f"{any([iz - ia, rz - ra] + [mz.get(m, 0) - ma.get(m, 0) for m in set(ma) | set(mz)])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
