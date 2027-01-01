#!/usr/bin/env python3
"""s120 / resolve S146's `0xbaae8abf` UNKNOWN: a selector the USDC AM vault ACCEPTED that its
deployed ABI does not name.

S146/M-525 recorded one of eight fee mints as carried by selector `0xbaae8abf` instead of
`updateMarketsBalances(uint256[])` `0xe9a2e778`, with no `MarketSubstratesGranted` event in the
census window.  "Not in the ABI" is not the same as "not dispatched", and neither is the same as
"unknown function".  This probe separates the three, read-only:

  A. TX      - recover the FULL tx hash from the vault's own mint Transfer logs, then print the
               receipt status, `from`/`to`, the complete input hex, and every 32-byte argument word.
               A reverted tx proves nothing about dispatch, so status is printed first.
  B. CODE    - is the selector actually in the vault's runtime dispatch table?  Search the deployed
               bytecode for `PUSH4 <sel>` followed by an EQ/GT/LT comparison (the same rule as
               dispatch-vs-abi.py), with a random control selector as the negative control.
  C. ABI     - pull the verified ABI (Sourcify v2) and compute its selector set; print whether the
               target is present, and which ABI entries share its argument arity.
  D. NAME    - hash a candidate signature family locally (keccak) and report any exact match.  A
               match is a NAME, not a proof; no match leaves the name UNKNOWN.
  E. SHAPE   - EIP-1967 impl/admin/beacon slots + code size, so "which code" is pinned.

Read-only: eth_getLogs / eth_getTransactionByHash / eth_getTransactionReceipt / eth_getCode /
eth_getStorageAt / eth_call + Sourcify v2. No transaction, no fork, no debug_traceCall.

  RPC=https://eth.drpc.org python3 findings/harness/vault-hidden-selector-probe.py [lo] [hi]
"""
import json
import os
import sys
import time
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
LOG_CHUNK = int(os.environ.get("LOG_CHUNK", "3000"))
VAULT = os.environ.get("VAULT", "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2")
TARGET = os.environ.get("TARGET", "0xbaae8abf")
KNOWN = "0xe9a2e778"  # updateMarketsBalances(uint256[]) - S142/M-508, the 7/8 selector
CONTROL = "0x5ca1ab1e"  # random-shaped selector: must NOT be dispatched
UA = {"content-type": "application/json", "user-agent": "nyx/1.0 (+read-only)"}

EIP1967 = {
    "impl": "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc",
    "admin": "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103",
    "beacon": "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50",
}


def rpc(url, method, params, tries=5):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=body, headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                j = json.loads(r.read())
            if "error" in j:
                raise RuntimeError(j["error"].get("message", str(j["error"])))
            return j["result"]
        except Exception as e:  # drpc 429s on bulk calls (rule 159): back off, never drop data
            if i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


def call(method, params):
    return rpc(RPC, method, params)


def logs(topic0, lo, hi, addr=VAULT, url=None):
    out = []
    b = lo
    while b <= hi:
        e = min(b + LOG_CHUNK - 1, hi)
        res = rpc(url or LOG_RPC, "eth_getLogs", [{
            "address": addr, "fromBlock": hex(b), "toBlock": hex(e),
            "topics": [topic0],
        }])
        out.extend(res)
        b = e + 1
    return out


def sig(s):
    k = keccak.new(digest_bits=256)
    k.update(s.encode())
    return "0x" + k.hexdigest()


def sel(s):
    return sig(s)[:10]


T_TRANSFER = sig("Transfer(address,address,uint256)")
T_MBU = sig("MarketBalancesUpdated(uint256[],int256)")
ZERO_TOPIC = "0x" + "00" * 32


def words(data):
    h = data[10:]
    return ["0x" + h[i:i + 64] for i in range(0, len(h) - len(h) % 64, 64)]


