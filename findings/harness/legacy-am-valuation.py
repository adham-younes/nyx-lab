#!/usr/bin/env python3
"""s14_legacy_am_valuation: value the LEGACY pools' AssetManagement at pins, with the
RIGHT ABI per AM contract type, and test whether the standing surplus pre-dates the
2024-10-03 migration (M-136) or was born in it.

Why this exists (correction of M-139): the pre-migration `assetManagement` is an
`AssetManagementUsdc/Usdt` (IPOR "AssetManagement" vault: asset(), ammTreasury(),
strategyAave(), strategyCompound(), totalBalance()). S39 probed it with the *new*
`AmmPoolsAssetManagement` ABI (maxWithdraw / convertToAssets / balanceOf), whose
selectors do not exist there -> empty revert. `totalBalance()` answers fine.

Identities measured per pin:
    AM_value(type=old) = oldAM.totalBalance()                      (wad, 18 dec)
    AM_value(type=new) = newAM.maxWithdraw(treasury)               (asset dec)
    LP_claim           = router.getIpTokenExchangeRate(asset)*ipToken.totalSupply()/1e18
    surplus            = float + AM_value - LP_claim               (compared in wad)

READ-ONLY: eth_call / eth_getCode / eth_getStorageAt on archive state (drpc).
No transaction, no fork, no gate operation.

usage: python3 legacy-am-valuation.py [pin pin ...]
       python3 legacy-am-valuation.py --deploy-scan LO HI        # first block carrying code, per in-scope legacy address
       python3 legacy-am-valuation.py --generation-scan LO HI    # every EIP-1967 impl change in a block window
"""
import importlib.util
import json
import os
import sys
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
OLD_AM_FALLBACK = {"USDC": "0x7aa7b0b738c2570c2f9f892cb7ca5bb89b9bf260",
                   "USDT": "0x8e679c1d67af0cd4b314896856f09ece9e64d6b5"}
PINS = [18_000_000, 19_000_000, 20_000_000, 20_500_000, 20_800_000,
        20_884_394, 20_884_395, 21_000_000, 23_000_000, 26_000_000]
RPC = os.environ.get("RPC", "https://eth.drpc.org")
S = {s: sel(s).removeprefix("0x") for s in
     ("getConfiguration()", "balanceOf(address)", "balanceOf()", "maxWithdraw(address)", "totalBalance()",
      "totalBalance(address)", "calculateExchangeRate()", "getMilton()", "getStrategyAave()",
      "getStrategyCompound()", "getAsset()", "paused()", "getVersion()",
      "getJoseph()", "getIpToken()", "getStanley()", "getAccruedBalance()",
      "totalSupply()", "getBalance()", "getIpTokenExchangeRate(address)",
      "strategyAave()", "strategyCompound()", "decimals()", "getSoapIndicators()",
      "getExtendedBalance()", "getIporPublicationFee()")}


def w(n):
    return format(n, "064x")


def aw(a):
    return a.lower().replace("0x", "").rjust(64, "0")


def rpc(method, params, timeout=40):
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
    return out["result"]


def call(to, data, block):
    raw = rpc("eth_call", [{"to": to, "data": "0x" + data}, hex(block)])
    if not raw or raw in ("0x", "0x0"):
        raise RuntimeError("empty returndata")  # M-147: never coerce this to 0
    return raw


def i(hexs):
    return int(hexs, 16) if hexs and hexs != "0x" else 0


def words(h):
    h = h[2:] if h.startswith("0x") else h
    return [h[k:k + 64] for k in range(0, len(h), 64)]


def try_call(to, data, block):
    try:
        return i(call(to, data, block)), None
    except RuntimeError as e:
        return None, str(e)[:80]


def code_len(addr, block):
    return len(rpc("eth_getCode", [addr, hex(block)])[2:]) // 2

def first_code_block(addr, lo, hi):
    """smallest block in (lo, hi] carrying code at addr; requires none at lo and some at hi."""
    if code_len(addr, lo) > 0:
        return lo
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if code_len(addr, mid) > 0:
            hi = mid
        else:
            lo = mid
    return hi


