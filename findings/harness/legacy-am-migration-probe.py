#!/usr/bin/env python3
"""S39 / s13_surplus_provenance (part 2): the legacy pools were RE-POINTED at a new
AssetManagement contract between blocks 20,000,000 and 21,000,000 (OBSERVED this tick).

READ-ONLY: eth_call / eth_getStorageAt / eth_getCode / eth_getBlockByNumber (archive via drpc).
No transaction, no fork, no gate operation.

Questions, each falsifiable:
  Q1  exact migration block per asset (bisect treasury.getConfiguration().assetManagement)
  Q2  did the AmmStorage implementation slot change at/around the migration?
  Q3  what was left in the OLD AM for the treasury (maxWithdraw / shares / convertToAssets)
      at the last block before migration and at head?
  Q4  does float+AM-LP stay continuous across the migration (rate jump = LP win/loss)?

usage: python3 legacy-am-migration-probe.py
"""
import importlib.util
import json
import os
import time
import urllib.error
import urllib.request

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel = nav.sel

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
EIP1967_IMPL = 0x360894A13BA1A3210667C828492DB98DCA3E2076CC3735A920A3CA505D382BBC
NEW_AM = {"USDC": "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",
          "USDT": "0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e"}
OLD_AM = {"USDC": "0x7aa7b0b738c2570c2f9f892cb7ca5bb89b9bf260",
          "USDT": "0x8e679c1d67af0cd4b314896856f09ece9e64d6b5"}
POOLS = {
    "USDC": dict(asset="0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", dec=6,
                 ip="0x7c0e72f431FD69560D951e4C04A4de3657621a88",
                 treasury="0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",
                 storage="0xB3d1c1aB4D30800162da40eb18B3024154924ba5"),
    "USDT": dict(asset="0xdAC17F958D2ee523a2206206994597C13D831ec7", dec=6,
                 ip="0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",
                 treasury="0x28BC58e600eF718B9E97d294098abecb8c96b687",
                 storage="0x364f116352EB95033D73822bA81257B8c1f5B1CE"),
}
RPC = os.environ.get("RPC", "https://eth.drpc.org")
S = {s: sel(s).removeprefix("0x") for s in
     ("getConfiguration()", "balanceOf(address)", "maxWithdraw(address)",
      "convertToAssets(uint256)", "totalSupply()", "getBalance()",
      "getIpTokenExchangeRate(address)")}


def w(n):
    return format(n, "064x")


def aw(a):
    return a.lower().replace("0x", "").rjust(64, "0")


def rpc(method, params, timeout=30):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, data=body, headers={"content-type": "application/json",
                                                         "user-agent": "nyx-readonly/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} HTTP {e.code}: {e.read()[:160].decode(errors='replace')}") from None
    if "error" in out:
        raise RuntimeError(f"{method} {str(out['error'])[:160]}")
    time.sleep(0.12)
    return out["result"]


def call(to, data, block):
    return rpc("eth_call", [{"to": to, "data": "0x" + data}, hex(block)])


def i(hexs):
    return int(hexs, 16) if hexs and hexs != "0x" else 0


def words(h):
    h = h[2:] if h.startswith("0x") else h
    return [h[k:k + 64] for k in range(0, len(h), 64)]


def am_of(name, block):
    """treasury.getConfiguration() -> (asset, decimals, storage, assetManagement, router)."""
    ws = words(call(POOLS[name]["treasury"], S["getConfiguration()"], block))
    if len(ws) < 4:
        return None
    return "0x" + ws[3][-40:]


def bisect(name, lo, hi, target):
    """first block >= lo whose AM == target (assumes AM != target at lo)."""
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        cur = am_of(name, mid)
        if cur and cur.lower() == target.lower():
            hi = mid
        else:
            lo = mid
    return hi


