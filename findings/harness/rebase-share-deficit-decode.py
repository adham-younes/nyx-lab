#!/usr/bin/env python3
"""Attribute the TokenRebased share invariant deficit to concrete mint/burn legs in the same tx.

postTotalShares - preTotalShares - sharesMintedAsFees is not zero at every report; this harness
finds the writer by decoding the report transaction's own logs (SharesBurnt / WithdrawalsFinalized /
TransferShares legs) instead of assuming one.

Read-only: eth_getLogs + eth_getTransactionReceipt only. No transaction, no fork.

    RPC=https://eth.drpc.org python3 findings/harness/rebase-share-deficit-decode.py one [block]
    RPC=https://eth.drpc.org python3 findings/harness/rebase-share-deficit-decode.py scan [lo] [hi] [chunk]
"""
import json
import os
import sys
import urllib.request

from Crypto.Hash import keccak

RPC = os.environ.get("RPC", "https://eth.drpc.org")
LOG_RPC = os.environ.get("LOG_RPC", RPC)  # drpc caps eth_getLogs ranges; mevblocker does 9k
LIDO = "0xae7ab96520de3a18e5e111b5eaab095312d7fe84"
QUEUE = "0x889edc2edab5f40e902b864ad4d7ade8e412f9b1"
ZERO = "0x" + "0" * 40

SIGS = [
    "TokenRebased(uint256,uint256,uint256,uint256,uint256,uint256,uint256)",
    "Transfer(address,address,uint256)",
    "TransferShares(address,address,uint256)",
    "SharesBurnt(address,uint256,uint256,uint256)",
    "WithdrawalsFinalized(uint256,uint256,uint256,uint256,uint256)",
    "ETHDistributed(uint256,uint256,uint256,bytes32)",
    "Submitted(address,uint256,address)",
]


def topic0(sig):
    h = keccak.new(digest_bits=256)
    h.update(sig.encode())
    return "0x" + h.hexdigest()


TOPIC = {topic0(s): s.split("(")[0] for s in SIGS}
REBASED = topic0(SIGS[0])


def rpc(method, params, url=None):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(
        url or RPC, data=body,
        headers={"Content-Type": "application/json", "User-Agent": "nyx-readonly/1.0"},
    )
    out = json.load(urllib.request.urlopen(req, timeout=45))
    if "error" in out:
        raise SystemExit("FAIL rpc %s: %s" % (method, out["error"]))
    return out["result"]


def words(hexdata):
    h = hexdata[2:] if hexdata.startswith("0x") else hexdata
    return [int(h[i : i + 64], 16) for i in range(0, len(h), 64)] if h else []


def addr(t):
    return "0x" + t[-40:]


def get_logs(lo, hi):
    return rpc("eth_getLogs", [{"fromBlock": hex(lo), "toBlock": hex(hi), "address": LIDO,
                                "topics": [REBASED]}], url=LOG_RPC)


def find_reports(lo, hi, chunk):
    found = []
    for start in range(lo, hi + 1, chunk):
        found += get_logs(start, min(hi, start + chunk - 1))
    return found


def decode_report(log):
    w = words(log["data"])
    if len(w) != 6:
        raise SystemExit("FAIL: TokenRebased data has %d words, expected 6" % len(w))
    return {"ts": int(log["topics"][1], 16), "block": int(log["blockNumber"], 16),
            "tx": log["transactionHash"], "timeElapsed": w[0], "preShares": w[1], "preEther": w[2],
            "postShares": w[3], "postEther": w[4], "fees": w[5]}


