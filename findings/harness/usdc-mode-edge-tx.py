#!/usr/bin/env python3
"""s124: at the USDC payability recovery edge, which transaction moved the position, and where did
the assets go?

usdc-wall-flip-bisect.py dates the edge on BLOCK NUMBER.  This probe answers the two questions a
block number cannot:

  1. which tx in the edge block targets the AM vault / treasury / Morpho (selector, sender, nonce), and
  2. the vault's Morpho claim on market A and market B across `block-1 -> block`, plus every USDC
     Transfer and every Morpho Supply/Withdraw log in the tx receipt, so "assets left B and arrived in
     A" is checked against the token movements rather than against a share*price estimate.

Event topics are computed locally by name (never hand-typed): Supply(bytes32,address,address,uint256,
uint256) and Withdraw(bytes32,address,address,address,uint256,uint256).

Read-only: eth_call / eth_getTransactionReceipt only.  No transaction, no fork, no gate op.
usage: RPC=https://eth.drpc.org python3 findings/harness/usdc-mode-edge-tx.py <block> [block ...]
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)

sel, call, as_int, addr_word, words = nav.sel, nav.call, nav.as_int, nav.addr_word, nav.words
nav.RPC = os.environ.get("RPC", "https://eth.drpc.org")

VAULT = "0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2"
TREASURY = "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
MORPHO = "0xbbbbbbbbbb9cc5e90e3b3af64bdaf62c37eeffcb"
MARKET_A = "0x3a85e619751152991742810df6ec69ce473daef99e28a64ab2340d7b7ccfee49"
MARKET_B = "0x64d65c9a2d91c36d56fbc42d69e979335320169b3df63bf92789e2c8883fcc64"
WATCH = {VAULT.lower(): "VAULT", TREASURY.lower(): "TREASURY", MORPHO.lower(): "MORPHO"}

TOPICS = {
    "0x" + nav.keccak256(b"Transfer(address,address,uint256)").hex(): "USDC Transfer",
    "0x" + nav.keccak256(b"Supply(bytes32,address,address,uint256,uint256)").hex(): "Morpho Supply",
    "0x" + nav.keccak256(b"Withdraw(bytes32,address,address,address,uint256,uint256)").hex(): "Morpho Withdraw",
}


def pos(mid, block):
    m = words(call(MORPHO, sel("market(bytes32)") + mid[2:], block))
    tsa, tss = int(m[0], 16), int(m[1], 16)
    p = words(call(MORPHO, sel("position(bytes32,address)") + mid[2:] + addr_word(VAULT), block))
    ps = int(p[0], 16)
    return ps, (ps * tsa // tss if tss else 0), tsa, tss


def dump_logs(txhash):
    rc = nav.rpc("eth_getTransactionReceipt", [txhash])
    logs = rc.get("logs", [])
    print(f"    receipt status={rc.get('status')} logs={len(logs)} gasUsed={int(rc.get('gasUsed', '0x0'), 16):,}")
    for i, lg in enumerate(logs):
        t0 = lg["topics"][0] if lg["topics"] else "0x"
        name = TOPICS.get(t0, "?")
        d = lg["data"][2:]
        note = ""
        if name == "USDC Transfer" and len(lg["topics"]) == 3 and len(d) >= 64:
            note = (f"{'0x' + lg['topics'][1][-40:]} -> {'0x' + lg['topics'][2][-40:]} "
                    f"value={int(d[:64], 16):,}")
        elif name.startswith("Morpho") and len(lg["topics"]) >= 3:
            w = [d[j:j + 64] for j in range(0, len(d) - len(d) % 64, 64)]
            vals = " ".join(str(int(x or "0", 16)) for x in w)
            ob = "0x" + lg["topics"][3][-40:] if len(lg["topics"]) > 3 else "?"
            note = f"market=0x{lg['topics'][1][2:]} onBehalf={ob} [{vals}]"
        print(f"    LOG[{i}] {lg['address']} t0={t0[:10]}.. {name} {note}")


def probe(block):
    blk = nav.rpc("eth_getBlockByNumber", [hex(block), True])
    hits = []
    for tx in blk.get("transactions", []):
        to = (tx.get("to") or "").lower()
        if to in WATCH:
            data = tx.get("input") or "0x"
            hits.append((WATCH[to], tx.get("hash"), tx.get("from"), int(tx.get("nonce", "0x0"), 16),
                         data[:10], (len(data) - 2) // 2))
    print(f"=== block {block:,} ts={int(blk['timestamp'], 16)} txs={len(blk['transactions'])} hits={len(hits)}")
    for (tag, h, frm, nonce, selector, nbytes) in hits:
        print(f"    {tag:8s} {h} from={frm} nonce={nonce} sel={selector} bytes={nbytes}")
    for name, mid in (("A", MARKET_A), ("B", MARKET_B)):
        s1, a1, tsa1, tss1 = pos(mid, block - 1)
        s0, a0, tsa0, tss0 = pos(mid, block)
        print(f"    market{name} shares {s1:,} -> {s0:,} (d={s0 - s1:+,})  assets {a1:,} -> {a0:,} (d={a0 - a1:+,})"
              f"  tsa {tsa1:,} -> {tsa0:,} (d={tsa0 - tsa1:+,}) tss {tss1:,} -> {tss0:,}")
    i1 = as_int(call(USDC, sel("balanceOf(address)") + addr_word(VAULT), block - 1))
    i0 = as_int(call(USDC, sel("balanceOf(address)") + addr_word(VAULT), block))
    print(f"    vault USDC idle {i1:,} -> {i0:,} (d={i0 - i1:+,})")
    for (tag, h, *_rest) in hits:
        if tag == "VAULT":
            dump_logs(h)


def main():
    pins = [int(a) for a in sys.argv[1:]]
    print(f"# usdc-mode-edge-tx rpc={nav.RPC} vault={VAULT}")
    for b in pins:
        probe(b)


if __name__ == "__main__":
    main()