def snapshot(name, block):
    p = POOLS[name]
    out = {"block": block}
    ws = words(call(p["treasury"], S["getConfiguration()"], block))
    out["treasury_config"] = ["0x" + x[-40:] for x in ws] if ws else []
    out["storage_impl"] = "0x" + format(i(rpc("eth_getStorageAt",
                                              [p["storage"], hex(EIP1967_IMPL), hex(block)])), "040x")
    flo = i(call(p["asset"], S["balanceOf(address)"] + aw(p["treasury"]), block))
    sup = i(call(p["ip"], S["totalSupply()"], block))
    rate = i(call(ROUTER, S["getIpTokenExchangeRate(address)"] + aw(p["asset"]), block))
    b = words(call(p["storage"], S["getBalance()"], block))
    buckets = [int(x, 16) for x in b]
    out.update(float=flo, supply=sup, rate=rate, buckets=buckets,
               lp=rate * sup // 10 ** 18 // 10 ** 12)
    for tag, am in (("new", NEW_AM[name]), ("old", OLD_AM[name])):
        code = len(rpc("eth_getCode", [am, hex(block)])[2:]) // 2
        if code == 0:
            out[tag + "_am"] = {"code_bytes": 0}
            continue
        rec = {"code_bytes": code}
        for key, data in (("maxWithdraw", S["maxWithdraw(address)"] + aw(p["treasury"])),
                          ("shares", S["balanceOf(address)"] + aw(p["treasury"]))):
            try:
                rec[key] = i(call(am, data, block))
            except RuntimeError as e:
                rec[key] = None
                rec[key + "_err"] = str(e)[:90]
        if rec.get("shares"):
            try:
                rec["convertToAssets"] = i(call(am, S["convertToAssets(uint256)"] + w(rec["shares"]), block))
            except RuntimeError as e:
                rec["convertToAssets"] = None
                rec["convertToAssets_err"] = str(e)[:90]
        else:
            rec["convertToAssets"] = 0
        out[tag + "_am"] = rec
    am_new = out["new_am"].get("maxWithdraw") or 0
    am_old = out["old_am"].get("maxWithdraw") or 0
    surplus_current = out["float"] + am_new - out["lp"]
    surplus_total = out["float"] + am_new + am_old - out["lp"]
    out["surplus_current_am"] = surplus_current
    out["surplus_incl_old_am"] = surplus_total
    return out


def show(name, s):
    pw = 10 ** 6
    print(f"\n## {name} @ {s['block']}")
    print(f"   treasury.config      = {s['treasury_config']}")
    print(f"   storage impl slot    = {s['storage_impl']}")
    print(f"   getBalance() words   = {len(s['buckets'])} -> {s['buckets']}")
    print(f"   float={s['float']/pw:,.6f} supply={s['supply']} rate={s['rate']} "
          f"LP={s['lp']/pw:,.6f}")
    for tag in ("old_am", "new_am"):
        a = s[tag]
        if not a.get("code_bytes"):
            print(f"   {tag}: NO CODE")
        else:
            mwv = "REVERT" if a.get("maxWithdraw") is None else f"{a['maxWithdraw']/pw:,.6f}"
            navv = "REVERT" if a.get("convertToAssets") is None else f"{(a.get('convertToAssets') or 0)/pw:,.6f}"
            print(f"   {tag}: code={a['code_bytes']}B shares={a.get('shares')} "
                  f"maxWithdraw={mwv} convertToAssets={navv} {a.get('maxWithdraw_err','')}")
    print(f"   surplus(float+AM_new-LP)          = {s['surplus_current_am']:,} wei "
          f"({s['surplus_current_am']/pw:,.6f})")
    print(f"   surplus(float+AM_new+AM_old-LP)   = {s['surplus_incl_old_am']:,} wei "
          f"({s['surplus_incl_old_am']/pw:,.6f})")


def main():
    head = i(rpc("eth_blockNumber", []))
    print(f"# rpc={RPC} head={head}")
    report = {"rpc": RPC, "head": head, "pools": {}}
    for name in POOLS:
        print("=" * 78)
        lo, hi = 20_000_000, 21_000_000
        am_lo, am_hi = am_of(name, lo), am_of(name, hi)
        print(f"{name}: AM @{lo}={am_lo}  @{hi}={am_hi}")
        if not am_hi or (am_lo and am_lo.lower() == am_hi.lower()):
            print(f"{name}: no migration in window -> skip")
            continue
        mb = bisect(name, lo, hi, am_hi)
        print(f"{name}: first block with AM={am_hi} -> {mb} (prev {am_of(name, mb - 1)})")
        rows = [snapshot(name, b) for b in (mb - 1, mb, mb + 1, head)]
        for r in rows:
            show(name, r)
        report["pools"][name] = {"migrated_at": mb, "rows": rows}
    print("\n# JSON-BEGIN")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
