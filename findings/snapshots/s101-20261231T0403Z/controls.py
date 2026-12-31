import json,urllib.request
RPC="https://eth.drpc.org"
UA={"content-type":"application/json","user-agent":"nyx/1.0 (+read-only)"}
def rpc(m,p):
    b=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode()
    r=urllib.request.Request(RPC,data=b,headers=UA)
    with urllib.request.urlopen(r,timeout=60) as x: o=json.loads(x.read())
    if "error" in o: raise RuntimeError(json.dumps(o["error"])[:300])
    return o["result"]
def w(x): return f"{x:064x}"
WEETH="0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3B5"
STETH="0x08a8Ec037DF2e54194B397cd7c761631440197c6"
print("# controls: is a weETH 0 a real 0, and why does tenor>=3 revert?")
for pin in (20000000, 23500000):
    for label,data in [("getLastSwapId()","fb1ce882"),
                       ("getSwap(0,1)","f1a3c63a"+w(0)+w(1)),
                       ("getLastOpenedSwap(0,0)","66a40a53"+w(0)+w(0))]:
        try:
            r=rpc("eth_call",[{"to":WEETH,"data":"0x"+data},hex(pin)])
            print(f"  weETH {pin} {label:24s} bytes={len(r[2:])//2} ret={r[:130]}")
        except Exception as e:
            print(f"  weETH {pin} {label:24s} ERR {e}")
print()
for t in (2,3,4,255):
    try:
        r=rpc("eth_call",[{"to":STETH,"data":"0x66a40a53"+w(t)+w(0)},hex(23500000)])
        print(f"  stETH tenor={t:3d} -> bytes={len(r[2:])//2} {r[:130]}")
    except Exception as e:
        print(f"  stETH tenor={t:3d} -> ERR {e}")
