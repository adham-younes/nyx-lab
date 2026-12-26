#!/usr/bin/env python3
"""S37: the only two routed services never read — stakeService / flowService.

The in-scope router `0x16d1..26fd` DELEGATECALLs every service, so code running in
that frame acts with the router's identity (msg.sender of its external calls) and
inherits the router's token allowances. That makes the two power-token services a
privilege surface, not just a governance curiosity:

    router -> stakeService  8 selectors (stake/unstake LP, stake/unstake IPOR, cooldown, redeem)
    router -> flowService   4 selectors (delegate/undelegate, updateIndicators, claimRewards)

Both are vendor-verified on Sourcify but none of the 12 in-scope contracts reading
in S3..S36 ever covered them.  This probe measures, read-only (eth_call only):

  1. the live pointers (getConfiguration + the services' own immutables);
  2. every allowance the router holds over tokens the services pull with
     transferFrom(from != msg.sender) — that is the blast radius if any routed
     frame ever takes an attacker-chosen `from` or `amount`;
  3. routing liveness for all 12 selectors (IPOR_012 = not routed);
  4. whether the accounting contracts (LiquidityMining) refuse a direct EOA call.

usage: python3 stake-flow-privilege-probe.py [block]
"""
import importlib.util
import os

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("nav", os.path.join(_here, "pools-am-nav-probe.py"))
nav = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nav)
sel, rpc, call, addr_word, word = nav.sel, nav.rpc, nav.call, nav.addr_word, nav.word

ROUTER = "0x16d104009964e694761C0bf09d7Be49B7E3C26fd"
CFG = ["ammSwapsLens", "ammPoolsLens", "ammPoolsLensBaseV1", "assetManagementLens", "ammOpenSwapService",
       "ammCloseSwapServiceUsdt", "ammCloseSwapServiceUsdc", "ammCloseSwapServiceDai", "ammCloseSwapLens",
       "ammPoolsService", "ammGovernanceService", "liquidityMiningLens", "powerTokenLens",
       "flowService", "stakeService", "stEth", "weEth", "usdm"]
IPTOKENS = {
    "ipUSDC": "0x7c0e72f431FD69560D951e4C04A4de3657621a88",
    "ipUSDT": "0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6",
    "ipstETH": "0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c",
    "ipweETH": "0xaC5B04988BC71bEE96f8D93040777Db3ef166125",
}

STAKE_SIGS = [
    "stakeLpTokensToLiquidityMining(address,address[],uint256[])",
    "unstakeLpTokensFromLiquidityMining(address,address[],uint256[])",
    "stakeGovernanceTokenToPowerToken(address,uint256)",
    "stakeGovernanceTokenToPowerTokenAndDelegate(address,uint256,address[],uint256[])",
    "unstakeGovernanceTokenFromPowerToken(address,uint256)",
    "pwTokenCooldown(uint256)",
    "pwTokenCancelCooldown()",
    "redeemPwToken(address)",
]
FLOW_SIGS = [
    "delegatePwTokensToLiquidityMining(address[],uint256[])",
    "updateIndicatorsInLiquidityMining(address,address[])",
    "undelegatePwTokensFromLiquidityMining(address[],uint256[])",
    "claimRewardsFromLiquidityMining(address[])",
]


def dec_addr(ret, i):
    return "0x" + ret[2 + 64 * i + 24:2 + 64 * (i + 1)]


def dec_u(ret):
    return int(ret[2:66], 16)