def deploy_scan(lo, hi):
    print(f"# rpc={RPC} deploy-scan lo={lo} hi={hi}")
    out = []
    targets = []
    for name in POOLS:
        p = POOLS[name]
        targets += [(f"{name}.treasury", p["treasury"]), (f"{name}.storage", p["storage"]),
                    (f"{name}.ipToken", p["ip"]), (f"{name}.am", OLD_AM_FALLBACK[name])]
    for label, addr in targets:
        if code_len(addr, hi) == 0:
            print(f"{label:16s} {addr} no code at hi={hi}")
            continue
        b = first_code_block(addr, lo, hi)
        ts = i(rpc("eth_getBlockByNumber", [hex(b), False])["timestamp"])
        print(f"{label:16s} {addr} first_code_block={b} ts={ts} "
              f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(ts))}")
        out.append({"label": label, "addr": addr, "first_code_block": b, "ts": ts})
    print("\n# JSON-BEGIN")
    print(json.dumps({"rpc": RPC, "deploy_scan": out}))


def has_selector(addr, block, selector):
    code = rpc("eth_getCode", [addr, hex(block)])
    return "63" + selector in code  # PUSH4 <selector>


def impl_of(addr, block):
    return "0x" + format(i(rpc("eth_getStorageAt", [addr, hex(EIP1967_IMPL), hex(block)])), "040x")


def impl_history(label, addr, lo, hi, max_changes=6):
    """every block in (lo, hi] where the EIP-1967 impl slot changes (assumes monotone runs)."""
    seen = []
    while len(seen) < max_changes:
        a, b = impl_of(addr, lo), impl_of(addr, hi)
        if a == b:
            break
        x, y = lo, hi
        while y - x > 1:
            m = (x + y) // 2
            if impl_of(addr, m) == a:
                x = m
            else:
                y = m
        ts = i(rpc("eth_getBlockByNumber", [hex(y), False])["timestamp"])
        seen.append({"label": label, "addr": addr, "block": y, "ts": ts, "from": a,
                     "to": impl_of(addr, y)})
        print(f"{label:16s} {addr} CHANGE @{y} {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(ts))} "
              f"{a} -> {impl_of(addr, y)}")
        lo = y
    return seen


def generation_scan(lo, hi, max_changes=6):
    print(f"# rpc={RPC} generation-scan lo={lo} hi={hi}")
    out = []
    for name in POOLS:
        p = POOLS[name]
        for kind, addr in (("treasury", p["treasury"]), ("storage", p["storage"]),
                           ("am", OLD_AM_FALLBACK[name])):
            out += impl_history(f"{name}.{kind}", addr, lo, hi, max_changes)
    print("\n# JSON-BEGIN")
    print(json.dumps({"rpc": RPC, "generation_scan": out}))


