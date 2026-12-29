#!/usr/bin/env python3
"""S82 / s55: is the +5,350 ppm SOAP overpay at block 19,468,269 REACHABLE?

Simulates the in-scope redeem path end-to-end with an eth_call STATE OVERRIDE (ipstETH
_balances = slot 2), the S26/S30 pattern: no fork, no transaction, nothing broadcast.

If redeemFromAmmPoolStEth (0x0d2ef998) reverts with IPOR_017 / ASSET_NOT_SUPPORTED at that
pin, the lens-based overpay was never reachable by an LP and the ppm is a reporting artefact.

Read-only: eth_call only.

  python3 legacy-redeem-sim.py <blk> <ipTokenAmountWei> [<blk> <amt> ...]
"""
import importlib.util
import json
import os
import sys
import urllib.request

from Crypto.Hash import keccak

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("soapmod", os.path.join(HERE, "legacy-numerator-soap.py"))
soapmod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(soapmod)
sel, call, words = soapmod.sel, soapmod.call, soapmod.words

ROUTER = soapmod.ROUTER
IPSTETH = soapmod.IPSTETH
STETH = soapmod.STETH
HOLDER = "0x1111111111111111111111111111111111111111"
RPC = os.environ.get("NYX_RPC", "https://rpc.mevblocker.io")


def kk(b):
    k = keccak.new(digest_bits=256)
    k.update(b)
    return k.hexdigest()


def slot_of(addr, slot):
    return "0x" + kk(bytes.fromhex(addr.lower()[2:].rjust(64, "0")) + slot.to_bytes(32, "big"))


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        res = json.load(r)
    if "error" in res:
        raise RuntimeError(str(res["error"]))
    return res["result"]


def sim(blk, ip_amt, bal_override=None):
    override = {IPSTETH: {"stateDiff": {slot_of(HOLDER, 2): f"{bal_override if bal_override is not None else ip_amt:064x}"}}}
    data = "0x0d2ef998" + HOLDER.lower()[2:].rjust(64, "0") + f"{ip_amt:064x}"
    try:
        out = rpc("eth_call", [{"from": HOLDER, "to": ROUTER, "data": data}, hex(blk), override])
    except RuntimeError as e:
        return f"REVERT {e}"
    w = [int(out[2 + 64 * i:2 + 64 * (i + 1)], 16) for i in range((len(out) - 2) // 64)]
    return w[0] if w else f"empty {out}"


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    pairs = [(int(argv[i]), int(argv[i + 1])) for i in range(1, len(argv) - 1, 2)]
    for blk, amt in pairs:
        m = soapmod.measure(blk)
        print(f"# blk {blk} supply={m['supply']} glpb={m['glpb']} soap={m['soap']} N={m['n']} rate_port={m['rate']}")
        for a in ([amt] if isinstance(amt, int) else amt):
            r = sim(blk, a)
            print(f"   redeem {a / 1e18:.6f} ipstETH -> {r if isinstance(r, str) else f'{r} wei stETH ({r / 1e18:.9f})'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
