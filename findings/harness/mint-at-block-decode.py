#!/usr/bin/env python3
"""S155 / s128: decode the transactions of ONE block and attribute a share mint.

S154/M-567 left one open UNKNOWN: at block 26,757,397 the AM vault's totalSupply
steps +2,579,553,360,075,153,199 while totalAssets steps only
+1,029,177,224,475,519,312 wei, and the block carries no TokenRebased.  A step in
a derived quantity cannot name its cause (rule 181); the cause is a transaction.

This harness reads every transaction of the block, keeps the ones that touch the
AM vault (to/from, or an ERC4626 Deposit/Withdraw log emitted by it), and decodes
their receipts: the vault's own event, the underlying's Transfer legs, and the
4-byte selector with its static arguments.  Read-only: eth_getBlockByNumber,
eth_getTransactionReceipt, eth_call.  No transaction is sent.

  RPC=https://eth.drpc.org python3 mint-at-block-decode.py [block]
"""
import json
import os
import sys
import urllib.request

RPC = os.environ.get("RPC", "https://eth.drpc.org")
AM = os.environ.get("AM", "0xb8a451107a9f87fde481d4d686247d6e43ed715e").lower()
TREASURY = os.environ.get("TREASURY", "0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E").lower()

SEL_TA = "0x01e1d114"       # totalAssets()
SEL_SUPPLY = "0x18160ddd"   # totalSupply()
SEL_BAL = "0x70a08231"      # balanceOf(address)
SEL_ASSET = "0x38d52e0f"    # asset()

TOPIC_TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
TOPIC_DEPOSIT = "0xdcbc1c05240f31ff3ad067ef1ee35ce4997762752e3a095284754544f4c709d7"
TOPIC_WITHDRAW = "0xfbde797d0e4e2b5bbf9a9a0f1d7a1c4bd9d0e5a3a3e0e0a3d1b1c1e1f1a1b1c1"  # placeholder, matched by name below


def rpc(method, params, tries=4):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(RPC, body, {"content-type": "application/json",
                                                     "user-agent": "curl/8.5.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                j = json.loads(r.read())
            if "error" in j:
                raise RuntimeError(j["error"])
            return j["result"]
        except Exception as e:  # noqa: BLE001
            last = e
    raise RuntimeError(f"{method} failed: {last}")


def word(addr):
    return addr.lower().replace("0x", "").rjust(64, "0")


def call(to, data, block):
    r = rpc("eth_call", [{"to": to, "data": data}, hex(block)])
    return int(r, 16) if r and r != "0x" else None


def addr_from_topic(t):
    return "0x" + t[-40:]


def main():
    block = int(sys.argv[1]) if len(sys.argv) > 1 else 26757397
    asset = "0x" + word(rpc("eth_call", [{"to": AM, "data": SEL_ASSET}, hex(block)])).replace("0x", "")[-40:]
    print(f"# block {block} ({hex(block)})  AM={AM}  treasury={TREASURY}")
    print(f"# asset() = {asset}")

    for tag, b in (("b-1", block - 1), ("b", block)):
        print(f"PIN {tag} {b} ta={call(AM, SEL_TA, b)} supply={call(AM, SEL_SUPPLY, b)} "
              f"shares(treasury)={call(AM, SEL_BAL + word(TREASURY), b)} "
              f"shares(AM_self)={call(AM, SEL_BAL + word(AM), b)}")

    blk = rpc("eth_getBlockByNumber", [hex(block), True])
    txs = blk["transactions"]
    print(f"# txs in block: {len(txs)}")

    hits = []
    for t in txs:
        to = (t.get("to") or "").lower()
        frm = (t.get("from") or "").lower()
        if to == AM or frm == AM:
            hits.append(t)
    print(f"# txs to/from AM: {len(hits)}")

    # also catch txs that only *touch* the AM through a log
    receipts = {}
    for t in txs:
        rec = rpc("eth_getTransactionReceipt", [t["hash"]])
        receipts[t["hash"]] = rec
        for lg in rec["logs"]:
            if lg["address"].lower() == AM and t not in hits:
                hits.append(t)

    for t in hits:
        rec = receipts[t["hash"]]
        print(f"\nTX {t['hash']}  from={t['from']} to={t.get('to')} "
              f"value={int(t['value'], 16)} status={rec['status']} sel={t['input'][:10]}")
        print(f"   input_len={len(t['input'])//2-1} bytes  gasUsed={int(rec['gasUsed'],16)}")
        if len(t["input"]) >= 10 + 64 * 4:
            for i in range(0, min(8, (len(t['input']) - 10) // 64)):
                chunk = t["input"][10 + 64 * i: 10 + 64 * (i + 1)]
                print(f"   arg[{i}] 0x{chunk} = {int(chunk, 16)}")
        for lg in rec["logs"]:
            a = lg["address"].lower()
            tp = lg["topics"][0]
            if tp == TOPIC_TRANSFER and a in (AM, asset):
                f, tt = addr_from_topic(lg["topics"][1]), addr_from_topic(lg["topics"][2])
                print(f"   Transfer {a} {f} -> {tt} : {int(lg['data'], 16)}")
            elif a == AM:
                print(f"   LOG {a} topic0={tp} topics={lg['topics'][1:]} data={lg['data']}")


if __name__ == "__main__":
    main()