def probe(name, block):
    p = POOLS[name]
    out = {"block": block, "pool": name,
           "ts": i(rpc("eth_getBlockByNumber", [hex(block), False])["timestamp"])}
    try:
        cfg = [("0x" + x[-40:]) for x in words(call(p["treasury"], S["getConfiguration()"], block))]
    except RuntimeError as e:
        # older treasury impl may not expose getConfiguration(); fall back to the AM that
        # the 2024-10 config named, and flag the source
        out["treasury_code"] = code_len(p["treasury"], block)
        out["storage_code"] = code_len(p["storage"], block)
        out["ip_code"] = code_len(p["ip"], block)
        out["treasury_config_err"] = str(e)[:120]
        out["am_source"] = "fallback"
        am = OLD_AM_FALLBACK[name]
        cfg = []
    else:
        out["am_source"] = "treasury.getConfiguration()"
        am = cfg[3]
    out["treasury_config"] = cfg
    out["am"] = am
    out["float"] = i(call(p["asset"], S["balanceOf(address)"] + aw(p["treasury"]), block))
    out["supply"] = i(call(p["ip"], S["totalSupply()"], block))
    # ipToken exchange rate. The v2 router lens only exists from ~18.35M (before that the in-scope
    # router proxy has no code and eth_call returns empty, which must not be read as rate 0);
    # the v1 generation is measured through Joseph.calculateExchangeRate().
    try:
        rate_raw = call(ROUTER, S["getIpTokenExchangeRate(address)"] + aw(p["asset"]), block)
    except RuntimeError:
        rate_raw = None
    out["rate_source"] = "router"
    out["joseph_ident"] = None
    if not rate_raw or rate_raw == "0x":
        out["rate_source"] = "joseph_v1"
        jos, _ = try_call(p["treasury"], S["getJoseph()"], block)
        if jos is not None:
            jos = "0x" + format(jos, "040x")[-40:]
            out["joseph"] = jos
            out["joseph_ident"] = {}
            for key, s in (("ipToken", "getIpToken()"), ("milton", "getMilton()"), ("stanley", "getStanley()")):
                v, _ = try_call(jos, S[s], block)
                out["joseph_ident"][key] = "0x" + format(v, "040x")[-40:] if v is not None else None
            rate_raw, _ = try_call(jos, S["calculateExchangeRate()"], block)
            out["rate_raw_v1"] = rate_raw
            rate_raw = None if rate_raw is None else hex(rate_raw)
    out["rate"] = i(rate_raw) if rate_raw else None
    out["lp_claim"] = out["rate"] * out["supply"] // 10 ** 18 if out["rate"] is not None else None
    try:
        out["milton_accrued"] = [int(x, 16) for x in words(call(p["treasury"], S["getAccruedBalance()"], block))]
    except RuntimeError:
        out["milton_accrued"] = []
    try:
        out["buckets"] = [int(x, 16) for x in words(call(p["storage"], S["getBalance()"], block))]
    except RuntimeError:
        out["buckets"] = []
    # v1 Joseph.calculateExchangeRate() = (liquidityPool - soap)*1e18/supply, so the claim is
    # LP - soap by construction. soap is a signed wad word.
    try:
        sw = words(call(p["storage"], S["getSoapIndicators()"], block))
        out["soap_words"] = len(sw)
        out["soap_wad"] = int(sw[0], 16)
        if out["soap_wad"] >= 2 ** 255:
            out["soap_wad"] -= 2 ** 256
    except RuntimeError as e:
        out["soap_wad"] = None
        out["soap_words"] = 0
        out["soap_err"] = str(e)[:80]
    out["am_code"] = code_len(am, block)
    out["am_impl"] = "0x" + format(i(rpc("eth_getStorageAt", [am, hex(EIP1967_IMPL), hex(block)])), "040x")

    # new-type AM: maxWithdraw(treasury) exists?
    mw, mw_err = try_call(am, S["maxWithdraw(address)"] + aw(p["treasury"]), block)
    tb, tb_err = try_call(am, S["totalBalance()"], block)
    dec, _ = try_call(am, S["decimals()"], block)
    # Stanley generation (impl 0xb512e32e..): value = totalBalance(who) = ivToken.balanceOf(who)*rate/1e18
    sb, sb_err = try_call(am, S["totalBalance(address)"] + aw(p["treasury"]), block)
    out["am_type"] = ("new" if mw is not None else
                      "old" if tb is not None else
                      "stanley" if sb is not None else "unknown")
    out["am_maxWithdraw"] = mw
    out["am_totalBalance"] = tb
    out["am_totalBalance_err"] = tb_err
    out["am_totalBalance_who"] = sb
    out["am_totalBalance_who_err"] = sb_err
    out["am_decimals"] = dec
    if out["am_type"] == "stanley":
        out["am_value_wad"] = sb
        cer, _ = try_call(am, S["calculateExchangeRate()"], block)
        milton, _ = try_call(am, S["getMilton()"], block)
        out["am_exchange_rate"] = cer
        out["am_milton"] = "0x" + format(milton, "040x")[-40:] if milton is not None else None
        out["strategies"] = {}
        for key in ("getStrategyAave()", "getStrategyCompound()"):
            sa, _ = try_call(am, S[key], block)
            if sa is None:
                continue
            sa = "0x" + format(sa, "040x")[-40:]
            bal, err = try_call(sa, S["balanceOf()"], block)
            out["strategies"][key.split("(")[0]] = {"addr": sa, "code": code_len(sa, block),
                                                    "balance_wad": bal, "err": err}
        book = sum(v["balance_wad"] for v in out["strategies"].values()
                   if v["balance_wad"] is not None) if out["strategies"] else None
        out["am_book_wad"] = book
    elif out["am_type"] == "old":
        out["am_value_wad"] = tb
        out["strategies"] = {}
        for key in ("strategyAave()", "strategyCompound()"):
            sa, _ = try_call(am, S[key], block)
            if sa is None:
                continue
            sa = "0x" + format(sa, "040x")[-40:]
            bal, err = try_call(sa, S["balanceOf()"], block)
            out["strategies"][key.split("(")[0]] = {"addr": sa, "code": code_len(sa, block),
                                                    "balance_wad": bal, "err": err}
    elif out["am_type"] == "new":
        out["am_value_wad"] = mw * 10 ** (18 - p["dec"])
    else:
        out["am_value_wad"] = None

    fw = out["float"] * 10 ** (18 - p["dec"])
    if out["am_value_wad"] is None or out["lp_claim"] is None:
        out["surplus_wad"] = None
        out["surplus_wei"] = None
    else:
        out["surplus_wad"] = fw + out["am_value_wad"] - out["lp_claim"]
        out["surplus_wei"] = out["surplus_wad"] // 10 ** (18 - p["dec"])
    out["bucket_surplus_wei"] = (fw + out["buckets"][3] - out["lp_claim"]) // 10 ** (18 - p["dec"]) \
        if len(out["buckets"]) > 3 and out["lp_claim"] is not None else None
    target = out["am_impl"] if out["am_impl"] != "0x" + "0" * 40 else am
    out["probe_selectors_old"] = {k: has_selector(target, block, S[k]) for k in
                                  ("totalBalance()", "totalBalance(address)", "calculateExchangeRate()",
                                   "maxWithdraw(address)", "strategyAave()", "getStrategyAave()")}
    out["router_code"] = code_len(ROUTER, block)
    return out


