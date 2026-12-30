#!/usr/bin/env python3
"""S102 / s75: does the 47-source PlasmaVault source explain `withdraw > maxWithdraw`?

M-367 / M-370 measured that the USDC and USDT AM vaults accept `withdraw` slightly ABOVE their
own `maxWithdraw` (slack +253,751 / +488,584 wei) and left the mechanism UNKNOWN ("share
rounding direction vs an explicit tolerance").

The verified source (Sourcify exact_match 5453398, 47 sources) says:

  public  maxWithdraw(owner) = floor(bal * (TA_pub + 1) / (TS + 10**off))     [OZ 5.x, Floor]
  withdraw(assets) { _realizeManagementFee(); ... super.withdraw(...) }
  _realizeManagementFee() mints fs = floor(F * (TS + 10**off) / (TA_pub + 1)) shares and
      zeroes the unrealized fee (lastUpdateTimestamp = now)
  super.withdraw -> maxWithdraw(owner) again, but now with TA = TA_pub + F (fee realized)

So the predicted ceiling is
  gross = TA_pub + F
  fs    = floor(F * (TS + 10**off) / (TA_pub + 1))
  ceil  = floor(bal * (gross + 1) / (TS + fs + 10**off))
and the public getter UNDERSTATES it by ceil - maxWithdraw.  This probe computes that prediction
from chain reads and compares it with a bisected TRUE ceiling at the same block.

Falsifiable: if predicted_first_bad != measured_first_bad the model is wrong and the slack stays
an open question (do not claim the mechanism).

Read-only: eth_call only.  No transaction, no fork, no gate.
usage: python3 withdraw-ceiling-static-model.py <POOL> <block>        # bisect vs simple model
       python3 withdraw-ceiling-static-model.py model <POOL> <block>  # trace-based wei-exact model
"""
import importlib.util
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_").replace(".py", ""),
                                                  os.path.join(_here, name))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


nav = _load("pools-am-nav-probe.py")
sel, call, as_int, word, addr_word = nav.sel, nav.call, nav.as_int, nav.word, nav.addr_word
RPC = os.environ.get("RPC", "https://eth.drpc.org")
nav.RPC = RPC

VAULTS = {
    "USDC": ("0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2",
             "0x137000352B4ed784e8fa8815d225c713AB2e7Dc9",
             "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"),
    "USDT": ("0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e",
             "0x28BC58e600eF718B9E97d294098abecb8c96b687",
             "0xdAC17F958D2ee523a2206206994597C13D831ec7"),
}

# ERC-7201 slots, PlasmaVaultStorageLib (47-source build, Sourcify 5453398)
PERF_SLOT = "0x9399757a27831a6cfb6cf4cd5c97a908a2f8f41e95a5952fbf83a04e05288400"
MGMT_SLOT = "0x239dd7e43331d2af55e2a25a6908f3bcec2957025f1459db97dcdc37c0003f00"


def trace_withdraw(vault, treasury, amount, block):
    data = sel("withdraw(uint256,address,address)") + word(amount) + addr_word(treasury) \
        + addr_word(treasury)
    return nav.rpc("debug_traceCall", [{"to": vault, "from": treasury, "data": data},
                                       hex(block), {"tracer": "callTracer"}])


def frames(node, acc=None):
    acc = acc if acc is not None else []
    acc.append(node)
    for c in node.get("calls") or []:
        frames(c, acc)
    return acc


def fee_pct(hexword):
    """PerformanceFeeData/ManagementFeeData: address in the low 20 bytes, uint16 just above."""
    return int(hexword[2:][20:24], 16)


