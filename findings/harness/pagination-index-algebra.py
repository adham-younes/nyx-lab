#!/usr/bin/env python3
"""C-137 - pagination/offset index algebra of the swap-id registry.

Three lenses, read-only:
  L1 MODEL   exhaustive model of the three arithmetic sites over a bounded domain
             (resolveResultSetSize + the getSwapIds cross-array walk + ids[i+offset]).
  L2 DEPLOYED eth_call boundary probe on every in-scope AmmStorage proxy
             (chunk=0, chunk=MAX+1, offset=total, offset=total+1) - the only
             deployed-code behaviour reachable while the books are empty.
  L3 CALLERS static caller census of getSwapIds/getSwaps* across every cached
             verified source: does any in-scope contract consume the page on-chain?

No RPC write, no tx, no fork. Usage: python3 findings/harness/pagination-index-algebra.py
"""
import json
import glob
import sys
import requests

RPC = "https://eth.drpc.org"
SEL = {
    "getSwapIds(address,uint256,uint256)": "0x7f7fa13e",
    "getSwapsPayFixed(address,uint256,uint256)": "0x282ecbf0",
    "getSwapsReceiveFixed(address,uint256,uint256)": "0xe9c12eb1",
    "getLastSwapId()": "0xfb1ce882",
}
STORAGE_USDC = "0xb3d1c1ab4d30800162da40eb18b3024154924ba5"  # resolved in L2
SEL_GOV = "0x6e8b13c4"  # getAmmGovernancePoolConfiguration(address), index 2 = ammStorage (s82)
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
ASSETS = {
    "USDC": ("0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", "V2, 0.62"),
    "USDT": ("0xdAC17F958D2ee523a2206206994597C13D831ec7", "V2, 0.62"),
    "weETH": ("0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee", "V1, 0.67"),
}
MAX_CHUNK = 50  # Constants.MAX_CHUNK_SIZE, both twins
# revert strings, not custom errors: IporErrors.CHUNK_SIZE_EQUAL_ZERO = "IPOR_009"
ERR_CHUNK_ZERO = "IPOR_009"
ERR_CHUNK_BIG = "IPOR_010"


# ---------------------------------------------------------------- L1 MODEL
def resolve(total, offset, chunk):
    if offset > total:
        return 0
    if offset + chunk < total:
        return chunk
    return total - offset


def page(pf_ids, rf_ids, offset, chunk):
    """Model of getSwapIds: returns [(id, direction)] and raises IndexError on OOB."""
    total = len(pf_ids) + len(rf_ids)
    n = resolve(total, offset, chunk)
    out = []
    for i in range(n):
        if offset + i < len(pf_ids):
            out.append((pf_ids[offset + i], 0))
        else:
            out.append((rf_ids[offset + i - len(pf_ids)], 1))
    return total, out


def lens1():
    print("# L1 MODEL - bounded exhaustive check of the three index sites")
    cases = viol = 0
    oob = 0
    for n_pf in range(0, 7):
        for n_rf in range(0, 7):
            pf = [100 + k for k in range(n_pf)]
            rf = [900 + k for k in range(n_rf)]
            total = n_pf + n_rf
            expect = [(i, 0) for i in pf] + [(i, 1) for i in rf]
            for chunk in range(1, 9):
                for offset in range(0, total + 3):
                    cases += 1
                    try:
                        got_total, ids = page(pf, rf, offset, chunk)
                    except IndexError:
                        oob += 1
                        continue
                    if got_total != total:
                        viol += 1
                        print("VIOL totalCount", n_pf, n_rf, offset, chunk)
                    want = expect[offset:offset + chunk]
                    if ids != want:
                        viol += 1
                        print("VIOL page", n_pf, n_rf, offset, chunk, ids, want)
            # partition property: consecutive pages at the contract's own MAX_CHUNK
            for chunk in (1, 2, 3, MAX_CHUNK):
                seen = []
                off = 0
                while off <= total:
                    _, ids = page(pf, rf, off, chunk)
                    if not ids:
                        break
                    seen += ids
                    off += chunk
                if seen != expect:
                    viol += 1
                    print("VIOL partition", n_pf, n_rf, chunk, seen, expect)
    print(f"CASES {cases} | VIOLATIONS {viol} | OOB {oob}")
    print("RESULT L1", "PASS" if viol == 0 and oob == 0 else "FAIL")
    return viol == 0 and oob == 0


# ------------------------------------------------------------- L2 DEPLOYED
def eth_call(to, data, block="latest"):
    r = requests.post(
        RPC,
        json={"jsonrpc": "2.0", "id": 1, "method": "eth_call",
              "params": [{"to": to, "data": data}, block]},
        timeout=30,
    ).json()
    return r.get("result"), (r.get("error") or {}).get("message")


def enc_call(sel, account, offset, chunk):
    a = account.lower().replace("0x", "").rjust(64, "0")
    return sel + a + hex(offset)[2:].rjust(64, "0") + hex(chunk)[2:].rjust(64, "0")