def show(r):
    pw = 10 ** POOLS[r["pool"]]["dec"]
    if r.get("err"):
        print(f"\n## {r['pool']} @ {r['block']}  treasury getConfiguration FAILED: {r['err']}")
        print(f"   code: treasury={r['treasury_code']}B storage={r['storage_code']}B ip={r['ip_code']}B")
        return
    s = r["surplus_wei"]
    print(f"\n## {r['pool']} @ {r['block']}  ts={r.get('ts')}  type={r['am_type']} am={r['am']} code={r['am_code']}B "
          f"src={r.get('am_source')}" + (f" treasury_config_err={r['treasury_config_err']}"
                                         if r.get('treasury_config_err') else ""))
    print(f"   impl slot            = {r['am_impl']}   router_code={r.get('router_code')}B "
          f"rate_src={r.get('rate_source')}")
    print(f"   AM value             = " + (f"{r['am_value_wad']/1e18:,.6f}" if r["am_value_wad"] is not None
                                            else f"n/a ({r.get('am_totalBalance_err')})"))
    print(f"   float                = {r['float']/pw:,.6f}   LP claim = "
          + (f"{r['lp_claim']/1e18:,.6f}" if r["lp_claim"] is not None else "n/a")
          + (f"   rate={r['rate']}" if r.get("rate") is not None else ""))
    print(f"   surplus (AM value)   = " + (f"{s:,} wei ({s/pw:,.6f})" if s is not None else "n/a"))
    bs = r["bucket_surplus_wei"]
    print(f"   surplus (bucket[3])  = " + (f"{bs:,} wei ({bs/pw:,.6f})" if bs is not None else "n/a"))
    if r.get("strategies"):
        for k, v in r["strategies"].items():
            b = "REVERT" if v["balance_wad"] is None else f"{v['balance_wad']/1e18:,.6f}"
            print(f"   {k:18s} {v['addr']} code={v['code']}B balance={b}")
    if r["am_type"] == "stanley":
        print(f"   stanley milton       = {r.get('am_milton')}  ivRate = {r.get('am_exchange_rate')}")
        print(f"   stanley book (strat) = " + (f"{r['am_book_wad']/1e18:,.6f}" if r.get("am_book_wad") is not None
                                              else "n/a"))
    if r.get("joseph_ident"):
        print(f"   joseph               = {r.get('joseph')} ident={r['joseph_ident']}")
    if r.get("milton_accrued"):
        print("   milton.getAccruedBalance = "
              + " ".join(f"{k}={v/1e18:,.6f}" for k, v in
                         zip(("collatPayFixed", "collatReceiveFixed", "liquidityPool", "vault"),
                             r["milton_accrued"])))
    print(f"   selector presence    = {r['probe_selectors_old']}")


