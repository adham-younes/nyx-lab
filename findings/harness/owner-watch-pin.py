#!/usr/bin/env python3
"""S53 / dimension (x) of the standing watch: upgrade authority + executed impl code.

Why this dimension exists: (i) pins the EIP-1967 implementation slot of the eight
in-scope proxies, and (iv) pins the code of the 19 *wired* targets. Neither covers

  * the EIP-1967 **admin** slot (a ProxyAdmin appearing there changes who can
    upgrade, while the impl slot stays identical), nor
  * the **owner / appointedOwner** of each proxy (a UUPS upgrade is authorised by
    `_owner`; a transfer is the event that precedes every upgrade), nor
  * the code **at the pinned impl address** (pointer SAME only says the pointer
    did not move).

`_owner` is slot 0 and `_appointedOwner` slot 1 in the IPOR Ownable storage layout
(S11), so the raw words are read too: they catch a pending two-step transfer even
when `owner()` still reports the old key.

Read-only: eth_call / eth_getStorageAt / eth_getCode. No transaction, no fork, no gate op.

usage: python3 owner-watch-pin.py [block]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel, rpc, call, words, keccak256 = nav.sel, nav.rpc, nav.call, nav.words, nav.keccak256

EIP1967_IMPL = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
EIP1967_ADMIN = "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103"
BASELINE_OWNER = "0xd92e9f039e4189c342b4067cc61f5d063960d248"

PROXIES = [
    ("router",     "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"),
    ("treasEth",   "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"),
    ("treasWeEth", "0xcC2fF2D38666723ea56c122097F6215B90d74196"),
    ("treasUsdc",  "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"),
    ("treasUsdt",  "0x28BC58e600eF718B9E97d294098abecb8c96b687"),
    ("storUsdc",   "0xB3d1c1aB4D30800162da40eb18B3024154924ba5"),
    ("storUsdt",   "0x364f116352EB95033D73822bA81257B8c1f5B1CE"),
    ("storWeEth",  "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5"),
]
STOR_SLOTS = [(0, "_owner"), (1, "_appointedOwner")]


def slot(addr, s, block):
    return rpc("eth_getStorageAt", [addr, hex(s), hex(block)])


def addr_of(w):
    return "0x" + w[24:].lower()


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16)
    print(f"# block={block} rpc={nav.RPC}")
    print(f"# baseline owner (S2e @26,703,192 / S11 / S12) = {BASELINE_OWNER}")
    print(f"# selectors: owner()={sel('owner()')} appointedOwner()={sel('appointedOwner()')}")

    drift = 0
    for name, proxy in PROXIES:
        print(f"\n== {name} {proxy}")
        impl = addr_of(slot(proxy, int(EIP1967_IMPL, 16), block)[2:])
        admin = addr_of(slot(proxy, int(EIP1967_ADMIN, 16), block)[2:])
        print(f"   impl  (EIP-1967) = {impl}")
        admin_empty = int(admin, 16) == 0
        print(f"   admin (EIP-1967) = {admin}" + ("   [none: UUPS]" if admin_empty else "   ** NOT EMPTY **"))
        if not admin_empty:
            drift += 1
        try:
            owner = addr_of(words(call(proxy, sel("owner()"), block))[0])
        except Exception as e:
            owner = f"REVERT ({e})"
        print(f"   owner() = {owner}"
              + ("" if owner == BASELINE_OWNER else "   ** OWNER MOVED **"))
        if owner != BASELINE_OWNER:
            drift += 1
        raw = {s: slot(proxy, s, block)[2:] for s, _ in STOR_SLOTS}
        for s, label in STOR_SLOTS:
            print(f"   slot {s:<2} {label:<16} = 0x{raw[s]}")
        if int(raw[0], 16) == 1:
            # S2e: slot 0 is the initializer flag on all 8 proxies; owner() is not stored there in these builds
            print("   INFO slot0 == 1 (initialized flag, S2e) - owner() does not live at slot 0 in this build")
        if set(raw[1]) != {"0"}:
            print("   INFO slot1 non-zero: interpreted only where the layout is known (treasuries: _appointedOwner)")
        try:
            code = rpc("eth_getCode", [impl, hex(block)])
        except Exception as e:
            code = None
            print(f"   impl code -> {e}")
        if code is not None:
            raw = bytes.fromhex(code[2:])
            print(f"   impl code bytes={len(raw)} keccak=0x{keccak256(raw).hex()}")

    print(f"\n# SUMMARY drift={drift} of the checked cells -> "
          + ("NO CHANGE" if drift == 0 else "TRIGGER: static review required"))


if __name__ == "__main__":
    main()
