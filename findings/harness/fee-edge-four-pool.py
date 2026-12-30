#!/usr/bin/env python3
"""s87: does the S94/M-339 instant-withdraw bound identity hold on every pool's AM vault,
and at which fee?

S94 proved, for the stETH AM vault only:

    largest successful IERC4626.withdraw(X) from the treasury  ==  ceil(idle*1e18/(1e18-fee))
    idle = asset.balanceOf(AM), fee = WithdrawManager.getWithdrawFee()

This probe measures the same three terms on all four in-scope lanes (stETH, weETH, USDC, USDT)
at ONE pin and one call per bisection step:

  idle       asset.balanceOf(AM treasury-side vault)
  mw         AM.maxWithdraw(treasury)              (the ERC-4626 share cap)
  X_obs      largest X in [1, mw] with eth_call from=treasury
             to=AM withdraw(X, treasury, treasury) NOT reverting   (bisection, monotone at a pin)
  model      ceil(idle*1e18/(1e18-fee_global))     residual = X_obs - model

For each pool also the S110 crossing: f* = smallest fee with ceil(idle*1e18/(1e18-f)) >= mw,
i.e.  f < f* liquidity (idle) binds, f > f* share cap binds.  Distance f* - fee_global printed.

Read-only: eth_call only.  No transaction, no fork, no gate op.
usage: RPC=https://eth.drpc.org python3 fee-edge-four-pool.py [block]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel, call, as_int, word, addr_word = nav.sel, nav.call, nav.as_int, nav.word, nav.addr_word
nav.RPC = os.environ.get("RPC", "https://eth.drpc.org")

WITHDRAW_MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
WAD = 10 ** 18

# name -> (asset, AM vault, treasury, decimals)     (addresses from S24 / S57 tables, re-read below)
POOLS = {
    "stETH": ("0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84",
              "0xb8a451107a9f87fde481d4d686247d6e43ed715e",
              "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E", 18),
    "weETH": ("0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee",
              "0x087b40429637F5366175b1C9379613b01d00a860",
              "0xcC2fF2D38666723ea56c122097F6215B90d74196", 18),
    "USDC": ("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
             "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",
             "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9", 6),
    "USDT": ("0xdAC17F958D2ee523a2206206994597C13D831ec7",
             "0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e",
             "0x28BC58e600eF718B9E97d294098abecb8c96b687", 6),
}

WITHDRAW_SEL = sel("withdraw(uint256,address,address)")


def can_withdraw(am, treasury, amount, block):
    data = WITHDRAW_SEL + word(amount) + addr_word(treasury) + addr_word(treasury)
    try:
        nav.rpc("eth_call", [{"from": treasury, "to": am, "data": data}, hex(block)])
        return True, None
    except RuntimeError as e:
        return False, str(e)[:120]


def largest_ok(am, treasury, mw, block):
    lo, hi = 0, mw                       # invariant: ok(lo), not ok(hi+1) is not needed
    if mw == 0:
        return 0, "mw=0 (no shares / no idle)"
    ok, err = can_withdraw(am, treasury, 1, block)
    if not ok:
        return None, err                 # vault refuses even 1 unit -> not a sized bound
    ok_hi, err_hi = can_withdraw(am, treasury, mw, block)
    if ok_hi:
        return mw, "mw-payable"
    lo, hi = 1, mw                       # ok(lo) True, ok(hi) False
    while hi - lo > 1:
        mid = (lo + hi) // 2
        ok, _ = can_withdraw(am, treasury, mid, block)
        if ok:
            lo = mid
        else:
            hi = mid
    return lo, f"next fails: {err_hi or 'revert'}"


def model_bound(fee, idle):
    if fee >= WAD:
        return None
    return -(-idle * WAD // (WAD - fee))


def crossing_fee(idle, mw):
    if model_bound(0, idle) >= mw:
        return 0
    lo, hi = 0, WAD - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if model_bound(mid, idle) >= mw:
            hi = mid
        else:
            lo = mid + 1
    return lo


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else as_int(nav.rpc("eth_blockNumber", [])) - 1
    fee = as_int(call(WITHDRAW_MANAGER, sel("getWithdrawFee()"), block))
    print(f"# fee-edge-four-pool rpc={nav.RPC} block={block} fee(global)={fee} ({fee/1e16:.6f}%)")
    rows = []
    for name, (asset, am, tre, dec) in POOLS.items():
        idle = as_int(call(asset, sel("balanceOf(address)") + addr_word(am), block))
        mw = as_int(call(am, sel("maxWithdraw(address)") + addr_word(tre), block))
        shares = as_int(call(am, sel("balanceOf(address)") + addr_word(tre), block))
        nav_v = as_int(call(am, sel("convertToAssets(uint256)") + word(shares), block))
        model = model_bound(fee, idle)
        x_obs, why = largest_ok(am, tre, mw, block)
        residual = None if x_obs is None else x_obs - model
        implied = None
        if x_obs:
            implied = WAD - (idle * WAD // x_obs)      # fee the vault actually applied (lower bound)
        fstar = crossing_fee(idle, mw) if mw else None
        rows.append((name, dec, idle, mw, nav_v, model, x_obs, residual, implied, fstar, why))
        print(f"\n== {name} am={am} treasury={tre}")
        print(f"   idle={idle}  mw={mw}  nav(convertToAssets)={nav_v}"
              f"  {'NAV==mw' if nav_v == mw else 'NAV!=mw'}")
        print(f"   model ceil(idle/(1-fee)) = {model}")
        print(f"   X_obs (largest non-reverting withdraw) = {x_obs}   residual={residual}   [{why}]")
        if implied is not None:
            print(f"   implied fee from X_obs = {implied} ({implied/1e16:.6f}%)  vs global {fee} ({fee/1e16:.6f}%)")
        if fstar is not None:
            print(f"   crossing f* = {fstar} ({fstar/1e16:.6f}%)  distance f*-fee = {fstar-fee} "
                  f"({(fstar-fee)/1e16:.6f} pp)  => at live fee "
                  f"{'liquidity binds' if model < mw else 'SHARE CAP binds'}")

    print("\n# TABLE (wei unless noted)")
    print(f"{'pool':6}{'idle':>22}{'mw':>22}{'X_obs':>22}{'residual':>10}{'f* pp':>12}{'live pp':>10}")
    for (name, dec, idle, mw, nav_v, model, x_obs, residual, implied, fstar, why) in rows:
        fp = f"{fstar/1e16:.4f}" if fstar is not None else "-"
        print(f"{name:6}{idle:>22}{mw:>22}{str(x_obs):>22}{str(residual):>10}{fp:>12}{fee/1e16:>10.4f}")


if __name__ == "__main__":
    main()