def attribute(txh):
    """(sharesBurned, sharesToBurnFromQueue, minted, legs) for one report tx."""
    rc = rpc("eth_getTransactionReceipt", [txh])
    burned = minted = queue_burn = 0
    legs = []
    for lg in rc["logs"]:
        name = TOPIC.get(lg["topics"][0], lg["topics"][0][:10])
        w = words(lg["data"])
        if name == "SharesBurnt" and lg["address"].lower() == LIDO:
            burned += w[2]
            legs.append("SharesBurnt(%s, shares=%d)" % (addr(lg["topics"][1]), w[2]))
        elif name == "WithdrawalsFinalized" and lg["address"].lower() == QUEUE:
            queue_burn += w[1]
            legs.append("WithdrawalsFinalized(%d..%d, ethLocked=%d, sharesToBurn=%d)"
                        % (int(lg["topics"][1], 16), int(lg["topics"][2], 16), w[0], w[1]))
        elif name == "TransferShares" and lg["address"].lower() == LIDO and w:
            frm, to = addr(lg["topics"][1]), addr(lg["topics"][2])
            if frm == ZERO:
                minted += w[0]
                legs.append("mint %d -> %s" % (w[0], to))
            if to == ZERO:
                burned += w[0]
                legs.append("burn %d <- %s" % (w[0], frm))
    return burned, queue_burn, minted, legs


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "one"
    if mode == "one":
        block = int(sys.argv[2]) if len(sys.argv) > 2 else 26743087
        logs = get_logs(block, block)
        if len(logs) != 1:
            raise SystemExit("FAIL: expected 1 TokenRebased in %d, got %d (rule 117)" % (block, len(logs)))
        r = decode_report(logs[0])
        deficit = r["postShares"] - r["preShares"] - r["fees"]
        burned, queue_burn, minted, legs = attribute(r["tx"])
        print("# rpc=%s block=%d tx=%s" % (RPC, r["block"], r["tx"]))
        for k in ("ts", "timeElapsed", "preShares", "preEther", "postShares", "postEther", "fees"):
            print("  %-12s %d" % (k, r[k]))
        print("  deficit post-(pre+fees) = %d" % deficit)
        print("  SharesBurnt total       = %d" % burned)
        print("  queue sharesToBurn      = %d" % queue_burn)
        print("  minted                  = %d" % minted)
        print("  pre+fees-burned-post    = %d  (0 = invariant closes)"
              % (r["preShares"] + r["fees"] - burned - r["postShares"]))
        for l in legs:
            print("   - " + l)
        ok = deficit != 0 and burned + deficit == 0
        print("VERDICT %s" % ("EXPLAINED" if ok else ("ZERO_DEFICIT" if deficit == 0 else "UNEXPLAINED")))
        return

    lo = int(sys.argv[2]) if len(sys.argv) > 2 else 26700000
    hi = int(sys.argv[3]) if len(sys.argv) > 3 else int(rpc("eth_blockNumber", []), 16)
    chunk = int(sys.argv[4]) if len(sys.argv) > 4 else 10000
    logs = find_reports(lo, hi, chunk)
    print("# rpc=%s range [%d,%d] chunk=%d reports=%d" % (RPC, lo, hi, chunk, len(logs)))
    print("  block     ts          deficit                     burned                     queue_burn                 closes")
    ok = bad = flat = 0
    for lg in logs:
        r = decode_report(lg)
        deficit = r["postShares"] - r["preShares"] - r["fees"]
        burned, qb, _minted, _legs = attribute(r["tx"])
        closes = r["preShares"] + r["fees"] - burned - r["postShares"]
        if deficit == 0:
            flat += 1
            tag = "ZERO_DEFICIT"
        elif closes == 0:
            ok += 1
            tag = "CLOSES"
        else:
            bad += 1
            tag = "OPEN"
        print("  %-9d %-11d %-27d %-26d %-26d %-26d %s"
              % (r["block"], r["ts"], deficit, burned, qb, closes, tag))
    print("# SUMMARY reports=%d zero_deficit=%d closes_with_SharesBurnt=%d open=%d"
          % (len(logs), flat, ok, bad))
    print("VERDICT %s" % ("FAMILY_EXPLAINED" if bad == 0 else "COUNTEREXAMPLES_PRESENT"))


if __name__ == "__main__":
    main()
