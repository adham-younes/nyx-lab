#!/usr/bin/env python3
"""s19 dispatch/write census of the in-scope treasury + storage IMPLEMENTATIONS.

Works from the deployed runtime bytecode, not from the ABI document:
  1. harvest every 4-byte constant the impl compares calldata against
     (PUSH4 0x63 and the 0.8.x PUSH32-left-aligned form 0x7f <sel><28 zero bytes>),
     remembering the PUSH site;
  2. fetch the Sourcify v2 ABI of the same impl and diff: selectors in code but
     not in the ABI == candidates for a hidden entry point;
  3. classify every candidate two independent ways:
       STATIC  -- dispatch key (EQ/JUMPI right after the PUSH) or outgoing calldata
                  (CALL/STATICCALL nearby)?
       DYNAMIC -- eth_call the PROXY with the bare selector from an unprivileged
                  EOA 0x..dEaD: a routed view returns data; unrouted lands in the
                  impl's empty fallback and reverts with empty data.
                  controls: 0xdeadbeef -> empty revert, getVersion() -> data;
  4. eth_call every ABI function on the proxy with zero args and classify the
     revert (Error(string) -> IPOR_xxx, Panic, custom selector, empty). Only a
     non-view function that does NOT revert could ever be an unguarded write.

Read-only: eth_getCode / eth_getStorageAt / eth_call. No transaction, no fork.

usage: python3 treasury-write-census.py [block|latest] > out.txt
"""
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from Crypto.Hash import keccak

RPC = "https://ethereum-rpc.publicnode.com"
EOA = "0x000000000000000000000000000000000000dEaD"
POOL = ThreadPoolExecutor(max_workers=8)

PROXIES = {
    "treasEth":   ("0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E", "AmmTreasuryBaseV2"),
    "treasWeEth": ("0xcC2fF2D38666723ea56c122097F6215B90d74196", "AmmTreasuryBaseV2"),
    "treasUsdc":  ("0x137000352B4ed784e8fa8815d225c713AB2e7Dc9", "AmmTreasury(legacy)"),
    "treasUsdt":  ("0x28BC58e600eF718B9E97d294098abecb8c96b687", "AmmTreasury(legacy)"),
    "storUsdc":   ("0xB3d1c1aB4D30800162da40eb18B3024154924ba5", "AmmStorage(legacy)"),
    "storUsdt":   ("0x364f116352EB95033D73822bA81257B8c1f5B1CE", "AmmStorage(legacy)"),
    "storWeEth":  ("0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5", "AmmStorageBaseV1"),
}
IMPL_SLOT = 0x360894A13BA1A3210667C828492DB98DCA3E2076CC3735A920A3CA505D382BBC

OP_NAMES = {0x14: "EQ", 0x57: "JUMPI", 0xF1: "CALL", 0xFA: "STATICCALL",
            0xF4: "DELEGATECALL", 0x52: "MSTORE", 0x35: "CALLDATALOAD", 0x1C: "SHR"}


def keccak4(sig):
    return "0x" + keccak.new(digest_bits=256, data=sig.encode()).hexdigest()[:8]


def rpc(method, params, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, data=body, headers={"Content-Type": "application/json"})
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                d = json.load(r)
            if "error" in d:
                raise RuntimeError(d["error"])
            return d["result"]
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"{method} failed: {last}")


def next_ops(b, i, want=12):
    n = len(b)
    got = 0
    while i < n and got < want:
        op = b[i]
        yield op
        got += 1
        i += 1 + (op - 0x5F) if 0x60 <= op <= 0x7F else 1


def code_selectors(code_hex):
    b = bytes.fromhex(code_hex[2:] if code_hex.startswith("0x") else code_hex)
    found = {}
    i, n = 0, len(b)
    while i < n:
        op = b[i]
        if op == 0x63 and i + 5 <= n:
            found.setdefault("0x" + b[i + 1:i + 5].hex(), (i, "PUSH4"))
            i += 5
            continue
        if op == 0x7F and i + 33 <= n:
            w = b[i + 1:i + 33]
            if w[4:] == b"\x00" * 28:
                found.setdefault("0x" + w[:4].hex(), (i, "PUSH32"))
            i += 33
            continue
        if 0x60 <= op <= 0x7F:
            i += 1 + (op - 0x5F)
            continue
        i += 1
    roles = {}
    for sel, (pos, kind) in found.items():
        names = [OP_NAMES.get(o) for o in next_ops(b, pos + (5 if kind == "PUSH4" else 33))]
        if "EQ" in names and "JUMPI" in names and names.index("EQ") < names.index("JUMPI"):
            roles[sel] = "DISPATCH"
        elif any(x in names for x in ("CALL", "STATICCALL", "DELEGATECALL")):
            roles[sel] = "OUTGOING_CALL"
        else:
            roles[sel] = "UNKNOWN_ROLE"
    return found, roles


def canon(t):
    if t["type"].startswith("tuple"):
        return "(" + ",".join(canon(c) for c in t.get("components", [])) + ")" + t["type"][5:]
    return t["type"]


def sig_of(fn):
    return fn["name"] + "(" + ",".join(canon(i) for i in fn.get("inputs", [])) + ")"


