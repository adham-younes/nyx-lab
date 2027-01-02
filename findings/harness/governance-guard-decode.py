#!/usr/bin/env python3
"""Decode the Error(string) revert of each governance selector for a random EOA AND for the
protocol owner EOA. Same calldata, two callers: a changed failure mode proves _onlyOwner()."""
import json, urllib.request
from Crypto.Hash import keccak
RPC="https://eth.drpc.org"; ROUTER="0x16d104009964e694761c0bf09d7be49b7e3c26fd"
RANDOM="0x00000000000000000000000000000000deadbeef"
OWNER="0xD92E9F039E4189c342b4067CC61f5d063960D248"
j=json.load(open("findings/snapshots/s143-sourcify-services/ammGovernanceService.json"))
abi={e["name"]:e for e in j["abi"] if e.get("type")=="function"}
def ctype(i):
    t=i["type"]
    if t.startswith("tuple"):
        inner=",".join(ctype(c) for c in i["components"])
        return ("("+inner+")")+t[len("tuple"):]
    return t

def sel(fn):
    e=abi[fn]; sig=fn+"("+",".join(ctype(i) for i in e["inputs"])+")"
    return "0x"+keccak.new(digest_bits=256,data=sig.encode()).hexdigest()[:8], sig
def call(data, frm):
    body=json.dumps({"jsonrpc":"2.0","id":1,"method":"eth_call","params":[{"from":frm,"to":ROUTER,"data":data},"latest"]}).encode()
    req=urllib.request.Request(RPC, body, {"content-type":"application/json","user-agent":"curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=40) as r: return json.loads(r.read().decode())
def dec(data):
    if not data or not str(data).startswith("0x08c379a0"): return str(data)[:70]
    h=str(data)[10:]; n=int(h[64:128],16)
    return bytes.fromhex(h[128:128+n*2]).decode(errors="replace")
TARGETS=["setAmmPoolsParams","addSwapLiquidator","removeSwapLiquidator","addAppointedToRebalanceInAmm",
 "removeAppointedToRebalanceInAmm","setAmmGovernancePoolConfiguration","setAssetServices","setMessageSigner",
 "setAssetLensData","transferToTreasury","transferToCharlieTreasury","depositToAssetManagement"]
for fn in TARGETS:
    s,sig=sel(fn); args="00"*32*6
    a=call(s+args,RANDOM); b=call(s+args,OWNER)
    ea=dec((a.get("error") or {}).get("data")) if "error" in a else "NO-REVERT(result)"
    eb=dec((b.get("error") or {}).get("data")) if "error" in b else "NO-REVERT(result)"
    print(f"{fn:32s} {s}")
    print(f"   random-EOA -> {ea}")
    print(f"   owner-EOA  -> {eb}   {'DIFFERS' if ea!=eb else 'same'}")