def model_mode(name, block):
    """Reconstruct the ERC-4626 check from source + trace, wei-exact."""
    vault, treasury, token = VAULTS[name]
    ta_pub = read(vault, "totalAssets()", block)
    fee_unreal = read(vault, "getUnrealizedManagementFee()", block)
    ts = read(vault, "totalSupply()", block)
    bal = read(vault, "balanceOf(address)", block, treasury)
    mw = read(vault, "maxWithdraw(address)", block, treasury)
    idle0 = read(token, "balanceOf(address)", block, vault)
    off = read(vault, "decimals()", block) - read(token, "decimals()", block)
    perf = fee_pct(nav.rpc("eth_getStorageAt", [vault, PERF_SLOT, hex(block)]))
    gross = ta_pub + fee_unreal

    lo, hi = (mw if withdraw_ok(vault, treasury, mw, block) else 0), 4 * mw
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if withdraw_ok(vault, treasury, mid, block):
            lo = mid
        else:
            hi = mid
    ceiling = lo
    print(f"  bisected ceiling={ceiling} (slack {ceiling - mw}), first_bad={hi}")
    tr = trace_withdraw(vault, treasury, hi, block)
    out = tr.get("output") or ""
    if out[:10] != "0xfe9cceec":
        print(f"  withdraw(ceiling+1) did not hit ERC4626ExceededMaxWithdraw: err={tr.get('error')} "
              f"out={out[:74]}")
        return
    args = [int(out[10 + i * 64:10 + (i + 1) * 64], 16) for i in range(3)]
    m_in = args[2]

    fr = frames(tr)
    bal_fuse_wad = None
    price = price_dec = None
    idle_after = None
    market_id = None
    for n in fr:
        sel_in = (n.get("input") or "")[:10]
        o = n.get("output") or ""
        if sel_in == "0x722713f7" and len(o) == 66 and int(n.get("gasUsed", "0x0"), 16) > 20000:
            bal_fuse_wad = int(o, 16)
        if sel_in == "0x70a08231" and len(o) == 66:
            idle_after = int(o, 16)
        if sel_in == "0x454dab23" and len(o) == 66:
            market_id = int(o, 16)
        if len(o) == 130 and sel_in not in ("0x70a08231",):
            w1, w2 = int(o[2:66], 16), int(o[66:130], 16)
            if 0 < w2 <= 36 and w1 > 10 ** 15:
                price, price_dec = w1, w2
    if bal_fuse_wad is None or price is None:
        print(f"  trace parse incomplete: wad={bal_fuse_wad} price={price}")
        return
    fresh_after = (bal_fuse_wad * 10 ** price_dec // price) // 10 ** (18 - (read(vault, "decimals()", block) - off))

    if market_id is None:
        print("  market id not found in trace")
        return
    stored_market = read(vault, "totalAssetsInMarket(uint256)", block, market_id)
    delta = (idle_after - idle0) + (fresh_after - stored_market)
    ta_in = gross + delta
    # _realizeManagementFee() calls updateManagementFeeData() (zeroes the unrealized fee)
    # BEFORE convertToShares(F), so the shares are priced on the post-realization NAV (gross).
    fs_mgmt = fee_unreal * (ts + 10 ** off) // (gross + 1)
    fee_perf = (ta_in - gross) * perf // 10000 if ta_in > gross else 0
    fs_perf = fee_perf * (ts + fs_mgmt + 10 ** off) // (ta_in + 1)
    m_pred = bal * (ta_in + 1) // (ts + fs_mgmt + fs_perf + 10 ** off)
    print(f"  maxWithdraw={mw} inside={m_in} slack={m_in - mw}")
    print(f"  idle {idle0} -> {idle_after}; fresh market {fresh_after} vs stored {stored_market} "
          f"(delta {fresh_after - stored_market})")
    print(f"  price={price} pdec={price_dec} off={off} perf_fee={perf} fs_mgmt={fs_mgmt} "
          f"fee_perf={fee_perf} fs_perf={fs_perf}")
    print(f"  TA_in={ta_in} (gross {gross}, delta {ta_in - gross})")
    print(f"  predicted inside maxWithdraw={m_pred}  residual={m_pred - m_in}")


def read(addr, signature, block, arg=None):
    if arg is None:
        data = sel(signature)
    elif isinstance(arg, str):
        data = sel(signature) + addr_word(arg)
    else:
        data = sel(signature) + word(arg)
    return as_int(call(addr, data, block))


def withdraw_ok(vault, treasury, amount, block):
    try:
        nav.rpc("eth_call", [{"to": vault, "from": treasury,
                              "data": sel("withdraw(uint256,address,address)") + word(amount)
                                      + addr_word(treasury) + addr_word(treasury)}, hex(block)])
        return True
    except RuntimeError:
        return False


def model(ta_pub, fee_unrealized, ts, bal, off):
    gross = ta_pub + fee_unrealized
    # post-realization NAV: updateManagementFeeData() zeroes the fee before convertToShares(F)
    fs = fee_unrealized * (ts + 10 ** off) // (gross + 1)
    ceil_inside = bal * (gross + 1) // (ts + fs + 10 ** off)
    ceil_public = bal * (ta_pub + 1) // (ts + 10 ** off)
    return gross, fs, ceil_public, ceil_inside


def main():
    name, block = sys.argv[1], int(sys.argv[2])
    vault, treasury, token = VAULTS[name]
    print(f"# withdraw-ceiling-static-model pool={name} vault={vault} treasury={treasury} "
          f"block={block} rpc={RPC}")

    ta_pub = read(vault, "totalAssets()", block)
    fee = read(vault, "getUnrealizedManagementFee()", block)
    ts = read(vault, "totalSupply()", block)
    bal = read(vault, "balanceOf(address)", block, treasury)
    dec_v = read(vault, "decimals()", block)
    dec_t = read(token, "decimals()", block)
    off = dec_v - dec_t
    mw = read(vault, "maxWithdraw(address)", block, treasury)
    cta = read(vault, "convertToAssets(uint256)", block, bal)

    gross, fs, ceil_public, ceil_inside = model(ta_pub, fee, ts, bal, off)
    print(f"  TA_pub={ta_pub}  F_unrealized={fee}  gross={gross}  TS={ts}  bal(treasury)={bal}")
    print(f"  decimals vault={dec_v} token={dec_t} offset={off}  fee_shares_fs={fs}")
    print(f"  maxWithdraw={mw}  convertToAssets(bal)={cta}  "
          f"identity maxWithdraw==convertToAssets: {mw == cta}")
    print(f"  model_public_ceiling={ceil_public} (== maxWithdraw: {ceil_public == mw})")
    print(f"  model_inside_ceiling={ceil_inside}  model_slack={ceil_inside - mw}")

    hi = 4 * mw
    if withdraw_ok(vault, treasury, hi, block):
        print("  ceiling > 4*maxWithdraw - not bounded in range")
        return
    lo = mw if withdraw_ok(vault, treasury, mw, block) else 0
    steps = 0
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if withdraw_ok(vault, treasury, mid, block):
            lo = mid
        else:
            hi = mid
        steps += 1
    print(f"  measured_ceiling={lo}  measured_first_bad={hi}  measured_slack={lo - mw}  steps={steps}")
    print(f"  RESIDUAL measured_ceiling - model_inside_ceiling = {lo - ceil_inside}")
    print(f"  VERDICT model_reproduces={lo == ceil_inside}  "
          f"first_bad_matches={hi == ceil_inside + 1}")


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "model":
        model_mode(sys.argv[2], int(sys.argv[3]))
    else:
        main()
