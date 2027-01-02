#!/usr/bin/env python3
"""Does Sourcify v2 hold SOURCE for the eight router-delegatecalled services?
Gate for brief item (k)(ii): ordinal call-site analysis is only possible in source."""
import json, os, sys, urllib.request

S = {
 "ammPoolsService":        "0x912ae5d95bd86f4ae6e580a0fa14a124c998f337",
 "ammOpenSwapService":     "0x4ef45eccc64e4bb36b9c46b9ad353855a48016d1",
 "ammCloseSwapServiceUsdc":"0x9a9f60349e2da59250433276b3ef474f1f69f8e8",
 "ammCloseSwapServiceUsdt":"0x11a02a63e9142ed929b9fd95357762fc7bab56f9",
 "ammCloseSwapServiceDai": "0x735b3fbc2ea7fce1b4e17d9e50eceafe4e6fc3d9",
 "ammGovernanceService":   "0xb64f71300626499d3d9f8e87bfa34f50c75f0470",
 "stakeService":           "0x3790383f8685b439391dc1bc56f7b3f82236f6c7",
 "flowService":            "0xd3486d81d52b52125b9fb1ae9d674645ece665ac",
}
OUT = "findings/snapshots/s143-sourcify-services"
os.makedirs(OUT, exist_ok=True)
rows=[]
for name, addr in S.items():
    url = f"https://sourcify.dev/server/v2/contract/1/{addr}?fields=abi,compilation,sources"
    rec = {"name":name,"address":addr}
    try:
        with urllib.request.urlopen(url, timeout=45) as r:
            body = r.read().decode()
            rec["http"]=r.status
    except Exception as e:
        rec["http"]=getattr(e,"code",None) or "ERR"
        rec["error"]=str(e)[:160]
        print(f"{name:26s} {addr} http={rec['http']} {rec.get('error','')}")
        rows.append(rec); continue
    try:
        j=json.loads(body)
    except Exception:
        rec["http"]="non-json"; print(f"{name:26s} http=non-json"); rows.append(rec); continue
    rec["match"]=j.get("match") or j.get("status")
    comp=j.get("compilation") or {}
    srcs=j.get("sources") or {}
    rec["contract"]=comp.get("name") or comp.get("contractName")
    rec["compiler"]=comp.get("compilerVersion") or comp.get("compiler")
    rec["n_sources"]=len(srcs)
    rec["source_names"]=sorted(srcs.keys())[:400]
    json.dump(j, open(f"{OUT}/{name}.json","w"))
    print(f"{name:26s} {addr} http={rec['http']} match={rec['match']} sources={rec['n_sources']} contract={rec['contract']} compiler={rec['compiler']}")
    rows.append(rec)
json.dump(rows, open(f"{OUT}/coverage.json","w"), indent=1)
cov=[r for r in rows if (r.get("n_sources") or 0)>0]
print(f"COVERAGE {len(cov)}/{len(rows)} services carry source")