def lens2():
    print("\n# L2 DEPLOYED - boundary probe (books are empty; head state)")
    print("# storage proxy resolved on-chain: router.getAmmGovernancePoolConfiguration(asset)[2]")
    zero = "0x" + "0" * 40
    ok = True
    for name, (asset, era) in ASSETS.items():
        gov = eth_call(ROUTER, SEL_GOV + asset[2:].lower().rjust(64, "0"))[0]
        if gov is None:
            print(f"\n## {name}: UNMEASURED (governance getter failed)")
            ok = False
            continue
        words = gov[2:]
        addr = "0x" + words[64 * 2:64 * 3][24:]
        last, err = eth_call(addr, SEL["getLastSwapId()"])
        print(f"\n## {name} AmmStorage proxy {addr} ({era})")
        print(f"getLastSwapId -> {int(last, 16) if last else err}")
        for label, off, chunk in [
            (f"chunk=0 (expect revert {ERR_CHUNK_ZERO})", 0, 0),
            (f"chunk={MAX_CHUNK} (expect accepted)", 0, MAX_CHUNK),
            (f"chunk={MAX_CHUNK + 1} (expect revert {ERR_CHUNK_BIG})", 0, MAX_CHUNK + 1),
            ("offset=0 chunk=1 (empty registry)", 0, 1),
            ("offset=1 chunk=1 (offset>total)", 1, 1),
        ]:
            res, err = eth_call(addr, enc_call(SEL["getSwapIds(address,uint256,uint256)"], zero, off, chunk))
            if res is not None:
                w = res[2:]
                print(f"getSwapIds {label}: OK totalCount={int(w[:64], 16)} idsLen={int(w[64:128], 16)}")
                if chunk > MAX_CHUNK or chunk == 0:
                    ok = False
                    print("  !! expected revert, got a result")
            else:
                print(f"getSwapIds {label}: REVERT {err}")
                want = ERR_CHUNK_ZERO if chunk == 0 else (ERR_CHUNK_BIG if chunk > MAX_CHUNK else None)
                if want and want not in (err or ""):
                    ok = False
                    print(f"  !! expected {want} in the revert text")
        for fn in ("getSwapsPayFixed(address,uint256,uint256)", "getSwapsReceiveFixed(address,uint256,uint256)"):
            res, err = eth_call(addr, enc_call(SEL[fn], zero, 0, MAX_CHUNK))
            if res is not None:
                w = res[2:]
                print(f"{fn.split('(')[0]} off=0 chunk={MAX_CHUNK}: OK totalCount={int(w[:64], 16)} "
                      f"len={int(w[64:128], 16)}")
            else:
                print(f"{fn.split('(')[0]} off=0 chunk={MAX_CHUNK}: REVERT {err}")
                ok = False
    print("RESULT L2", "PASS" if ok else "FAIL")
    return ok


# ------------------------------------------------------------------ L4 LIVE
# Historical block where the registry is non-empty. Buyer obtained with a getter
# only (getSwap(direction, id).buyer), never from logs.
# (block, buyer): chosen by scanning getSwapsPayFixed/getSwapsReceiveFixed totals so that
# at least one account holds ids in BOTH arrays at the same block - the only state that
# exercises the cross-array walk `offset + i - payFixedLength`.
HIST_CASES = [
    ("0x169a220", "0x96900ee60c4e20f61d5b08c5608c52a1cd9c18ff"),  # 23,700,000: payFixed 2, receiveFixed 1
    ("0x16fbca0", "0xfd9f45f118f0a6aaa0eb1491576e79e6899c4e35"),  # 24,100,000: payFixed 2, receiveFixed 0
]


def dec_swap_ids(res):
    w = [res[2:][i:i + 64] for i in range(0, len(res[2:]), 64)]
    total = int(w[0], 16)
    off = int(w[1], 16) // 32
    n = int(w[off], 16)
    out = [(int(w[off + 1 + 2 * k], 16), int(w[off + 2 + 2 * k], 16)) for k in range(n)]
    return total, out


def dec_swaps(res):
    w = [res[2:][i:i + 64] for i in range(0, len(res[2:]), 64)]
    total = int(w[0], 16)
    off = int(w[1], 16) // 32
    n = int(w[off], 16)
    rows = []
    for k in range(n):
        base = off + 1 + 11 * k
        rows.append({
            "id": int(w[base], 16),
            "buyer": "0x" + w[base + 1][24:],
            "idsIndex": int(w[base + 4], 16),
            "state": int(w[base + 10], 16),
        })
    return total, rows


