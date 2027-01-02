#!/usr/bin/env python3
"""C-139 R1 runtime control: simulate the governance selectors on the router PROXY from a
random EOA. Selectors derived from the verified ABI (never hand-typed). Read-only eth_call."""
import json, urllib.request
from Crypto.Hash import keccak

RPC="https://eth.drpc.org"
ROUTER="0x16d104009964e694761c0bf09d7be49b7e3c26fd"
RANDOM="0x00000000000000000000000000000000deadbeef"
j=json.load(open("findings/snapshots/s143-sourcify-services/ammGovernanceService.json"))
abi={e["name"]:e for e in j["abi"] if e.get("type")=="function"}

def sel(fn):
    e=abi[fn]; sig=fn+"("+",".join(i["type"] for i in e["inputs"])+")"
    return "0x"+keccak.new(digest_bits=256,data=sig.encode()).hexdigest()[:8], sig

def call(data, frm):
    body=json.dumps({"jsonrpc":"2.0","id":1,"method":"eth_call","params":[{"from":frm,"to":ROUTER,"data":data},"latest"]}).encode()
    req=urllib.request.Request(RPC, body, {"content-type":"application/json","user-agent":"curl/8.5.0"})
    with urllib.request.urlopen(req, timeout=40) as r: return json.loads(r.read().decode())

TARGETS=["setAmmPoolsParams","addSwapLiquidator","removeSwapLiquidator",
         "addAppointedToRebalanceInAmm","removeAppointedToRebalanceInAmm",
         "setAmmGovernancePoolConfiguration","setAssetServices","setMessageSigner","setAssetLensData",
         "transferToTreasury","transferToCharlieTreasury","depositToAssetManagement"]
STETH="0xae7ab96520de3a18e5e111b5eaab095312d7fe84"
for fn in TARGETS:
    s,sig=sel(fn)
    # 256 bytes of zero args: enough for any of these signatures; zeros revert on require, which is the point
    args="00"*32*6
    r=call(s+args, RANDOM)
    err=(r.get("error") or {}).get("data") or (r.get("error") or {}).get("message")
    print(f"{fn:32s} {s} {sig[:60]:62s} rc={'OK' if 'result' in r else 'REVERT'} {str(err)[:80]}")