def decompose(pins):
    """S43: split surplus into measured books, per generation.

    v1 (<18,333,744): `treasury.getAccruedBalance()` = Milton's [cPF,cRF,LP,vault] with the
      vault word recomputed from Stanley.totalBalance(treasury); `storage.getBalance()` is the
      last settled copy. Testable: accrued.vault == AM value; and the token-vs-book gap
      float + accrued.vault - (accrued.cPF + accrued.cRF + accrued.LP).
    v2 (>=18,333,744): the claim carries the AM yield, so test
      surplus == float + storage.vault - storage.LP   and
      claim - storage.LP == AM - storage.vault.
    No SOAP getter exists on either v1 impl (selector absent), so soap is only implied
    (soap = accrued.LP - claim) and is labelled INFERRED.
    """
    print(f"# rpc={RPC} decompose pins={pins}")
    rows = []
    for block in pins:
        for name in POOLS:
            r = probe(name, block)
            rows.append(r)
            dec = 10 ** (18 - POOLS[name]["dec"])
            b, a = r["buckets"], r.get("milton_accrued") or []
            era = "v1" if r.get("rate_source") == "joseph_v1" else "v2"
            print(f"\n## {name} @ {r['block']} {era} ts={r.get('ts')} am_type={r['am_type']} am={r['am']}")
            if len(b) >= 4:
                print(f"   settled  cPF={b[0]:,} cRF={b[1]:,} LP={b[2]:,} vault={b[3]:,}")
            if len(a) >= 4:
                print(f"   accrued  cPF={a[0]:,} cRF={a[1]:,} LP={a[2]:,} vault={a[3]:,}")
                print(f"   G1 accrued_LP - settled_LP       = {a[2]-b[2]:,}")
                print(f"   G2 accrued_vault - settled_vault = {a[3]-b[3]:,}")
            if r["am_value_wad"] is not None and len(a) >= 4:
                print(f"   I1 AM value - accrued.vault      = {r['am_value_wad']-a[3]:,}")
            if r["float"] is not None and len(a) >= 4:
                R = r["float"] * dec + a[3] - (a[0] + a[1] + a[2])
                print(f"   R  float+accrued.vault-(cPF+cRF+LP)= {R:,}  (unbooked float)")
            if r["float"] is not None and len(b) >= 4 and r["am_value_wad"] is not None:
                print(f"   I4 surplus - (float+vault-LP)    = "
                      f"{(r['float']*dec + b[3] - b[2]) - (r['surplus_wad'] or 0):,}")
            if r["lp_claim"] is not None and r["am_value_wad"] is not None and len(b) >= 4:
                print(f"   I5 (claim-LP) - (AM-vault)       = "
                      f"{(r['lp_claim']-b[2]) - (r['am_value_wad']-b[3]):,}")
            if r["lp_claim"] is not None and len(a) >= 4:
                print(f"   implied soap = accrued.LP - claim= {a[2]-r['lp_claim']:,}")
            time.sleep(0.25)
    print("\n# DECOMPOSITION SUMMARY (wad; 0 = identity holds to the wei)")
    hdr = ("pin", "pool", "era", "I1 AM-accVault", "R unbooked", "I4 surplus-(f+v-LP)",
           "I5 (claim-LP)-(AM-v)", "implied soap")
    print("  " + " ".join(f"{h:>22}" for h in hdr))
    for r in rows:
        b, a = r["buckets"], r.get("milton_accrued") or []
        dec = 10 ** (18 - POOLS[r["pool"]]["dec"])
        era = "v1" if r.get("rate_source") == "joseph_v1" else "v2"
        v = lambda x: "n/a" if x is None else f"{x:,}"
        i1 = (r["am_value_wad"] - a[3]) if (r["am_value_wad"] is not None and len(a) >= 4) else None
        R = (r["float"] * dec + a[3] - (a[0] + a[1] + a[2])) if (r["float"] is not None and len(a) >= 4) else None
        i4 = ((r["float"] * dec + b[3] - b[2]) - r["surplus_wad"]) \
            if (r["float"] is not None and len(b) >= 4 and r["surplus_wad"] is not None) else None
        i5 = ((r["lp_claim"] - b[2]) - (r["am_value_wad"] - b[3])) \
            if (r["lp_claim"] is not None and r["am_value_wad"] is not None and len(b) >= 4) else None
        soap = (a[2] - r["lp_claim"]) if (r["lp_claim"] is not None and len(a) >= 4) else None
        print(f"  {r['block']:>10} {r['pool']:4s} {era} " + " ".join(
            f"{v(x):>22}" for x in (i1, R, i4, i5, soap)))
    print("\n# JSON-BEGIN")
    print(json.dumps({"rpc": RPC, "decompose": rows}))


