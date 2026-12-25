import json, urllib.request
RPC = "https://ethereum-rpc.publicnode.com"
SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"
P = [
 ("router",     "0x16d104009964e694761C0bf09d7Be49B7E3C26fd", "0xcc735caf5354415308dbd826e9734a70b69461d6"),
 ("treasEth",   "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E", "0x30ae182cc30d312dd4f2824c635b8dc5f805153c"),
 ("treasWeEth", "0xcC2fF2D38666723ea56c122097F6215B90d74196", "0xb1c0ccb170f0af6ec8ad6a8622d0136fb744f0c0"),
 ("treasUsdc",  "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9", "0x866d6c951c4b29120e5a545440280ad8d4a0eb49"),
 ("treasUsdt",  "0x28BC58e600eF718B9E97d294098abecb8c96b687", "0xabcb3ad4f5ec4f662c4e253916d952244049a82b"),
 ("storUsdc",   "0xB3d1c1aB4D30800162da40eb18B3024154924ba5", "0x91c35e8edc103468692d2394b48b0b3d228f6ab1"),
 ("storUsdt",   "0x364f116352EB95033D73822bA81257B8c1f5B1CE", "0x622827f76a106aa9f4399d8e2f5ff9822a593f2e"),
 ("storWeEth",  "0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5", "0x4f4f1613e9bb13e874d1d066dfeb2aacfe84ef8c"),
]
def rpc(m, p):
    req = urllib.request.Request(RPC, data=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(), headers={"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(req, timeout=25))["result"]
print("block", int(rpc("eth_blockNumber", []), 16))
for name, proxy, exp in P:
    raw = rpc("eth_getStorageAt", [proxy, SLOT, "latest"])
    got = "0x" + raw[-40:]
    print(f"{name:11s} {got}  {'SAME' if got.lower()==exp.lower() else 'CHANGED (expected '+exp+')'}")
