#!/usr/bin/env python3
"""Deployed dispatch table vs verified ABI: find selectors the bytecode dispatches but the ABI omits.

Read-only: eth_getCode / eth_call / eth_blockNumber plus Sourcify v2 metadata. No transaction.

    python3 findings/harness/dispatch-vs-abi.py [--probe]

For every in-scope implementation (and the 4 immutable ipTokens) it
  1. pulls runtime bytecode at one head pin,
  2. extracts selectors that sit in a real dispatch comparison (PUSH4 <sel> ... EQ/GT/LT),
  3. pulls the verified ABI (Sourcify v2) and computes its 4-byte selectors,
  4. prints the three sets: abi-only, bytecode-only (=> hidden or library/inlined), both,
  5. with --probe, eth_calls each bytecode-only selector from 0x..dEaD and records the
     revert string / return head (a dispatched selector that answers differently from a
     random control selector is a reachable, un-ABI'd entry point).
"""
import hashlib
import json
import sys
import urllib.request

RPC = "https://eth.drpc.org"
DEAD = "0x000000000000000000000000000000000000dEaD"
UA = {"content-type": "application/json", "user-agent": "nyx/1.0 (+read-only)"}

SCOPE = [
    ("impl IporProtocolRouterEthereum", "0xcc735caf5354415308dbd826e9734a70b69461d6"),
    ("impl AmmTreasuryBaseV2 stETH", "0x30ae182cc30d312dd4f2824c635b8dc5f805153c"),
    ("impl AmmTreasuryBaseV2 weETH", "0xb1c0ccb170f0af6ec8ad6a8622d0136fb744f0c0"),
    ("impl AmmTreasury legacy USDC", "0x866d6c951c4b29120e5a545440280ad8d4a0eb49"),
    ("impl AmmTreasury legacy USDT", "0xabcb3ad4f5ec4f662c4e253916d952244049a82b"),
    ("impl AmmStorage legacy USDC", "0x91c35e8edc103468692d2394b48b0b3d228f6ab1"),
    ("impl AmmStorage legacy USDT", "0x622827f76a106aa9f4399d8e2f5ff9822a593f2e"),
    ("impl AmmStorageBaseV1 weETH", "0x4f4f1613e9bb13e874d1d066dfeb2aacfe84ef8c"),
    ("impl AmmStorageBaseV1 stETH", "0x95257efe3ab9d36969d0014553eafcdca594a281"),
    ("ipUSDC", "0x7c0e72f431FD69560D951e4C04A4de3657621a88"),
    ("ipUSDT", "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6"),
    ("ipweETH", "0xaC5B04988BC71bEE96f8D93040777Db3ef166125"),
    ("ipstETH", "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c"),
]

# The addresses an external caller actually hits: the 8 UUPS proxies, whose own code is only
# the ERC1967 proxy shim (the delegated impl tables are in SCOPE above).
PROXIES = [
    ("proxy IporProtocolRouterProxy", "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"),
    ("proxy AmmTreasuryEthProxy", "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E"),
    ("proxy AmmTreasuryWeEthProxy", "0xcC2fF2D38666723ea56c122097F6215B90d74196"),
    ("proxy AmmTreasuryUsdcProxy", "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"),
    ("proxy AmmTreasuryUsdtProxy", "0x28BC58e600eF718B9E97d294098abecb8c96b687"),
    ("proxy AmmStorageUsdcProxy", "0xB3d1c1aB4D30800162da40eb18B3024154924bA5"),
    ("proxy AmmStorageUsdtProxy", "0x364f116352EB95033D73822bA81257B8c1f5B1CE"),
    ("proxy AmmStorageWeEthProxy", "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3B5"),
]

OP_EQ, OP_GT, OP_LT = 0x14, 0x11, 0x10
PUSH4 = 0x63


def rpc(method, params, url=RPC):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, data=body, headers=UA)
    with urllib.request.urlopen(req, timeout=45) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def keccak(b):
    try:
        from Crypto.Hash import keccak as _k

        h = _k.new(digest_bits=256)
        h.update(b)
        return h.digest()
    except ImportError:
        raise SystemExit("pycryptodome missing: python3 -m pip install pycryptodome")


