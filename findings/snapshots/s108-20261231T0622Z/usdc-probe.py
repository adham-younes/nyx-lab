import importlib.util, os, sys
_s = importlib.util.spec_from_file_location("nav", "findings/harness/pools-am-nav-probe.py")
nav = importlib.util.module_from_spec(_s); _s.loader.exec_module(nav)
sel, call, as_int, word, addr_word = nav.sel, nav.call, nav.as_int, nav.word, nav.addr_word
nav.RPC = os.environ.get("RPC", "https://eth.drpc.org")
USDC="0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"; AM="0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2"; TR="0x137000352B4ed784e8fa8815d225c713AB2e7Dc9"
WD = sel("withdraw(uint256,address,address)")
def safe(fn, *a):
    try: return fn(*a)
    except Exception as e: return f"REVERT({str(e)[:60]})"
def bal(a,b): return as_int(call(USDC, sel("balanceOf(address)")+addr_word(a), b))
def tryw(amt,b):
    data = WD+word(amt)+addr_word(TR)+addr_word(TR)
    try:
        nav.rpc("eth_call",[{"from":TR,"to":AM,"data":data},hex(b)]); return "OK"
    except RuntimeError as e:
        s=str(e); return (s[s.find("message"):][:95] if "message" in s else s[:95])
for b in [int(x) for x in sys.argv[1:]]:
    mw = as_int(call(AM, sel("maxWithdraw(address)")+addr_word(TR), b))
    print(f"pin {b}")
    print(f"  USDC.balanceOf(AM)       = {bal(AM,b)}")
    print(f"  USDC.balanceOf(treasury) = {bal(TR,b)}")
    print(f"  AM.maxWithdraw(tr)       = {mw}  AM.totalAssets = {as_int(call(AM, sel('totalAssets()'), b))}")
    lp = safe(lambda: call(TR, sel("getLiquidityPool()"), b))
    print(f"  treasury.getLiquidityPool() = {lp}")
    if isinstance(lp,str) and lp.startswith("0x") and len(lp)>=42:
        lpa = "0x"+lp[-40:]
        print(f"  USDC.balanceOf(liquidityPool {lpa}) = {safe(lambda: bal(lpa,b))}")
    print(f"  withdraw(30,000e6) -> {tryw(30000000000,b)}")
    print(f"  withdraw(mw)       -> {tryw(mw,b)}")
    print(f"  withdraw(mw-1)     -> {tryw(mw-1,b)}")
