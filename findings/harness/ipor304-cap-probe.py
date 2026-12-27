#!/usr/bin/env python3
"""S21 / M-055: where does IPOR_304 come from, and what is the real ceiling?

Read-only: eth_getStorageAt + eth_call only (no transaction, no fork).

The deployed AmmPoolsService._provideLiquidity passes
    cfgMaxLiquidityPoolBalance = uint256(ammPoolsParamsCfg.maxLiquidityPoolBalance) * 1e18
to AmmStorage.addLiquidityInternal, which requires
    _balances.liquidityPool + wadAssetAmount <= cfgMaxLiquidityPoolBalance
(AmmStorage.sol:249-250).  AmmConfigurationManager reads that struct from
StorageLib.getAmmPoolsParamsStorage() -> *the storage of the calling contract*,
i.e. the pools service, not the router.  This probe reads the packed
{uint32 max, uint32 threshold, uint16 ratio} slot on both contracts and
binary-searches the real ceiling at the same pin.

usage: python3 ipor304-cap-probe.py [block]
"""
import json, os, sys, urllib.request

RPC = os.environ.get("RPC", "https://ethereum-rpc.publicnode.com")
ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
POOLS_SERVICE = "0x912AE5D95BD86F4aE6E580a0fA14A124C998f337"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
STORAGE = {"USDC": "0xB3d1c1aB4D30800162da40eb18B3024154924ba5",
           "USDT": "0x364f116352EB95033D73822bA81257B8c1f5B1CE"}
PROVIDE = {"USDC": "0xe8bd543f", "USDT": "0xd800fe8f"}   # (address,uint256)
AMM_POOLS_PARAMS_SLOT = 1_000_008
BENEFICIARY = "0" * 24 + "deadbeef"   # abi-encoded address word (64 hex chars)


def keccak(data: bytes) -> bytes:
    from Crypto.Hash import keccak as _k
    h = _k.new(digest_bits=256)
    h.update(data)
    return h.digest()