def lens4():
    print("\n# L4 LIVE - cross-array walk on a NON-EMPTY registry")
    ok = True
    for HIST_BLOCK, buyer in HIST_CASES:
        print(f"\n## block {HIST_BLOCK} ({int(HIST_BLOCK, 16)}) buyer {buyer}")
        res, err = eth_call(STORAGE_USDC, enc_call(SEL["getSwapIds(address,uint256,uint256)"], buyer, 0, MAX_CHUNK), HIST_BLOCK)
        if res is None:
            print("  UNMEASURED", err)
            ok = False
            continue
        total, full = dec_swap_ids(res)
        pf_total, pf = dec_swaps(eth_call(STORAGE_USDC, enc_call(SEL["getSwapsPayFixed(address,uint256,uint256)"], buyer, 0, MAX_CHUNK), HIST_BLOCK)[0])
        rf_total, rf = dec_swaps(eth_call(STORAGE_USDC, enc_call(SEL["getSwapsReceiveFixed(address,uint256,uint256)"], buyer, 0, MAX_CHUNK), HIST_BLOCK)[0])
        print(f"  getSwapIds totalCount={total} len={len(full)} | payFixed total={pf_total} len={len(pf)} "
              f"| receiveFixed total={rf_total} len={len(rf)}")
        if total != pf_total + rf_total:
            ok = False
            print("  !! totalCount != payFixed+receiveFixed")
        # expected concatenation, ids from the two per-direction lenses
        expect = [(s["id"], 0) for s in pf] + [(s["id"], 1) for s in rf]
        print(f"  CONCAT MATCH getSwapIds==[payFixed ids, receiveFixed ids]: {full == expect}")
        if full != expect:
            ok = False
            print("   got ", full)
            print("   want", expect)
        # idsIndex == position inside its own array (the pop invariant)
        bad_pf = [s for k, s in enumerate(pf) if s["idsIndex"] != k]
        bad_rf = [s for k, s in enumerate(rf) if s["idsIndex"] != k]
        print(f"  IDSINDEX position-consistent: payFixed {len(pf) - len(bad_pf)}/{len(pf)}, "
              f"receiveFixed {len(rf) - len(bad_rf)}/{len(rf)}")
        if bad_pf or bad_rf:
            ok = False
            print("   !! drift", bad_pf[:3], bad_rf[:3])
        # pagination partition at several chunk sizes, including the mixed-array page
        for chunk in (1, 2, 3, 5, MAX_CHUNK):
            pages, off = [], 0
            while off <= total:
                r, e = eth_call(STORAGE_USDC, enc_call(SEL["getSwapIds(address,uint256,uint256)"], buyer, off, chunk), HIST_BLOCK)
                if r is None:
                    print(f"  chunk={chunk} offset={off} REVERT {e}")
                    ok = False
                    break
                _, ids = dec_swap_ids(r)
                if not ids:
                    break
                pages += ids
                off += chunk
            good = pages == full
            print(f"  PARTITION chunk={chunk}: pages==full {good} ({len(pages)} ids)")
            if not good:
                ok = False
                print("   got ", pages)
        if pf and rf:
            r, _ = eth_call(STORAGE_USDC, enc_call(SEL["getSwapIds(address,uint256,uint256)"], buyer, len(pf) - 1, 2), HIST_BLOCK)
            _, mixed = dec_swap_ids(r)
            print(f"  MIXED PAGE offset={len(pf) - 1} chunk=2 -> {mixed} "
                  f"(expect [({pf[-1]['id']},0),({rf[0]['id']},1)]): "
                  f"{mixed == [(pf[-1]['id'], 0), (rf[0]['id'], 1)]}")
            if mixed != [(pf[-1]['id'], 0), (rf[0]['id'], 1)]:
                ok = False
        # boundary: offset == total and offset == total+1 must both be empty
        for off in (total, total + 1):
            r, e = eth_call(STORAGE_USDC, enc_call(SEL["getSwapIds(address,uint256,uint256)"], buyer, off, MAX_CHUNK), HIST_BLOCK)
            _, ids = dec_swap_ids(r) if r else (None, None)
            print(f"  BOUNDARY offset={off}: len={len(ids) if ids is not None else 'UNMEASURED'} (expect 0)")
            if ids != []:
                ok = False
    print("RESULT L4", "PASS" if ok else "FAIL")
    return ok


# -------------------------------------------------------------- L3 CALLERS
def lens3():
    print("\n# L3 CALLERS - who consumes a page, across every cached verified source")
    pats = ["getSwapIds(", "getSwapsPayFixed(", "getSwapsReceiveFixed(", "_getPositions("]
    hits = {p: [] for p in pats}
    files = sorted(glob.glob("findings/snapshots/.sourcify-cache/*.json"))
    seen = set()
    for f in files:
        d = json.load(open(f))
        for path, body in (d.get("sources") or {}).items():
            c = body.get("content") or ""
            key = (path, hash(c))
            if key in seen:
                continue
            seen.add(key)
            for ln, line in enumerate(c.splitlines(), 1):
                for p in pats:
                    if p in line and not line.strip().startswith("//"):
                        hits[p].append((path, ln, line.strip()[:110]))
    for p in pats:
        callers = [h for h in hits[p] if not h[2].startswith("function ")]
        print(f"\n## {p} occurrences={len(hits[p])} non-declaration={len(callers)}")
        for path, ln, line in callers[:12]:
            print(f"   {path}:{ln}  {line}")
    print("RESULT L3", "no on-chain consumer" if not any(
        [h for h in hits[p] if not h[2].startswith("function ")] for p in pats) else "consumers exist")


if __name__ == "__main__":
    a = lens1()
    b = lens2()
    c = lens4()
    lens3()
    print("\nVERDICT", "L1/L2/L4 pass" if a and b and c else "see failures above")
    sys.exit(0)