def main():
    block = int(rpc("eth_blockNumber", []), 16)
    block = int(os.environ.get("BLOCK", block))
    print(f"# block={block} ({hex(block)}) router={ROUTER}")

    ret = call(ROUTER, sel("getConfiguration()"), block)
    cfg = {n: dec_addr(ret, i) for i, n in enumerate(CFG)}
    print("# router.getConfiguration()")
    for n in ("flowService", "stakeService"):
        print(f"  {n:12s} {cfg[n]}")
    stake, flow = cfg["stakeService"], cfg["flowService"]

    for name, svc in (("stakeService", stake), ("flowService", flow)):
        ret = call(svc, sel("getConfiguration()"), block)
        lm, pt, gt = dec_addr(ret, 0), dec_addr(ret, 1), dec_addr(ret, 2)
        print(f"# {name}.getConfiguration()  liquidityMining={lm} powerToken={pt} governanceToken={gt}")
        if name == "stakeService":
            LM, PT, GT = lm, pt, gt

    print(f"# governanceToken.allowance(owner -> router)")
    for label, owner in (("liquidityMining", LM), ("powerToken", PT)):
        a = dec_u(call(GT, sel("allowance(address,address)") + addr_word(owner) + addr_word(ROUTER), block))
        bal = dec_u(call(GT, sel("balanceOf(address)") + addr_word(owner), block))
        print(f"  allowance({label} -> router) = {a:#x}   balanceOf({label}) = {bal}")

    print("# in-scope ipToken allowances the router holds (blast radius of a pull)")
    for sym, tok in IPTOKENS.items():
        a = dec_u(call(tok, sel("allowance(address,address)") + addr_word(LM) + addr_word(ROUTER), block))
        bal = dec_u(call(tok, sel("balanceOf(address)") + addr_word(LM), block))
        g = dec_u(call(tok, sel("allowance(address,address)") + addr_word(GT) + addr_word(ROUTER), block))
        print(f"  {sym:7s} allowance(liquidityMining -> router) = {a}   balanceOf(liquidityMining) = {bal}"
              f"   allowance(govToken -> router) = {g}")

    print("# routing liveness, pass 1: 4-byte selector only (inner revert is wrapped by OZ Address)")
    for label, sigs in (("stake", STAKE_SIGS), ("flow", FLOW_SIGS)):
        for sig in sigs:
            data = sel(sig)
            try:
                r = call(ROUTER, data, block)
                print(f"  OK        {label} {sig} -> {r[:74]}")
            except Exception as e:
                msg = str(e)
                if "IPOR_012" in msg:
                    cls = "NOT-ROUTED"
                elif "IPOR_015" in msg:
                    cls = "PAUSED"
                elif "delegate call failed" in msg:
                    cls = "ROUTED-INNER-REVERT"
                else:
                    cls = "OTHER"
                print(f"  {cls:18s} {label} {sig} -> {msg[:110]}")

    print("# routing liveness, pass 2: full calldata, service-level error proves the branch is alive")
    z = "0" * 64
    spot = [
        ("stakeLpTokensToLiquidityMining(addr,[],[])", "stakeLpTokensToLiquidityMining(address,address[],uint256[])",
         addr_word("0x000000000000000000000000000000000000dEaD") + word(0x60) + word(0x80) + z + z),
        ("claimRewardsFromLiquidityMining([])", "claimRewardsFromLiquidityMining(address[])", word(0x20) + z),
        ("unstakeLpTokensFromLiquidityMining(to,[ipUSDC],[1])",
         "unstakeLpTokensFromLiquidityMining(address,address[],uint256[])",
         addr_word("0x000000000000000000000000000000000000dEaD") + word(0x60) + word(0xA0)
         + word(1) + addr_word(IPTOKENS["ipUSDC"]) + word(1) + word(1)),
    ]
    for label, sig, args in spot:
        try:
            r = call(ROUTER, sel(sig) + args, block)
            print(f"  OK        {label} -> {r[:74]}")
        except Exception as e:
            print(f"  REVERT    {label} -> {str(e)[:150]}")

    print("# accounting gate: LiquidityMining.addLpTokensInternal direct from an EOA")
    # UpdateLpToken(address account,address lpToken,uint256 amount) tuple array, offset 0x20, len 0
    data = sel("addLpTokensInternal((address,address,uint256)[])") + word(0x20) + word(0)
    try:
        r = call(LM, data, block)
        print(f"  returned {r[:74]}")
    except Exception as e:
        print(f"  reverted {str(e)[:160]}")

    print("# identity of the accounting counterparties")
    ret = call(LM, sel("routerAddress()"), block)
    print(f"  LiquidityMining.routerAddress() = {dec_addr(ret, 0)}   (router is {ROUTER})")
    for tag, to in (("governanceToken", GT), ("liquidityMining", LM), ("powerToken", PT)):
        try:
            sym = call(to, sel("symbol()"), block)
            s = bytes.fromhex(sym[130:]).decode(errors="replace").strip("\x00")
            dec = dec_u(call(to, sel("decimals()"), block))
            print(f"  {tag} {to} symbol={s} decimals={dec}")
        except Exception as e:
            print(f"  {tag} {to} symbol/decimals -> {str(e)[:90]}")
    for tag, to in (("liquidityMining", LM), ("powerToken", PT)):
        try:
            print(f"  {tag}.paused() = {dec_u(call(to, sel('paused()'), block))}")
        except Exception as e:
            print(f"  {tag}.paused() -> {str(e)[:90]}")


if __name__ == "__main__":
    main()