def static_words(inputs):
    words = 0
    for t in inputs:
        ty = canon(t)
        if ty.endswith("]") or ty in ("bytes", "string"):
            return None
        if ty.startswith("("):
            w = static_words(t.get("components", []))
            if w is None:
                return None
            words += w
        else:
            words += 1
    return words


def classify(err):
    data = (err.get("data") or "")
    if isinstance(data, dict):
        data = data.get("data") or data.get("result") or ""
    if not data or data == "0x":
        return "REVERT_EMPTY"
    sel = data[:10]
    if sel == "0x08c379a0":
        try:
            off = int(data[10:74], 16)
            lp = 10 + off * 2
            ln = int(data[lp:lp + 64], 16) * 2
            return "Error(" + bytes.fromhex(data[lp + 64:lp + 64 + ln]).decode(errors="replace") + ")"
        except Exception:  # noqa: BLE001
            return "Error(<undecodable>)"
    if sel == "0x4e487b71":
        try:
            return "Panic(" + str(int(data[10:74], 16)) + ")"
        except Exception:  # noqa: BLE001
            return "Panic(?)"
    return "CUSTOM" + sel


def probe(proxy, sel, nwords):
    data = sel + "00" * 32 * nwords if nwords else sel
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"from": EOA, "to": proxy, "data": data}, "latest"]}).encode()
    req = urllib.request.Request(RPC, data=body, headers={"Content-Type": "application/json"})
    for i in range(4):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                d = json.load(r)
            if "error" in d:
                return "REVERT", classify(d["error"])
            return "NO_REVERT", d.get("result", "")
        except Exception:  # noqa: BLE001
            time.sleep(1.5 * (i + 1))
    return "RPC_FAIL", ""


def main():
    pin = sys.argv[1] if len(sys.argv) > 1 else "latest"
    blk = int(rpc("eth_blockNumber", []), 16) if pin == "latest" else int(pin)
    tag = hex(blk)
    print(f"# treasury-write-census pin={blk} ({tag}) rpc={RPC} caller={EOA}")
    print("# controls: 0xdeadbeef must be REVERT_EMPTY, getVersion() must return data")

    impls = {}
    for name, (addr, fam) in PROXIES.items():
        slot = rpc("eth_getStorageAt", [addr, hex(IMPL_SLOT), tag])
        impl = "0x" + slot[-40:]
        code = rpc("eth_getCode", [impl, tag])
        impls[name] = (impl, code, fam)
        print(f"IMPL {name:11s} proxy={addr} impl={impl} size={len(code)//2-1}B family={fam}")

    for name, (impl, code, fam) in impls.items():
        proxy = PROXIES[name][0]
        sels, roles = code_selectors(code)
        abi = None
        try:
            with urllib.request.urlopen(
                    f"https://sourcify.dev/server/v2/contract/1/{impl}?fields=abi", timeout=45) as r:
                abi = json.load(r).get("abi")
        except Exception as e:  # noqa: BLE001
            print(f"## {name}: ABI fetch failed ({e})")
        print(f"\n## {name} impl={impl} {len(code)//2-1}B family={fam} "
              f"code_selectors={len(sels)} abi={'sourcify' if abi else 'none'}")

        abi_sels = {}
        if abi:
            for e in abi:
                if e.get("type") == "function":
                    abi_sels[keccak4(sig_of(e))] = e
            print(f"   abi_functions={len(abi_sels)} matched_in_code={len(set(abi_sels) & set(sels))} "
                  f"code_only={len(set(sels) - set(abi_sels))} abi_only={len(set(abi_sels) - set(sels))}")
            for s in sorted(set(abi_sels) - set(sels)):
                print(f"   ABI_ONLY {s} {sig_of(abi_sels[s])} (constant absent from code)")

        ctl = ["0xdeadbeef", keccak4("getVersion()")]
        jobs = {}
        for s in ctl:
            jobs[("CTL", s)] = POOL.submit(probe, proxy, s, 0)
        for s, e in (abi_sels or {}).items():
            nw = static_words(e.get("inputs", []))
            jobs[("ABI", s)] = POOL.submit(probe, proxy, s, nw if nw is not None else 0)
        if abi:
            for s in sorted(set(sels) - set(abi_sels)):
                jobs[("CODE", s)] = POOL.submit(probe, proxy, s, 0)
        res = {k: f.result() for k, f in jobs.items()}

        for s in ctl:
            st, det = res[("CTL", s)]
            print(f"   CONTROL    {st:10s} {s} {det[:44]}")
        rows = []
        for s, e in (abi_sels or {}).items():
            sm = e.get("stateMutability", "nonpayable")
            nw = static_words(e.get("inputs", []))
            st, det = res[("ABI", s)]
            if nw is None:
                det += " [dynamic-args zero-primed]"
            rows.append((sig_of(e), sm, st, det))
        rows.sort(key=lambda r: (r[2] != "NO_REVERT", r[0]))
        for sig, sm, st, det in rows:
            flag = "  <-- NONVIEW_NO_REVERT" if (st == "NO_REVERT" and sm not in ("view", "pure")) else ""
            print(f"   {sm:10s} {st:10s} {sig:56s} {det[:80]}{flag}")
        if abi:
            for s in sorted(set(sels) - set(abi_sels)):
                st, det = res[("CODE", s)]
                print(f"   CODE_ONLY  {roles[s]:13s} {st:10s} {s} {sels[s][1]:6s} {det[:52]}")


if __name__ == "__main__":
    main()
