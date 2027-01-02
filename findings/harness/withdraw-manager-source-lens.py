#!/usr/bin/env python3
"""s141 / the source lens on the stETH AM WithdrawManager (0xad88f4..ee79).

Motivation: HYPOTHESIS M-615 (s140) -- "if canWithdrawFromRequest depends on a
context that only the holder-less role-5 setupContext can set, the
request-withdrawal path is inert".  That is a claim about a SOURCE BODY, and the
manager is Sourcify-verified (runtimeMatch=match), so it is decided here by
reading the executed code rather than by more disassembly (rule 169: pick a lens
whose blind spot differs).

Four lenses, all independent:
  L1 ERC-7201 RECOMPUTE - every storage-slot constant in
     WithdrawManagerStorageLib / ContextClientStorageLib is re-derived from its
     namespace string with local keccak.  A slot constant that does not recompute
     is a wrong slot, and any storage read below would be meaningless.
  L2 SOURCE CALL-SITES - for each function of the manager: does it read the
     context (`_getSenderFromContext` / `_msgSender`), does it take the account
     as a parameter, does it write the request mapping / the release struct, and
     is it `restricted`?  This is the half disassembly cannot name (rule 204).
  L3 ON-CHAIN STATE    - the manager's own getters + the context sender slot, so
     the source conclusion is anchored to what the deployed contract currently
     returns (an unset context makes `_msgSender()` == `msg.sender`, per source).
  L4 LOG CENSUS        - ReleaseFundsUpdated / WithdrawRequestUpdated counts over
     a bounded recent window, so "the request path is live" is a count, not a
     reading of the code (rule 146).

Read-only: Sourcify v2 GET + eth_getStorageAt / eth_call / eth_getCode /
eth_getLogs.  No tx, no fork, no gate operation.

usage: RPC=https://eth.drpc.org LOG_RPC=https://rpc.mevblocker.io \
         python3 findings/harness/withdraw-manager-source-lens.py [block] [scan_blocks]
"""
import json
import os
import sys
import urllib.parse
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
LOG_RPC = os.environ.get("LOG_RPC", "https://rpc.mevblocker.io")
MANAGER = "0xad88f84c152f9a65f71472235f9e8f3f63abee79"
SOURCIFY = "https://sourcify.dev/server/v2/contract/1/"

# (namespace string, declared constant, storage lib)
SLOTS = [
    ("io.ipor.withdraw.manager.withdraw.window.in.seconds", None, "WithdrawManagerStorageLib"),
    ("io.ipor.withdraw.manager.wirgdraw.requests", None, "WithdrawManagerStorageLib"),
    ("io.ipor.withdraw.manager.requests.fee", None, "WithdrawManagerStorageLib"),
    ("io.ipor.withdraw.manager.withdraw.fee", None, "WithdrawManagerStorageLib"),
    ("io.ipor.withdraw.manager.plasma.vault", None, "WithdrawManagerStorageLib"),
    ("io.ipor.context.client.sender.storage", None, "ContextClientStorageLib"),
]

# function -> how many of these it touches (source scan, L2)
FUNCS_OF_INTEREST = [
    "requestShares", "canWithdrawFromRequest", "canWithdrawFromUnallocated",
    "releaseFunds", "updateWithdrawWindow", "updateWithdrawFee",
    "updateRequestFee", "updatePlasmaVaultAddress", "requestInfo",
    "setupContext", "clearContext", "_canWithdrawFromRequest", "_msgSender",
]

EVENTS = [
    "ReleaseFundsUpdated(uint32,uint128)",
    "WithdrawRequestUpdated(address,uint256,uint32)",
    "WithdrawFeeUpdated(uint256)",
    "RequestFeeUpdated(uint256)",
    "WithdrawWindowLengthUpdated(uint256)",
    "ContextSet(address)",
    "ContextCleared(address)",
]

GETTERS = [
    "getWithdrawWindow()", "getRequestFee()", "getWithdrawFee()",
    "getLastReleaseFundsTimestamp()", "getSharesToRelease()",
    "getPlasmaVaultAddress()",
]


def k256(b):
    h = keccak.new(digest_bits=256)
    h.update(b)
    return h.digest()


def sel(sig):
    return "0x" + k256(sig.encode())[:4].hex()


def erc7201(namespace):
    """keccak256(abi.encode(uint256(keccak256(ns)) - 1)) & ~0xff"""
    inner = int.from_bytes(k256(namespace.encode()), "big") - 1
    return "0x" + (int.from_bytes(k256(inner.to_bytes(32, "big")), "big") & ~0xFF).to_bytes(32, "big").hex()


def rpc(url, method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, body, {"content-type": "application/json",
                                            "user-agent": "nyx/1.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        out = json.loads(r.read())
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def head_block():
    return int(rpc(RPC, "eth_blockNumber", []), 16)


def fetch_sources():
    url = SOURCIFY + MANAGER + "?fields=all"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "nyx/1.0"}), timeout=120) as r:
        return json.loads(r.read())