def dispatch_selectors(code):
    """Opcode-aligned scan: PUSH4 immediates, plus those followed by a dispatch comparison."""
    all4, dispatched, ctx = set(), {}, {}
    i, n = 0, len(code)
    while i < n:
        op = code[i]
        if 0x60 <= op <= 0x7F:  # PUSH1..PUSH32
            width = op - 0x5F
            imm = code[i + 1 : i + 1 + width]
            if op == PUSH4 and len(imm) == 4:
                sel = imm.hex()
                all4.add(sel)
                after = code[i + 5 : i + 11]
                # EQ / DUP1|DUP2 + EQ / DUP2 + GT|LT  => real dispatch comparison
                if after[:1] == bytes([OP_EQ]) or (
                    len(after) > 1 and after[0] in (0x80, 0x81, 0x82) and after[1] in (OP_EQ, OP_GT, OP_LT)
                ):
                    dispatched[sel] = len(dispatched)
                    ctx[sel] = (hex(PUSH4) + sel + after.hex())
            i += 1 + width
        else:
            i += 1
    return all4, dispatched, ctx


def canonical(t):
    """Canonical ABI type string (tuples expanded, arrays preserved)."""
    if t.get("type", "").startswith("tuple"):
        inner = "(" + ",".join(canonical(c) for c in t.get("components", [])) + ")"
        return inner + t["type"][len("tuple") :]
    return t["type"]


def abi_selectors(abi):
    out = {}
    for e in abi or []:
        if e.get("type") != "function":
            continue
        sig = e["name"] + "(" + ",".join(canonical(i) for i in e.get("inputs", [])) + ")"
        out[keccak(sig.encode())[:4].hex()] = sig
    return out


def short(t):
    return t


def sourcify_abi(addr):
    url = f"https://sourcify.dev/server/v2/contract/1/{addr}?fields=abi,compilation"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "nyx/1.0"}), timeout=60) as r:
            j = json.loads(r.read())
        return j.get("abi")
    except Exception as e:  # noqa: BLE001
        return {"__error__": str(e)}


def main():
    probe = "--probe" in sys.argv
    head = int(rpc("eth_blockNumber", []), 16)
    print(f"# dispatch-vs-abi head={head} ({hex(head)}) rpc={RPC}")

    for name, addr in SCOPE + PROXIES:
        code_hex = rpc("eth_getCode", [addr, hex(head)])
        code = bytes.fromhex(code_hex[2:]) if code_hex and code_hex != "0x" else b""
        all4, disp, ctx = dispatch_selectors(code)
        abi = sourcify_abi(addr)
        abis = abi_selectors(abi) if isinstance(abi, list) else {}
        only_abi = sorted(set(abis) - set(disp))
        only_bc = sorted(set(disp) - set(abis))
        both = sorted(set(abis) & set(disp))
        print(f"\n== {name} {addr} code={len(code)}B push4={len(all4)} dispatch={len(disp)} abi={len(abis)} both={len(both)}")
        if isinstance(abi, dict):
            print(f"   sourcify: {abi.get('__error__')}")
        print(f"   abi-only      ({len(only_abi)}): " + ", ".join(f"{s}:{abis[s]}" for s in only_abi))
        print(f"   bytecode-only ({len(only_bc)}): " + ", ".join(only_bc))
        for sel in only_bc:
            print(f"     ctx {sel}: {ctx.get(sel)}")
        if probe and only_bc:
            for sel in only_bc:
                try:
                    ret = rpc("eth_call", [{"to": addr, "from": DEAD, "data": "0x" + sel + "00" * 128}, hex(head)])
                    print(f"     probe {sel}: OK ret={ret[:74]}")
                except Exception as e:  # noqa: BLE001
                    print(f"     probe {sel}: revert {e}")
            for ctl in ("0xdeadbeef", "0x12345678"):
                try:
                    ret = rpc("eth_call", [{"to": addr, "from": DEAD, "data": ctl + "00" * 128}, hex(head)])
                    print(f"     control {ctl}: OK ret={ret[:74]}")
                except Exception as e:  # noqa: BLE001
                    print(f"     control {ctl}: revert {e}")


if __name__ == "__main__":
    main()
