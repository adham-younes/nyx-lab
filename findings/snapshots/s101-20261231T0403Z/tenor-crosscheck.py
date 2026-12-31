import json,urllib.request
RPC="https://eth.drpc.org"
UA={"content-type":"application/json","user-agent":"nyx/1.0 (+read-only)"}
def rpc(m,p):
    b=json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode()
    r=urllib.request.Request(RPC,data=b,headers=UA)
    with urllib.request.urlopen(r,timeout=60) as x: o=json.loads(x.read())
    if "error" in o: raise RuntimeError(json.dumps(o["error"])[:200])
    return o["result"]
def w(x): return f"{x:064x}"
L12=["id","buyer","openTimestamp","tenor","direction","idsIndex","collateral","notional",
     "ibtQuantity","fixedInterestRate","wadLiquidationDepositAmount","state"]
L11=["id","buyer","openTimestamp","tenor","idsIndex","collateral","notional","ibtQuantity",
     "fixedInterestRate","liquidationDepositAmount","state"]
def dec(ret):
    b=ret[2:]; ws=[b[i:i+64] for i in range(0,len(b),64)]
    lay={12:L12,11:L11}.get(len(ws))
    if not lay: return None
    return {n:int(ws[i],16) for i,n in enumerate(lay)}
P=[("stETH","0x08a8Ec037DF2e54194B397cd7c761631440197c6",20000000,range(72,77)),
   ("USDC","0xB3d1c1aB4D30800162da40eb18B3024154924bA5",20000000,range(1319,1327)),
   ("stETH","0x08a8Ec037DF2e54194B397cd7c761631440197c6",22000000,range(127,132))]
print("# tenor/direction of every id near the cursors, at the same pin (rule 122: name the bucket)")
for name,proxy,pin,ids in P:
    print(f"\n{name} @{pin}")
    for sid in ids:
        for d in (0,1):
            r=rpc("eth_call",[{"to":proxy,"data":"0x"+"f1a3c63a"+w(d)+w(sid)},hex(pin)])
            s=dec(r)
            if s and s["id"]:
                print(f"  id={sid:>5} dirArg={d} -> id={s['id']} tenor={s['tenor']} direction={s.get("direction","-")} "
                      f"state={s['state']} openTs={s['openTimestamp']} notional={s['notional']}")