def fee_attrib(pins):
    """S44: attribute the surplus residual to the pool's own fee books.

    S43 (M-155/M-157) left `R = float + accrued.vault - (cPF+cRF+LP)` unexplained and blocked on
    event logs. It does not need logs: the SAME settled books carry two protocol buckets after
    the four balance words — `storage.getExtendedBalance()` = [cPF, cRF, LP, vault,
    iporPublicationFee, treasury] — and `treasury.getIporPublicationFee()` is the live accumulator.

    Test (per pin, per pool):
        surplus == cPF + cRF + (LP - claim) + pubFee + treasury + resid      (v1, claim = Joseph rate)
        R       == pubFee + treasury + resid                                (v1 algebraic form)
        surplus == pubFee + treasury + resid + I5-ish                       (v2, reported as-is)
    A selector is checked with PUSH4 against the impl in force before its answer is used
    (M-147/M-153: absent getter == UNKNOWN, never 0).
    """
    print(f"# rpc={RPC} fee-attrib pins={pins}")
    rows = []
    for block in pins:
        for name in POOLS:
            r = probe(name, block)
            p = POOLS[name]
            dec = 10 ** (18 - p["dec"])
            stor_impl = "0x" + format(i(rpc("eth_getStorageAt", [p["storage"], hex(EIP1967_IMPL), hex(block)])),
                                      "040x")
            row = {k: r.get(k) for k in ("block", "pool", "ts", "am_type", "am", "float", "lp_claim",
                                         "surplus_wad", "surplus_wei", "rate_source")}
            row["storage_impl"] = stor_impl
            row["ext_selector"] = has_selector(stor_impl, block, S["getExtendedBalance()"])
            row["pf_selector"] = has_selector(r["treasury_impl"] if "treasury_impl" in r else
                                             impl_of(p["treasury"], block), block, S["getIporPublicationFee()"])
            ext = []
            if row["ext_selector"]:
                ext = [int(x, 16) for x in words(call(p["storage"], S["getExtendedBalance()"], block))]
            row["extended"] = ext
            pf_live = None
            if row["pf_selector"]:
                raw = call(p["treasury"], S["getIporPublicationFee()"], block)
                wl = words(raw)
                pf_live = int(wl[0], 16) if wl else None
            row["pubfee_getter_wad"] = pf_live
            a = r.get("milton_accrued") or []
            row["accrued"] = a
            R = None
            if r["float"] is not None and len(a) >= 4:
                R = r["float"] * dec + a[3] - (a[0] + a[1] + a[2])
            row["R_wad"] = R
            if len(ext) >= 6:
                row["pubfee_settled"] = ext[4]
                row["treasury_settled"] = ext[5]
                row["fee_books"] = ext[4] + ext[5]
                if R is not None:
                    row["resid_wad"] = R - ext[4] - ext[5]
                if r["surplus_wad"] is not None:
                    row["surplus_minus_books_wad"] = r["surplus_wad"] - ext[4] - ext[5]
            rows.append(row)
            print(f"\n## {name} @ {block} ts={row['ts']} era={'v1' if r.get('rate_source') == 'joseph_v1' else 'v2'} "
                  f"am_type={row['am_type']} storage_impl={stor_impl} ext={row['ext_selector']} "
                  f"pf_getter={row['pf_selector']}")
            if len(ext) >= 6:
                print(f"   settled  cPF={ext[0]:,} cRF={ext[1]:,} LP={ext[2]:,} vault={ext[3]:,}")
                print(f"   fee books  pubFee={ext[4]:,} treasury={ext[5]:,} sum={ext[4]+ext[5]:,}")
            if pf_live is not None:
                print(f"   treasury.getIporPublicationFee() (live) = {pf_live:,}")
            if R is not None and len(ext) >= 6:
                print(f"   R (float+accrued.vault-(cPF+cRF+LP))   = {R:,}")
                print(f"   resid = R - pubFee - treasury          = {R - ext[4] - ext[5]:,}")
            if r["surplus_wad"] is not None and len(ext) >= 6:
                print(f"   surplus - pubFee - treasury            = {r['surplus_wad'] - ext[4] - ext[5]:,}")
            time.sleep(0.2)
    print("\n# FEE-BOOK ATTRIBUTION (wad; resid tiny = the surplus is the pool's own fee books + resid)")
    hdr = ("pin", "pool", "era", "R", "pubFee", "treasury", "fee books", "resid", "surplus-fee books")
    print("  " + " ".join(f"{h:>20}" for h in hdr))
    for row in rows:
        v = lambda x: "n/a" if x is None else f"{x:,}"
        print(f"  {row['block']:>10} {row['pool']:4s} "
              f"{'v1' if row['rate_source'] == 'joseph_v1' else 'v2'} " + " ".join(
                  f"{v(x):>20}" for x in (row.get("R_wad"), row.get("pubfee_settled"),
                                          row.get("treasury_settled"), row.get("fee_books"),
                                          row.get("resid_wad"), row.get("surplus_minus_books_wad"))))
    print("\n# JSON-BEGIN")
    print(json.dumps({"rpc": RPC, "fee_attrib": rows}))


