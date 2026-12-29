#!/usr/bin/env python3
"""S95 / s68: does the stETH withdraw-fee identity generalise to the other IPOR AM vaults?

S94/M-339 measured, on the stETH vault only, that the largest instant `withdraw()` is
`ceil(idle * 1e18 / (1e18 - fee))` where `fee = WithdrawManager.getWithdrawFee()`. That model
was wrong for 40 ticks on one vault, so it is checked here on every other IPOR AM vault that the
pools service advertises (USDC, USDT, DAI) plus the weETH vault, at one block pin:

  A. EIP-1967 implementation (are these even the same contract?)
  B. asset(), idle = asset.balanceOf(vault), totalAssets(), totalSupply()
  C. instant-withdrawal fuse array length (slot CFG_PLASMA_VAULT_INSTANT_WITHDRAWAL_FUSES_ARRAY)
  D. WithdrawManager (slot WITHDRAW_MANAGER) + getWithdrawFee() + getSharesToRelease()
  E. identity: withdraw(model) OK and withdraw(model+1) REVERT, from the treasury (the share owner),
     with withdraw(1) printed as the `lo` control (method rule 41)

Read-only: eth_call / eth_getStorageAt / eth_blockNumber. No transaction, no fork.
usage: python3 am-vault-fee-family.py [block]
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

S_FUSES = 0xd243afa3da07e6bdec20fdd573a17f99411aa8a62ae64ca2c426d3a86ae0ac00
S_WITHDRAW_MANAGER = 0xb37e8684757599da669b8aea811ee2b3693b2582d2c730fab3f4965fa2ec3e11
S_EIP1967_IMPL = 0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc

USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
DAI = "0x6B175474E89094C44Da98b954EedeAC495271d0F"
WEETH = "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee"

VAULTS = [
    ("USDC", "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",
     "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9", USDC, 6),
    ("USDT", "0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e",
     "0x28BC58e600eF718B9E97d294098abecb8c96b687", USDT, 6),
    ("DAI", "0x20e934c725b6703f0ac696f1689008057db9ac44",
     None, DAI, 18),
    ("weETH", "0x087b40429637F5366175b1C9379613b01d00a860",
     "0xcC2fF2D38666723ea56c122097F6215B90d74196", WEETH, 18),
]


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
        return None, str(e)[:300]


def u(to, sig, args=(), block="latest", frm=None):
    r, err = call_raw(to, sel(sig) + "".join(args), block, frm)
    if err:
        return "ERR:" + err[:100]
    return int(r, 16) if r not in ("0x", "") else 0


def sto(addr, slot, block):
    return int(rpc("eth_getStorageAt", [addr, hex(int(slot)), block]), 16)


def as_addr(w):
    return "0x" + hex(w)[2:].rjust(40, "0")[-40:]


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else None
    bh = int(arg) if arg and arg != "latest" else int(rpc("eth_blockNumber", []), 16)
    block = hex(bh)
    print(f"# block={bh} ({block})  eth_call/getStorageAt only, no tx")
    for name, vault, tre, asset, dec in VAULTS:
        print(f"\n===== {name} vault={vault} treasury={tre} asset={asset} dec={dec}")
        print(f"  A. EIP-1967 impl        = {as_addr(sto(vault, S_EIP1967_IMPL, block))}")
        a = u(vault, "asset()", (), block)
        print(f"     asset()              = {as_addr(a) if isinstance(a, int) else a}"
              f" ({'MATCH' if isinstance(a, int) and as_addr(a).lower() == asset.lower() else 'DIFF'})")
        idle = u(asset, "balanceOf(address)", [enc_addr(vault)], block)
        ta = u(vault, "totalAssets()", (), block)
        ts = u(vault, "totalSupply()", (), block)
        print(f"  B. idle in vault        = {idle}  ({idle / 10**dec:.6f})")
        print(f"     totalAssets()        = {ta}")
        print(f"     totalSupply()        = {ts}")
        n = sto(vault, S_FUSES, block)
        print(f"  C. fuse array length    = {n}")
        wm = as_addr(sto(vault, S_WITHDRAW_MANAGER, block))
        fee = u(wm, "getWithdrawFee()", (), block)
        rel = u(wm, "getSharesToRelease()", (), block)
        print(f"  D. withdrawManager      = {wm}")
        print(f"     getWithdrawFee()     = {fee}")
        print(f"     getSharesToRelease() = {rel}")
        fee_measured = wm != "0x" + "0" * 40 and isinstance(fee, int) and not str(fee).startswith("ERR")
        if wm == "0x" + "0" * 40:
            print("     NOTE: WITHDRAW_MANAGER slot is zero => this is a DIFFERENT vault layout;")
            print("           anyway getWithdrawFee() answered by address(0) => fee = UNMEASURED, not 0")
        if tre is None:
            print("  E. identity            SKIPPED (no known share holder for this vault)")
            continue
        shares = u(vault, "balanceOf(address)", [enc_addr(tre)], block)
        mw = u(vault, "maxWithdraw(address)", [enc_addr(tre)], block)
        print(f"     shares(treasury)     = {shares}")
        print(f"     maxWithdraw(treasury)= {mw}")
        wsel = sel("withdraw(uint256,address,address)")

        def wd(amt):
            return call_raw(vault, wsel + enc_uint(amt) + enc_addr(tre) + enc_addr(tre), block, tre)

        if fee_measured and isinstance(idle, int) and idle:
            model = -(-idle * 10 ** 18 // (10 ** 18 - fee))
            _, e1 = wd(1)
            _, elo = wd(model)
            _, ehi = wd(model + 1)
            print(f"  E. fee identity bound = ceil(idle*1e18/(1e18-fee)) = {model}")
            print(f"     withdraw(1)        -> {'OK' if not e1 else 'REVERT ' + e1[:110]}   (lo control)")
            print(f"     withdraw(model)    -> {'OK' if not elo else 'REVERT ' + elo[:110]}")
            print(f"     withdraw(model+1)  -> {'OK (model is NOT the bound)' if not ehi else 'REVERT ' + ehi[:110]}")
            print(f"     gap/idle           = {(model - idle) / idle:.20f}")
            print(f"     fee/(1e18-fee)     = {fee / (10 ** 18 - fee):.20f}")
            continue

        # fee UNMEASURED: bind the real instant-withdraw limit by bisection over [1, maxWithdraw]
        if not isinstance(mw, int) or mw < 2:
            print("  E. bound               SKIPPED (no share NAV to withdraw)")
            continue
        _, e_lo = wd(1)
        _, e_hi = wd(mw)
        print(f"  E. fee unmeasured -> bisect the real withdraw bound (steps=80, rule 38)")
        print(f"     withdraw(1)          -> {'OK' if not e_lo else 'REVERT ' + e_lo[:110]}   (lo control)")
        print(f"     withdraw(maxWithdraw)-> {'OK (FULL NAV instantly payable)' if not e_hi else 'REVERT ' + e_hi[:110]}")
        if e_lo:
            print("     lo reverts -> no bound can be quoted (rule 41)")
            continue
        if not e_hi:
            print(f"     bound = maxWithdraw(treasury) = {mw} (idle {idle}, fuses can cover the rest)")
            print(f"     bound/idle = {mw / idle:.6f}x  => the fuse array IS the liquidity source here")
            continue
        lo, hi, steps = 1, mw, 0
        while hi - lo > 1 and steps < 80:
            mid = (lo + hi) // 2
            _, e = wd(mid)
            if e:
                hi = mid
            else:
                lo = mid
            steps += 1
        print(f"     bound = {lo}  first reverting = {hi}  width = {hi - lo}  steps = {steps}")
        print(f"     bound/idle = {lo / idle:.6f}x   bound/maxWithdraw = {lo / mw:.6f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
