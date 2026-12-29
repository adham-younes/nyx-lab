#!/usr/bin/env python3
"""Close M-304's open mechanism: how does the router route a selector that a constant scan cannot see?

Read-only: eth_getCode / eth_call / eth_getStorageAt + Sourcify bundle. No transaction.

Measurement:
  1. pull the deployed runtime of IporProtocolRouterEthereum's implementation,
  2. pull the verified Sourcify bundle for the same address,
  3. recompute every selector the verified `_getRouterImplementation` compares against,
  4. scan the deployed runtime for each selector's 4 bytes AND enumerate every PUSH4 immediate,
  5. classify each selector as PRESENT / ABSENT and report the delta against the S85 claim.
"""
import json
import sys
import time
import urllib.request

from Crypto.Hash import keccak

IMPL = "0xcc735caf5354415308dbd826e9734a70b69461d6"
RPCS = ["https://eth.drpc.org", "https://ethereum-rpc.publicnode.com", "https://eth.mevblocker.io"]

# signatures compared inside IporProtocolRouterEthereum._getRouterImplementation
# AmmTypes.CloseSwapRiskIndicatorsInput is NESTED: two RiskIndicatorsInputs of 8 fields each.
RISK = "(uint256,uint256,uint256,int256,uint256,uint256,uint256,bytes)"
SIGS = [
    f"emergencyCloseSwapsStEth(uint256[],uint256[],({RISK},{RISK}))",
    f"emergencyCloseSwapsUsdt(uint256[],uint256[],({RISK},{RISK}))",
    f"emergencyCloseSwapsUsdc(uint256[],uint256[],({RISK},{RISK}))",
    f"emergencyCloseSwapsDai(uint256[],uint256[],({RISK},{RISK}))",
    "getIpTokenExchangeRate(address)",
    f"closeSwapsStEth(address,uint256[],uint256[],({RISK},{RISK}))",
    "getConfiguration()",
    "batchExecutor(bytes[])",
    "getImplementation()",
]


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for url in RPCS:
        for attempt in range(2):
            try:
                req = urllib.request.Request(url, data=body, headers={"content-type": "application/json"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    j = json.loads(r.read())
                if "result" in j:
                    return j["result"]
                last = j
            except Exception as e:  # noqa: BLE001
                last = e
            time.sleep(2)
    raise RuntimeError(f"{method} failed: {last}")


def sel(sig):
    k = keccak.new(digest_bits=256)
    k.update(sig.encode())
    return "0x" + k.hexdigest()[:8]


def push4_immediates(code):
    out = []
    i = 0
    n = len(code)
    while i < n:
        op = code[i]
        if op == 0x63:  # PUSH4
            out.append("0x" + code[i + 1:i + 5].hex())
            i += 5
            continue
        if 0x60 <= op <= 0x7F:
            i += op - 0x5F + 1
            continue
        i += 1
    return out


def main():
    code_hex = rpc("eth_getCode", [IMPL, "latest"])
    code = bytes.fromhex(code_hex[2:])
    block = rpc("eth_blockNumber", [])
    print(f"# router impl {IMPL} block={block} runtime={len(code)} B")

    bundle = json.load(open("/tmp/router-sourcify.json"))
    print(f"# sourcify runtimeMatch={bundle['runtimeMatch']} compiler={bundle['compilation']['compilerVersion']}")
    rb = bundle["runtimeBytecode"]
    vhex = rb["onchainBytecode"]
    vcode = bytes.fromhex(vhex[2:] if vhex.startswith("0x") else vhex)
    print(f"# sourcify onchainBytecode={len(vcode)} B identical_to_chain={vcode == code}")
    print(f"# transformations={len(rb.get('transformations') or [])} immutables={list((rb.get('immutableReferences') or {}).keys())[:20]}")

    print("\n## 1. selector table (keccak of the signature, left-aligned bytes4)")
    rows = []
    for s in SIGS:
        h = sel(s)
        b = bytes.fromhex(h[2:])
        pos = code.find(b)
        rows.append((s, h, pos))
        print(f"   {h}  {'PRESENT@0x%x' % pos if pos >= 0 else 'ABSENT      '}  {s}")

    print("\n## 2. every PUSH4 immediate in the deployed runtime (the dispatch table as compiled)")
    p4 = push4_immediates(code)
    print(f"   count={len(p4)}")
    for v in sorted(set(p4)):
        tag = next((s for s, h, _ in rows if h == v), "")
        print(f"   {v}  x{p4.count(v)}  {tag}")

    print("\n## 3. verdict")
    missing = [s for s, h, pos in rows if pos < 0]
    print(f"   selectors absent from deployed runtime: {len(missing)}")
    for s in missing:
        print(f"     - {s}")
    sys.exit(0)


if __name__ == "__main__":
    main()
