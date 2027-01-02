#!/usr/bin/env python3
"""C-139 R1/R2 call-site analysis from verified SOURCE (Sourcify v2 snapshot s143).
For each router-delegatecalled service: every USE of a StorageLib governance accessor
(definitions in StorageLib*.sol excluded), the enclosing function with correct brace
tracking, and whether that function is in the service's own verified ABI (=> reachable
through the router's delegatecall)."""
import json, os, re

SNAP="findings/snapshots/s143-sourcify-services"
ACCESSORS=["getOwner","getAppointedOwner","getPauseGuardianStorage","getRouterFunctionPaused",
           "getAmmPoolsParamsStorage","getAmmSwapsLiquidatorsStorage",
           "getAmmPoolsAppointedToRebalanceStorage","getAssetGovernancePoolConfigStorage",
           "getAssetGovernanceStorage"]
FUNC=re.compile(r'^\s*function\s+([A-Za-z0-9_]+)\s*\(')

def strip_comments(text):
    text=re.sub(r'/\*.*?\*/', lambda m:'\n'*m.group(0).count('\n'), text, flags=re.S)
    return re.sub(r'//[^\n]*','',text)

def scan(path, text, abi_names):
    text=strip_comments(text)
    hits=[]; cur=None; cur_depth=None; depth=0
    for i,line in enumerate(text.splitlines(),1):
        m=FUNC.match(line)
        if m:
            cur=m.group(1); cur_depth=depth
        if cur is not None and depth>=cur_depth:
            for a in ACCESSORS:
                if re.search(r'\b%s\b'%a, line):
                    hits.append({"file":path,"line":i,"accessor":a,"fn":cur,
                                 "in_abi":cur in abi_names,"code":line.strip()[:110]})
        depth += line.count('{')-line.count('}')
        if cur is not None and depth<=cur_depth and '}' in line:
            cur=None; cur_depth=None
    return hits

svcs=[f[:-5] for f in sorted(os.listdir(SNAP)) if f.endswith(".json") and not f.startswith(("coverage","governance-callsites"))]
allrows=[]
for s in svcs:
    j=json.load(open(f"{SNAP}/{s}.json"))
    abi=j.get("abi") or []
    abi_names={e.get("name") for e in abi if e.get("type")=="function"}
    rows=[]
    for path,src in (j.get("sources") or {}).items():
        if os.path.basename(path).startswith("StorageLib"): continue
        rows += scan(path, src.get("content",""), abi_names)
    print(f"\n=== {s} (abi={len(abi_names)} fn, accessor USES={len(rows)})")
    for r in rows:
        tag="ABI-REACHABLE" if r["in_abi"] else "not-in-abi"
        print(f"  {r['accessor']:36s} {r['fn']:32s} {tag:13s} {r['file'].split('/')[-1]}:{r['line']}  {r['code'][:70]}")
    allrows.append({"service":s,"uses":rows})
json.dump(allrows, open(f"{SNAP}/governance-callsites.json","w"), indent=1)
tot=[dict(x, service=r["service"]) for r in allrows for x in r["uses"]]
reach=[x for x in tot if x["in_abi"]]
print(f"\nTOTAL accessor uses={len(tot)}  in-service-ABI={len(reach)}")
for x in reach: print("  REACHABLE:",x["service"],x["accessor"],x["fn"],f"{x['file'].split('/')[-1]}:{x['line']}")