def main():
    if "--deploy-scan" in sys.argv:
        k = sys.argv.index("--deploy-scan")
        lo, hi = int(sys.argv[k + 1]), int(sys.argv[k + 2])
        deploy_scan(lo, hi)
        return
    if "--generation-scan" in sys.argv:
        k = sys.argv.index("--generation-scan")
        mx = int(sys.argv[k + 3]) if len(sys.argv) > k + 3 else 6
        generation_scan(int(sys.argv[k + 1]), int(sys.argv[k + 2]), mx)
        return
    if "--decompose" in sys.argv:
        k = sys.argv.index("--decompose")
        decompose([int(x) for x in sys.argv[k + 1:]])
        return
    if "--fee-attrib" in sys.argv:
        k = sys.argv.index("--fee-attrib")
        fee_attrib([int(x) for x in sys.argv[k + 1:]])
        return
    pins = PINS
    if len(sys.argv) > 1 and sys.argv[1] != "--rpc":
        pins = [int(x) for x in sys.argv[1:]]
    head = i(rpc("eth_blockNumber", []))
    print(f"# rpc={RPC} head={head} pins={pins}")
    rows = []
    for block in pins:
        for name in POOLS:
            try:
                r = probe(name, block)
            except RuntimeError as e:
                print(f"\n## {name} @ {block}: ERROR {e}")
                continue
            rows.append(r)
            show(r)
    print("\n# SUMMARY (surplus_wei by pin)")
    for name in POOLS:
        print(f"  {name}: " + " ".join(f"{r['block']}={r['surplus_wei']}" for r in rows if r["pool"] == name))
    print("\n# JSON-BEGIN")
    print(json.dumps({"rpc": RPC, "head": head, "rows": rows}))


if __name__ == "__main__":
    main()
