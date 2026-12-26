import json,urllib.request
from Crypto.Hash import keccak
def k(b):
    h=keccak.new(digest_bits=256);h.update(b);return h.digest()
def sel(s): return k(s.encode())[:4].hex()
def rpc(m,p):
    b=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode()
    r=urllib.request.Request("https://ethereum-rpc.publicnode.com",b,{"content-type":"application/json","user-agent":"curl/8.5.0"})
    return json.loads(urllib.request.urlopen(r,timeout=60).read())
ROUTER="0x16d104009964e694761C0bf09d7Be49B7E3C26fd"; BLOCK="0x1979397"
RI="(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes)"
ST={"AmmTypes.RiskIndicatorsInputs":RI,"AmmTypes.CloseSwapRiskIndicatorsInput":f"({RI},{RI})",
    "StorageLibBaseV1.AssetLensDataValue":"(uint8,address,address,address,address,address)",
    "StorageLibBaseV1.AssetGovernancePoolConfigValue":"(uint8,address,address,address,address,address,address,address)",
    "StorageLibBaseV1.AssetServicesValue":"(address,address,address)"}
def canon(s):
    for a,b in ST.items(): s=s.replace(a,b)
    return s
rows=[l.rstrip("\n").split("\t") for l in open("findings/snapshots/20261225T0100Z/router-dispatch-census.tsv")][1:]
def classify(s):
    r=rpc("eth_call",[{"to":ROUTER,"data":"0x"+s},BLOCK])
    if "error" not in r: return "ROUTED(return %d bytes)"%(len(r["result"])//2-1)
    d=r["error"].get("data","")
    if d.startswith("0x08c379a0") and len(d)>138:
        off=int(d[10:74],16); ln=int(d[74:138],16); txt=bytes.fromhex(d[10+off*2:10+off*2+ln*2]).decode(errors="replace")
        if txt=="IPOR_012": return "NOT-ROUTED(IPOR_012)"
        return "ROUTED(revert %r)"%txt
    if d=="0x": return "ROUTED(empty revert: decode)"
    return "ROUTED(raw revert %s)"%d[:20]
out=[]
for sig,s_,guard,_t in rows:
    c=sel(canon(sig))
    out.append((c,guard,canon(sig),classify(c)))
bad=[o for o in out if "NOT-ROUTED" in o[3]]
print("# census entries: %d, routed: %d, not-routed: %d"%(len(out),len(out)-len(bad),len(bad)))
for o in bad: print("  NOT-ROUTED",o[0],o[1],o[2][:110])
print("\n# state-changing census entries that are ROUTED (guard,gated by measurement):")
for c,guard,sig,cls in out:
    if guard!="none(view)" and "NOT-ROUTED" not in cls:
        print(f"  {c} {guard:12s} {cls[:34]:34s} {sig[:96]}")