def rpc(method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(RPC, body, {"content-type": "application/json"})
    out = json.load(urllib.request.urlopen(req, timeout=60))
    if "error" in out:
        raise RuntimeError(f"{method}: {out['error']}")
    return out["result"]


def params_slot(asset):
    return "0x" + keccak(bytes.fromhex(asset[2:].rjust(64, "0")) + AMM_POOLS_PARAMS_SLOT.to_bytes(32, "big")).hex()


def decode_params(word):
    v = int(word, 16)
    return {"maxLiquidityPoolBalance": v & 0xFFFFFFFF,
            "autoRebalanceThreshold": (v >> 32) & 0xFFFFFFFF,
            "ammTreasuryAndAssetManagementRatio": (v >> 64) & 0xFFFF}


def call(to, data, block, frm="0x00000000000000000000000000000000deadbeef"):
    return rpc("eth_call", [{"from": frm, "to": to, "data": data}, hex(block)])


def reverts(to, data, block):
    """True if the call reverts (any reason), False if it returns."""
    try:
        call(to, data, block)
        return False
    except RuntimeError:
        return True


def err(to, data, block):
    try:
        call(to, data, block)
        return "OK"
    except RuntimeError as e:
        msg = str(e)
        return msg.split("execution reverted")[-1].strip() or msg


def enc_u256(v):
    return v.to_bytes(32, "big").hex()


def main():
    block = int(sys.argv[1], 0) if len(sys.argv) > 1 else int(rpc("eth_blockNumber", []), 16)
    print(f"# pin block {block}  rpc {RPC}")
    out = {"pin": block, "rpc": RPC}

    for name, asset in (("USDC", USDC), ("USDT", USDT)):
        slot = params_slot(asset)
        ps_word = rpc("eth_getStorageAt", [POOLS_SERVICE, slot, hex(block)])
        rt_word = rpc("eth_getStorageAt", [ROUTER, slot, hex(block)])
        ps, rt = decode_params(ps_word), decode_params(rt_word)
        bal = call(STORAGE[name], "0x12065fe0", block)          # getBalance()
        raw = bal[2:] if bal.startswith("0x") else bal           # strip 0x, or words shift by one byte
        words = [int(raw[i:i + 64], 16) for i in range(0, len(raw), 64)]
        lp = words[2]                                            # (collatPF, collatRF, liquidityPool, vault)
        rec = {"pools_service_slot": ps_word, "router_slot": rt_word,
               "pools_service_params": ps, "router_params": rt,
               "getBalance_words": words, "stored_liquidityPool_wad": str(lp),
               "cfgMax_from_pools_service": str(ps["maxLiquidityPoolBalance"] * 10**18),
               "headroom_cfgMax_minus_lp": str(ps["maxLiquidityPoolBalance"] * 10**18 - lp)}

        # binary search: largest wad amount that gets past the ceiling check.
        # A pass falls through to the token transfer and reverts differently,
        # so classify by the error string, not by "did it revert".
        def passes(v):
            e = err(ROUTER, PROVIDE[name] + "0" * 24 + BENEFICIARY + enc_u256(v), block)
            return "IPOR_304" not in e, e

        # M-059: the legacy route reverts empty inside the 249-gas pools-service
        # delegatecall, so the router surfaces OZ Address.functionDelegateCall's
        # wrapper message for EVERY amount.  That is not a ceiling pass.
        _probe = err(ROUTER, PROVIDE[name] + "0" * 24 + BENEFICIARY + enc_u256(1), block)
        if "low-level delegate call failed" in _probe:
            rec["ceiling"] = "INCONCLUSIVE (M-059: route reverts inside pools-service delegatecall)"
            out[name] = rec
            print(f"\n## {name}")
            print(f"  pools-service params {ps}")
            print(f"  router        params {rt}")
            print(f"  stored liquidityPool (wad) {lp}  ({lp/1e18:.12f})")
            print(f"  cfgMax = max*1e18 = {ps['maxLiquidityPoolBalance']*10**18}"
                  f"  (router lens: {rt['maxLiquidityPoolBalance']*10**18} wad)")
            print(f"  measured ceiling (wad) = {rec['ceiling']}")
            print(f"  err at 1 wad           = {_probe[:80]}")
            continue

        lo, hi = 1, 10**24
        _, e_hi = passes(hi)
        if "IPOR_304" not in e_hi:
            rec["ceiling"] = f">= {hi} (no IPOR_304 at 1e24)"
        else:
            ok_lo, e_lo = passes(lo)
            if not ok_lo:
                rec["ceiling"] = f"< 1 (IPOR_304 at 1 wad: {e_lo})"
            else:
                while hi - lo > 1:
                    mid = (lo + hi) // 2
                    ok, _ = passes(mid)
                    lo, hi = (mid, hi) if ok else (lo, mid)
                _, e_lo2 = passes(lo)
                rec["ceiling"] = str(lo)
                rec["ceiling_plus_lp"] = str(lo + lp)
                rec["pass_error_at_ceiling"] = e_lo2
                rec["revert_error_at_ceiling_plus_1"] = err(
                    ROUTER, PROVIDE[name] + "0" * 24 + BENEFICIARY + enc_u256(lo + 1), block)
                rec["ceiling_as_token"] = f"{lo / 1e18:.10f} (wad units)"
        out[name] = rec
        print(f"\n## {name}")
        print(f"  pools-service params {ps}")
        print(f"  router        params {rt}")
        print(f"  stored liquidityPool (wad) {lp}  ({lp/1e18:.12f})")
        print(f"  cfgMax = max*1e18 = {ps['maxLiquidityPoolBalance']*10**18}")
        print(f"  headroom cfgMax-lp = {ps['maxLiquidityPoolBalance']*10**18 - lp}")
        print(f"  measured ceiling (wad) = {rec.get('ceiling')}")
        if "ceiling_plus_lp" in rec:
            print(f"  ceiling + lp           = {rec['ceiling_plus_lp']}")
        print(f"  err at ceiling         = {rec.get('pass_error_at_ceiling')}")
        print(f"  err at ceiling+1       = {rec.get('revert_error_at_ceiling_plus_1')}")

    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                        "snapshots", os.environ.get("OUT", "ipor304-cap.json"))
    json.dump(out, open(path, "w"), indent=1)
    print(f"\n# raw -> {os.path.normpath(path)}")


if __name__ == "__main__":
    main()
