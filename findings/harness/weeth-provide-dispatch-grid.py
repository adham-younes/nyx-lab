#!/usr/bin/env python3
"""S34: weETH generic provideLiquidity(poolAsset,inputAsset,...) - deployed dispatcher grid.

Read-only: eth_call only (no transaction, no fork, no gate op). The question this closes:
can any (poolAsset, inputAsset) pair reach the mint without a matching asset pull (free mint),
or fall through the if-chain into the wrong branch? The deployed source (Sourcify,
AmmPoolsServiceWeEth.sol) ends the chain with
    revert IporErrors.UnsupportedAssetPair(IporErrors.ASSET_NOT_SUPPORTED, poolAsset, inputAsset)
so the answer should be "no"; this probe proves the deployed bytecode behaves that way.

Discriminator used throughout:
  * revert at the token pull          -> the branch pulls, mint is downstream (no free mint)
  * revert UnsupportedAssetPair        -> pair not in the chain (no fallthrough)
  * success + ipTokenAmount > 0        -> positive control (ETH branch, value attached)

usage: python3 weeth-provide-dispatch-grid.py [block]
"""
import importlib.util
import os
import sys
import urllib.request

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel, keccak256 = nav.sel, nav.keccak256

RPC = os.environ.get("RPC", "https://ethereum-rpc.publicnode.com")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
WEETH = "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee"
EETH = "0x35fA164735182de50811E8e2E824cFb9B6118ac2"
STETH = "0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84"
WETH = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
DAI = "0x6B175474E89094C44Da98b954EedeAC495271d0F"
ETH = "0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE"
ZERO = "0x0000000000000000000000000000000000000000"
BENEFICIARY = "0x00000000000000000000000000000000000BEEF01"
FRESH = "0x00000000000000000000000000000000deadbeef"
WHALE = "0x28C6c06298d514Db089934071355E5743bf21d60"  # funded EOA, sender only (eth_call, nothing moves)


def rpc(method, params):
    req = urllib.request.Request(
        RPC,
        data=__import__("json").dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
        headers={"content-type": "application/json"},
    )
    return __import__("json").load(urllib.request.urlopen(req, timeout=30))


def call(to, data, frm, value=0, block="latest"):
    tx = {"to": to, "data": data, "from": frm}
    if value:
        tx["value"] = hex(value)
    return rpc("eth_call", [tx, block])


ERRORS = {
    sel("WrongAmount(string,uint256)"): "WrongAmount",
    sel("UnsupportedAssetPair(string,address,address)"): "UnsupportedAssetPair",
    sel("Error(string)"): "Error",
}


def _str_at(body, off):
    n = int.from_bytes(body[off:off + 32], "big")
    return body[off + 32:off + 32 + n].decode(errors="replace")


def decode(hexdata):
    if not hexdata or hexdata == "0x":
        return "empty revert (no data)"
    b = bytes.fromhex(hexdata[2:])
    s = "0x" + b[:4].hex()
    body = b[4:]
    name = ERRORS.get(s)
    if name == "UnsupportedAssetPair":
        off = int.from_bytes(body[0:32], "big")
        pool = "0x" + body[32:64][12:].hex()
        inp = "0x" + body[64:96][12:].hex()
        return f"UnsupportedAssetPair({_str_at(body, off)}, poolAsset={pool}, inputAsset={inp})"
    if name == "WrongAmount":
        off = int.from_bytes(body[0:32], "big")
        val = int.from_bytes(body[32:64], "big")
        return f"WrongAmount({_str_at(body, off)}, {val})"
    if name == "Error":
        return f"Error({_str_at(body, int.from_bytes(body[0:32], 'big'))})"
    try:
        txt = b.decode()
        if txt.isprintable():
            return repr(txt)
    except Exception:
        pass
    return "raw " + hexdata[:74]


def enc(*parts):
    out = ""
    for kind, v in parts:
        if kind == "a":
            out += v[2:].rjust(64, "0")
        else:
            out += format(v, "x").rjust(64, "0")
    return out


def provide(pool_asset, input_asset, amount, frm, value=0, block="latest"):
    data = sel("provideLiquidity(address,address,address,uint256)") + enc(
        ("a", pool_asset), ("a", input_asset), ("a", BENEFICIARY), ("u", amount))
    r = call(ROUTER, data, frm, value=value, block=block)
    if "result" in r:
        return ("OK", int(r["result"], 16) if r["result"] != "0x" else 0)
    return ("REVERT", decode(r.get("error", {}).get("data", "0x")))


CASES = [
    # label, poolAsset, inputAsset, amount, from, value
    ("zero amount (chain-entry guard)", WEETH, WEETH, 0, FRESH, 0),
    ("weETH -> weETH (pull from caller)", WEETH, WEETH, 10**18, FRESH, 0),
    ("eETH -> weETH (pull from caller)", WEETH, EETH, 10**18, FRESH, 0),
    ("WETH -> ETH -> eETH -> weETH (pull WETH)", WEETH, WETH, 10**17, FRESH, 0),
    ("ETH -> eETH -> weETH (positive control)", WEETH, ETH, 10**17, WHALE, 10**17),
    ("ETH branch, msg.value != amount", WEETH, ETH, 10**17, WHALE, 1),
    ("USDC as inputAsset", WEETH, USDC, 10**6, FRESH, 0),
    ("DAI as inputAsset", WEETH, DAI, 10**18, FRESH, 0),
    ("stETH as poolAsset", STETH, WEETH, 10**18, FRESH, 0),
    ("zero poolAsset", ZERO, WEETH, 10**18, FRESH, 0),
    ("ETH as poolAsset", ETH, ETH, 10**17, WHALE, 10**17),
]


def main():
    block = sys.argv[1] if len(sys.argv) > 1 else rpc("eth_blockNumber", [])["result"]
    print(f"RPC={RPC} block={int(block, 16)} ({block})")
    rate_data = sel("getIpTokenExchangeRate(address)") + enc(("a", WEETH))
    r = call(ROUTER, rate_data, FRESH, block=block)
    rate = int(r["result"], 16) if "result" in r else None
    print(f"getIpTokenExchangeRate(weETH) = {rate}")
    print(f"{'case':46s} {'outcome':9s} detail")
    for label, pa, ia, amt, frm, val in CASES:
        kind, detail = provide(pa, ia, amt, frm, value=val, block=block)
        extra = ""
        if kind == "OK" and isinstance(detail, int):
            extra = f"ipweETH minted = {detail}"
            if rate and detail:
                implied_weEth = detail * rate // 10**18
                extra += f" | implied weETH in = {implied_weEth}"
        else:
            extra = str(detail)
        print(f"{label:46s} {kind:9s} {extra}")
    print("\nNOTE: eth_call only; no state change, nothing broadcast. value= is simulated sender spend.")


if __name__ == "__main__":
    main()