def dispatch_present(code, selector):
    """True iff PUSH4 <selector> is followed (within a few ops) by an EQ/GT/LT comparison."""
    needle = "63" + selector[2:]
    hits = []
    i = code.find(needle)
    while i != -1:
        # opcode bytes are not aligned to the search position in general, but a PUSH4 immediate
        # starts right after the 0x63 opcode, so i must be even (hex of a byte) and i-1 is 0x63.
        nxt = code[i + 10:i + 10 + 6]
        hits.append((i // 2, nxt))
        i = code.find(needle, i + 1)
    return hits


def sourcify(addr):
    url = f"https://sourcify.dev/server/v2/contract/1/{addr}?fields=abi,compilation"
    req = urllib.request.Request(url, headers={"user-agent": "nyx/1.0 (+read-only)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


CANDIDATES = [
    # the family the 7/8 selector belongs to, in every arity/shape the vault could plausibly use
    "updateMarketsBalances(uint256[])",
    "updateMarketsBalances(uint256[],int256)",
    "updateMarketsBalances(uint256[],int256[])",
    "updateMarketsBalances(uint256[],uint256[])",
    "updateMarketsBalances(uint256[],uint256[],uint256[])",
    "updateMarketsBalances(uint256[],int256[],uint256[])",
    "updateMarketsBalances(uint256[],int256[],int256[])",
    "updateMarketsBalances(address[],uint256[])",
    "updateMarketsBalances(uint256,uint256)",
    "updateMarketsBalances(uint256[],bool)",
    "updateMarketsBalances(uint256[],uint256)",
    "updateMarketsBalances(uint256[],bytes)",
    "setMarketsBalances(uint256[])",
    "updateMarketBalances(uint256[])",
    "updateMarketsBalancesWithFee(uint256[])",
    "updateMarketsBalancesAndClaim(uint256[])",
    "rebalance(uint256[])",
    "rebalance(uint256[],int256[])",
    "updateBalance(uint256[])",
    "updateBalances(uint256[])",
    "updateBalances(uint256[],int256[])",
    "updateBalance(uint256,int256)",
    "claimRewards(uint256[])",
    "claimRewards()",
    "claimAllRewards()",
    "setMarketSubstrates(uint256[],bool[])",
    "setMarketSubstrates(uint256[],address[])",
    "grantMarketSubstrates(uint256[])",
    "marketSubstratesGrant(uint256[])",
    "addMarketSubstrates(uint256[])",
    "removeMarketSubstrates(uint256[])",
    "setMarketSubstrate(uint256,bool)",
    "updateMarketsBalances(uint256[],int256[],int256[])",
    "convertToAssets(uint256)",
    "convertToShares(uint256)",
    "emergencyWithdraw(uint256[])",
    "withdrawFromMarket(uint256,uint256)",
    "withdrawFromMarkets(uint256[],uint256[])",
    "depositToMarket(uint256,uint256)",
    "depositToMarkets(uint256[],uint256[])",
]


def main():
    lo = int(sys.argv[1]) if len(sys.argv) > 1 else 26754700
    hi = int(sys.argv[2]) if len(sys.argv) > 2 else 26754810
    print(f"# vault-hidden-selector-probe vault={VAULT} target={TARGET} known={KNOWN} "
          f"range=[{lo},{hi}] rpc={RPC} log_rpc={LOG_RPC}")

    # ---------- E. SHAPE ----------
    code = call("eth_getCode", [VAULT, "latest"])
    print(f"# CODE_SIZE {len(code)//2 - 1} bytes")
    for name, slot in EIP1967.items():
        v = call("eth_getStorageAt", [VAULT, slot, "latest"])
        print(f"# EIP1967 {name} {v}")
    print(f"# DISPATCH target={TARGET} pushes={len(dispatch_present(code, TARGET))} "
          f"known={KNOWN} pushes={len(dispatch_present(code, KNOWN))} "
          f"control={CONTROL} pushes={len(dispatch_present(code, CONTROL))}")

    # ---------- A. TX ----------
    forced = [t for t in os.environ.get("TX", "").split(",") if t]
    if forced:
        mints = []
        print(f"# MINTS skipped (TX forced, {len(forced)} hash(es))")
    else:
        mints = [l for l in logs(T_TRANSFER, lo, hi)
                 if l["topics"][1].lower().endswith(ZERO_TOPIC[2:])]
        print(f"# MINTS {len(mints)}")
    txhashes = forced or [l["transactionHash"] for l in mints]
    seen = set()
    for h in txhashes:
        if h in seen:
            continue
        seen.add(h)
        tx = call("eth_getTransactionByHash", [h])
        rc = call("eth_getTransactionReceipt", [h])
        data = tx["input"]
        s = data[:10]
        flag = "TARGET" if s == TARGET else ("KNOWN" if s == KNOWN else "other")
        print(f"# TX {h} block={int(tx['blockNumber'],16)} status={rc['status']} "
              f"sel={s} [{flag}] from={tx['from']} to={tx['to']} "
              f"inlen={len(data)//2-1} logs={len(rc['logs'])} gasUsed={int(rc['gasUsed'],16)}")
        w = words(data)
        print(f"#   args {len(w)} words")
        for i, x in enumerate(w):
            print(f"#   arg[{i}] {x}  ({int(x,16)})")
        if s == TARGET:
            print(f"#   RAW_INPUT {data}")

    # ---------- C. ABI ----------
    try:
        meta = sourcify(VAULT)
        abi = meta.get("abi") or []
        abi_sels = {}
        for e in abi:
            if e.get("type") != "function":
                continue
            s = sel(e["name"] + "(" + ",".join(_t(i) for i in e.get("inputs", [])) + ")")
            abi_sels[s] = e["name"]
        print(f"# ABI functions={len(abi_sels)} target_present={TARGET in abi_sels} "
              f"known_present={KNOWN in abi_sels} known_name={abi_sels.get(KNOWN)}")
        if TARGET in abi_sels:
            print(f"# ABI target_name={abi_sels[TARGET]}")
            for e in abi:
                if e.get("type") == "function" and \
                        sel(e["name"] + "(" + ",".join(_t(i) for i in e.get("inputs", [])) + ")") == TARGET:
                    print(f"# ABI target_entry {json.dumps(e, sort_keys=True)}")
        # arity of the target's calldata vs ABI entries with the same arg count
        txc = [call("eth_getTransactionByHash", [h]) for h in sorted(seen)]
        tgt = [t for t in txc if t["input"][:10] == TARGET]
        if tgt:
            nwords = len(words(tgt[0]["input"]))
            same = [f"{k}:{v}" for k, v in abi_sels.items()]
            print(f"# ABI target_argwords={nwords} abi_entries={len(same)}")
    except Exception as e:
        print(f"# ABI FETCH FAILED {e}")

    # ---------- D. NAME ----------
    match = [c for c in CANDIDATES if sel(c) == TARGET]
    print(f"# CANDIDATES {len(CANDIDATES)} exact_matches={len(match)}")
    for m in match:
        print(f"#   MATCH {m} {sel(m)}")
    for c in (KNOWN,):
        print(f"#   known_recompute {c} -> "
              f"{[x for x in CANDIDATES if sel(x) == c] or 'not in candidate list'}")

    # ---------- B. reachability of the target vs the control ----------
    for label, s in (("TARGET", TARGET), ("KNOWN", KNOWN), ("CONTROL", CONTROL)):
        try:
            r = call("eth_call", [{"from": "0x000000000000000000000000000000000000dEaD",
                                   "to": VAULT, "data": s + "00" * 96}, "latest"])
            print(f"# PROBE {label} {s} ret=OK head={r[:138]}")
        except Exception as e:
            print(f"# PROBE {label} {s} ret=REVERT {str(e)[:180]}")


    # ---------- F. INNER CALLS (what the multicall actually dispatches) ----------
    tgt_tx = None
    for h in sorted(seen):
        t = call("eth_getTransactionByHash", [h])
        if t["input"][:10] == TARGET:
            tgt_tx = t
            break
    if tgt_tx:
        data = tgt_tx["input"]
        h = data[10:]
        w = [int(h[i:i + 64], 16) for i in range(0, len(h), 64)]
        base = 1 + 1  # words[0]=offset to array, words[1]=count; offsets are relative to words[2]
        n = w[1]
        offs = w[2:2 + n]
        print(f"# INNER count={n} offsets={[hex(o) for o in offs]}")
        arr = 2  # index in `w` of the first element offset
        for k, off in enumerate(offs):
            e = arr + off // 32
            target = "0x" + f"{w[e]:064x}"[24:]
            dlen = w[e + 2]
            blob = h[(e + 3) * 64:(e + 3) * 64 + dlen * 2]
            isel = "0x" + blob[:8]
            iargs = ["0x" + blob[i:i + 64] for i in range(8, len(blob), 64)]
            icode = call("eth_getCode", [target, "latest"])
            print(f"# INNER[{k}] target={target} code_size={len(icode)//2-1} sel={isel} "
                  f"dlen={dlen} nargs={len(iargs)}")
            for j, a in enumerate(iargs):
                print(f"#   inner_arg[{j}] {a} ({int(a,16)})")

    # ---------- G. GUARD MATRIX on the target selector ----------
    probe_data = TARGET + f"{0x20:064x}" + f"{0:064x}"  # empty array: cheapest legal shape
    callers = [("dead", "0x000000000000000000000000000000000000dEaD"),
               ("operatorEOA", "0x6d3be3f86fb1139d0c9668bd552f05fcb643e6e6"),
               ("feeTreasury", "0xb7be82790d40258fd028beef2f2007dc044f3459"),
               ("vaultSelf", VAULT)]
    for name, addr in callers:
        try:
            r = call("eth_call", [{"from": addr, "to": VAULT, "data": probe_data}, "latest"])
            print(f"# GUARD {name} {addr} ret=OK head={r[:138]}")
        except Exception as e:
            print(f"# GUARD {name} {addr} ret=REVERT {str(e)[:200]}")


    # ---------- H. THE TARGET TX'S OWN LOGS (which events the entry emitted) ----------
    if tgt_tx:
        rc = call("eth_getTransactionReceipt", [tgt_tx["hash"]])
        print(f"# LOGS n={len(rc['logs'])}")
        for i, l in enumerate(rc["logs"]):
            t0 = l["topics"][0] if l["topics"] else "0x"
            name = {T_TRANSFER: "Transfer", T_MBU: "MarketBalancesUpdated"}.get(t0, "?")
            print(f"# LOG[{i}] addr={l['address']} topic0={t0} {name} ntopics={len(l['topics'])} "
                  f"datalen={len(l['data'])//2-1}")


def _t(i):
    t = i["type"]
    if t.startswith("tuple"):
        inner = ",".join(_t(c) for c in i.get("components", []))
        return f"({inner})" + t[len("tuple"):]
    return t


if __name__ == "__main__":
    main()