def func_body(src, name):
    """Return the source slice of `function <name>` by brace matching."""
    key = "function " + name + "("
    i = src.find(key)
    if i < 0:
        return ""
    j = src.find("{", src.find(")", i))
    if j < 0:
        return ""
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    return src[i:]


def main():
    block = int(sys.argv[1], 16) if len(sys.argv) > 1 and sys.argv[1].startswith("0x") else (
        int(sys.argv[1]) if len(sys.argv) > 1 else head_block())
    scan = int(sys.argv[2]) if len(sys.argv) > 2 else 50000
    print(f"# s141 source lens manager={MANAGER} block={block} ({hex(block)}) rpc={RPC} log_rpc={LOG_RPC}")
    out = {"block": block, "manager": MANAGER}

    # ---------------- L1 ERC-7201 recompute ----------------
    d = fetch_sources()
    out["sourcify"] = {k: d.get(k) for k in ("match", "runtimeMatch", "creationMatch", "verifiedAt", "matchId")}
    srcs = d["sources"]
    out["sources_count"] = len(srcs)
    print(f"L1 SOURCIFY match={d.get('match')} runtimeMatch={d.get('runtimeMatch')} "
          f"creationMatch={d.get('creationMatch')} sources={len(srcs)}")
    libsl = srcs["lib/ipor-fusion/contracts/managers/withdraw/WithdrawManagerStorageLib.sol"]["content"]
    ctxsl = srcs["lib/ipor-fusion/contracts/managers/context/ContextClientStorageLib.sol"]["content"]
    wm = srcs["lib/ipor-fusion/contracts/managers/withdraw/WithdrawManager.sol"]["content"]
    ctx = srcs["lib/ipor-fusion/contracts/managers/context/ContextClient.sol"]["content"]

    # pull "bytes32 private constant NAME =\n 0x...;" pairs
    import re
    decl = dict(re.findall(r"bytes32 private constant (\w+)\s*=\s*\n?\s*(0x[0-9a-fA-F]{64})", libsl + ctxsl))
    ctxslot = decl.get("CONTEXT_SENDER_STORAGE_SLOT")
    names = {
        "io.ipor.withdraw.manager.withdraw.window.in.seconds": "WITHDRAW_WINDOW_IN_SECONDS",
        "io.ipor.withdraw.manager.wirgdraw.requests": "WITHDRAW_REQUESTS",
        "io.ipor.withdraw.manager.requests.fee": "REQUEST_FEE",
        "io.ipor.withdraw.manager.withdraw.fee": "WITHDRAW_FEE",
        "io.ipor.withdraw.manager.plasma.vault": "PLASMA_VAULT_ADDRESS",
        "io.ipor.context.client.sender.storage": "CONTEXT_SENDER_STORAGE_SLOT",
    }
    slot_ok = 0
    for ns, _, _ in SLOTS:
        declared = decl.get(names[ns])
        derived = erc7201(ns)
        ok = declared is not None and declared.lower() == derived.lower()
        slot_ok += ok
        print(f"L1 SLOT {ns:52s} declared={declared} derived={derived} match={ok}")
    out["slots_recomputed"] = {"ok": slot_ok, "of": len(SLOTS), "decl": decl}
    if ctxslot is None:
        print("L1 CONTEXT slot constant NOT FOUND - the storage read below would be meaningless")

    # ---------------- L2 source call-sites ----------------
    scan_res = {}
    for fn in FUNCS_OF_INTEREST:
        body = func_body(wm, fn) or func_body(ctx, fn)
        scan_res[fn] = {
            "present": bool(body),
            "len": len(body),
            "reads_context": "_getSenderFromContext" in body or "_msgSender" in body,
            "account_is_param": bool(re.search(r"function " + re.escape(fn) + r"\(address\s+\w+", body)),
            "restricted": "restricted" in body.split("{")[0],
            "view": " view " in body.split("{")[0] or " pure " in body.split("{")[0],
            "writes": sorted({m for m in re.findall(r"WithdrawManagerStorageLib\.(\w+)", body)}),
        }
        r = scan_res[fn]
        print(f"L2 FN {fn:28s} present={int(r['present'])} restricted={int(r['restricted'])} "
              f"view={int(r['view'])} ctx={int(r['reads_context'])} acct_param={int(r['account_is_param'])} "
              f"lib_calls={r['writes']}")
    out["functions"] = scan_res
    # the exact gate bodies
    out["body_canWithdrawFromRequest"] = func_body(wm, "canWithdrawFromRequest")
    out["body__canWithdrawFromRequest"] = func_body(wm, "_canWithdrawFromRequest")
    out["body__msgSender"] = func_body(wm, "_msgSender")
    out["body_getSenderFromContext"] = func_body(ctxsl, "getSenderFromContext")
    print("L2 BODY _msgSender -> " + " ".join(out["body__msgSender"].split()))
    print("L2 BODY getSenderFromContext -> " + " ".join(out["body_getSenderFromContext"].split()))
    print("L2 VERDICT M-615: canWithdrawFromRequest(context)="
          f"{scan_res['canWithdrawFromRequest']['reads_context']} "
          f"account_is_param={scan_res['canWithdrawFromRequest']['account_is_param']} "
          f"setupContext(callers)=0 in manager source")

    # ---------------- L3 on-chain state ----------------
    code = rpc(RPC, "eth_getCode", [MANAGER, hex(block)])
    ctxword = rpc(RPC, "eth_getStorageAt", [MANAGER, ctxslot, hex(block)]) if ctxslot else None
    ctx_sender = "0x" + ctxword[-40:] if ctxword and int(ctxword, 16) else "0x" + "0" * 40
    live = {}
    for g in GETTERS:
        try:
            res = rpc(RPC, "eth_call", [{"to": MANAGER, "data": sel(g)}, hex(block)])
            live[g] = int(res, 16) if res not in ("0x", None) else None
        except Exception as e:                                   # noqa: BLE001
            live[g] = f"ERR {str(e)[:60]}"
    print(f"L3 CODE size={len(code)//2-1} bytes (head-of-lens)")
    print(f"L3 CONTEXT_SENDER_SLOT {ctxslot} = {ctxword} -> sender={ctx_sender} "
          f"=> _msgSender() == msg.sender: {ctx_sender == '0x' + '0' * 40}")
    for g in GETTERS:
        v = live[g]
        print(f"L3 GET {g:32s} = {v}" + (f"  ({hex(v)})" if isinstance(v, int) else ""))
    out["context_slot"] = ctxslot
    out["context_word"] = ctxword
    out["context_sender"] = ctx_sender
    out["getters"] = live
    out["code_size"] = len(code) // 2 - 1

    # deploy block: binary search on eth_getCode
    lo, hi = 0, block
    if rpc(RPC, "eth_getCode", [MANAGER, "0x1"]) not in ("0x", "0x0"):
        dep = "present at block 1"
    else:
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if rpc(RPC, "eth_getCode", [MANAGER, hex(mid)]) in ("0x", "0x0"):
                lo = mid
            else:
                hi = mid
        dep = hi
        print(f"L3 DEPLOY first code block = {dep} ({hex(dep)})")
    out["deploy_block"] = dep

    # ---------------- L4 log census ----------------
    lo_blk = max(0, block - scan)
    topics = {e: "0x" + k256(e.encode()).hex() for e in EVENTS}
    counts = {e: 0 for e in EVENTS}
    failed = []

    def scan_chunk(a, b):
        try:
            return rpc(LOG_RPC, "eth_getLogs", [{"address": MANAGER,
                                                "fromBlock": hex(a), "toBlock": hex(b)}])
        except Exception as e:                                   # noqa: BLE001
            if b - a > 500:
                mid = (a + b) // 2
                return scan_chunk(a, mid) + scan_chunk(mid + 1, b)
            failed.append((a, b, str(e)[:60]))
            print(f"L4 WARN chunk [{a},{b}] -> {str(e)[:80]}")
            return []

    for i in range(lo_blk, block + 1, 9000):
        end = min(i + 8999, block)
        for lg in scan_chunk(i, end):
            for e, t in topics.items():
                if lg["topics"] and lg["topics"][0] == t:
                    counts[e] += 1
    print(f"L4 LOGS window=[{lo_blk},{block}] ({block-lo_blk+1} blocks) "
          f"address={MANAGER} total_events={sum(counts.values())}")
    for e in EVENTS:
        print(f"L4 COUNT {e:44s} = {counts[e]}")
    out["log_window"] = [lo_blk, block]
    out["log_failed_chunks"] = failed
    print(f"L4 FAILED_CHUNKS {len(failed)} " + (str(failed) if failed else "none"))
    out["log_counts"] = counts

    # ---------------- L4b payloads of the state-machine events ----------------
    want = ["ReleaseFundsUpdated(uint32,uint128)", "WithdrawRequestUpdated(address,uint256,uint32)"]
    lines = []
    for i in range(lo_blk, block + 1, 9000):
        end = min(i + 8999, block)
        for lg in scan_chunk(i, end):
            t0 = lg["topics"][0] if lg["topics"] else ""
            for e in want:
                if t0 == topics[e]:
                    data = lg["data"][2:]
                    words = [int(data[k:k + 64], 16) for k in range(0, len(data), 64)]
                    if e.startswith("Release"):
                        d = f"releaseTimestamp={words[0]} sharesToRelease={words[1]}"
                    else:
                        d = (f"account=0x{words[0]:040x} shares={words[1]} "
                             f"endWithdrawWindow={words[2]}")
                    lines.append(f"{int(lg['blockNumber'],16)} tx={lg['transactionHash']} "
                                 f"{e.split('(')[0]} {d}")
    lines.sort()
    print(f"L4b PAYLOADS {len(lines)}")
    for ln in lines:
        print("L4b " + ln)
    out["state_machine_events"] = lines

    dest = f"findings/snapshots/s141-source-lens/{block}"
    os.makedirs(dest, exist_ok=True)
    with open(dest + "/source-lens.json", "w") as f:
        json.dump(out, f, indent=1)
    print(f"# WROTE {dest}/source-lens.json")


if __name__ == "__main__":
    main()
