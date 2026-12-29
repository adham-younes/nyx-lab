#!/usr/bin/env python3
"""M-308: route test with the compiler-derived emergency selectors + a control.

Read-only eth_call from an unprivileged EOA. IPOR_012 = unrouted, IPOR_014 = owner gate
reached (routed), anything else = routed through another service.
"""
import json
import time
import urllib.request

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
EOA = "0x000000000000000000000000000000000000dEaD"
RPCS = ["https://eth.drpc.org", "https://ethereum-rpc.publicnode.com", "https://eth.mevblocker.io"]

CASES = [
    ("emergencyCloseSwapsStEth", "0xe4340da9"),
    ("emergencyCloseSwapsUsdt", "0x4928bf86"),
    ("emergencyCloseSwapsUsdc", "0xb0639519"),
    ("emergencyCloseSwapsDai", "0xfb4c5519"),
    ("getIpTokenExchangeRate", "0x07b540e8"),
    ("closeSwapsStEth", "0x9606f781"),
    ("CONTROL random", "0xdeadbeef"),
    ("CONTROL governance transferToTreasury", "0x9dd267e6"),
    ("near-miss emergStEth -1", "0xe4340da8"),
    ("near-miss emergStEth low2=0", "0xe4340000"),
    ("byte-reversed emergStEth", "0xa90d34e4"),
    ("near-miss closeSwapsStEth -1", "0x9606f780"),
    ("near-miss transferToTreasury -1", "0x9dd267e5"),
]

ERR = {
    "8e260cd5": None,
}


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


OWNER = "0xD92E9F039E4189c342b4067Cc61f5d063960d248"  # router owner (slot 1000000), read-only identity

blk = rpc("eth_blockNumber", [])["result"]
print(f"# router {ROUTER} from {EOA} block={blk} ({int(blk,16)})")
for name, sel in CASES:
    j = rpc("eth_call", [{"from": EOA, "to": ROUTER, "data": sel}, blk])
    if "error" in j:
        msg = j["error"].get("data") or j["error"].get("message")
        print(f"   {sel}  {name:42} -> REVERT {decode_err(msg) if isinstance(msg,str) else msg}")
    else:
        res = j.get("result") or ""
        print(f"   {sel}  {name:42} -> RETURN {res[:80]} (len {max(0,len(res)-2)//2} B)")

print("\n## second pass: same calls simulated from the OWNER identity (read-only eth_call, no tx)")
for name, sel in [("emergencyCloseSwapsStEth", "0xe4340da9"), ("emergencyCloseSwapsUsdt", "0x4928bf86"),
                  ("emergencyCloseSwapsUsdc", "0xb0639519"), ("emergencyCloseSwapsDai", "0xfb4c5519"),
                  ("CONTROL random", "0xdeadbeef")]:
    j = rpc("eth_call", [{"from": OWNER, "to": ROUTER, "data": sel}, blk])
    if "error" in j:
        msg = j["error"].get("data") or j["error"].get("message")
        print(f"   {sel}  {name:28} -> REVERT {decode_err(msg) if isinstance(msg,str) else msg}")
    else:
        res = j.get("result") or ""
        print(f"   {sel}  {name:28} -> RETURN {res[:60]} (len {max(0,len(res)-2)//2} B)")
