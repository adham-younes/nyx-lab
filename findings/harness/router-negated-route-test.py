#!/usr/bin/env python3
"""s60 bookkeeping: route-test the two negated dispatch keys never called through the router.

0x2dbbdc5a IAmmOpenSwapLens.getAmmOpenSwapServicePoolConfiguration(address)
0xac861561 IAmmPoolsService.getAmmPoolServiceConfiguration(address)

Read-only eth_call from an unprivileged EOA and from the owner identity (no tx).
IPOR_012 = ROUTER_INVALID_SIGNATURE (unrouted); IPOR_014 = owner gate reached (routed);
any other revert / return = routed through a service.
"""
import json
import time
import urllib.request

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
EOA = "0x000000000000000000000000000000000000dEaD"
OWNER = "0xD92E9F039E4189c342b4067Cc61f5d063960d248"
RPCS = ["https://eth.drpc.org", "https://ethereum-rpc.publicnode.com", "https://eth.mevblocker.io"]

USDC = "a0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
ZERO = "00" * 32

CASES = [
    ("getAmmPoolServiceConfiguration(USDC)", "0xac861561", USDC),
    ("getAmmPoolServiceConfiguration(0)", "0xac861561", ZERO),
    ("getAmmOpenSwapServicePoolConfiguration(USDC)", "0x2dbbdc5a", USDC),
    ("getAmmOpenSwapServicePoolConfiguration(0)", "0x2dbbdc5a", ZERO),
    ("CONTROL deadbeef", "0xdeadbeef", ""),
]


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for url in RPCS:
        for _ in range(2):
            try:
                req = urllib.request.Request(url, data=body, headers={"content-type": "application/json"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    return json.loads(r.read())
            except Exception as e:  # noqa: BLE001
                last = e
            time.sleep(2)
    raise RuntimeError(f"{method} failed: {last}")


def decode_err(msg):
    if not msg:
        return "no revert"
    if msg == "0x":
        return "revert() empty"
    if msg.startswith("0x08c379a0"):
        b = bytes.fromhex(msg[10:])
        off = int.from_bytes(b[:32], "big")
        ln = int.from_bytes(b[off:off + 32], "big")
        return "Error(" + b[off + 32:off + 32 + ln].decode(errors="replace") + ")"
    return msg


def call(blk, frm, sel, arg):
    data = sel + arg
    j = rpc("eth_call", [{"from": frm, "to": ROUTER, "data": data}, blk])
    if "error" in j:
        msg = j["error"].get("data") or j["error"].get("message")
        return "REVERT " + (decode_err(msg) if isinstance(msg, str) else str(msg))
    res = j.get("result") or ""
    return f"RETURN {res[:96]} (len {max(0, len(res) - 2) // 2} B)"


blk = rpc("eth_blockNumber", [])["result"]
print(f"# router {ROUTER} block={blk} ({int(blk, 16)})")
for frm, label in ((EOA, "EOA 0x..dEaD"), (OWNER, "OWNER 0xD92E")):
    print(f"## from {label}")
    for name, sel, arg in CASES:
        print(f"   {sel}  {name:46} -> {call(blk, frm, sel, arg)}")
