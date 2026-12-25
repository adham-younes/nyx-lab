#!/usr/bin/env bash
# Fresh solvency pin for the four in-scope pools + the two standing-surplus identities.
# READ-ONLY: eth_call only. No transaction, no fork.
# usage: bash pin-4pools.sh [block|latest]
set -u
export PATH="$HOME/.foundry/bin:$PATH"
R=${RPC:-https://ethereum-rpc.publicnode.com}
PIN=${1:-latest}
if [ "$PIN" = latest ]; then B=(); else B=(-b "$PIN"); fi
c() { cast call --rpc-url "$R" "${B[@]}" "$@"; }
u() { c "$@" | awk '{print $1}'; }

ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
STETH=0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84
IPSTETH=0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c
T_STETH=0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E
AM_STETH=0xB8a451107A9f87FDe481D4D686247D6e43Ed715e
WEETH=0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee
IPWEETH=0xaC5B04988BC71bEE96f8D93040777Db3ef166125
T_WEETH=0xcC2fF2D38666723ea56c122097F6215B90d74196
AM_WEETH=0x087b40429637F5366175b1c9379613b01d00a860
USDC=0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
IPUSDC=0x7c0e72f431FD69560D951e4C04A4de3657621a88
T_USDC=0x137000352B4ed784e8fa8815d225c713AB2e7Dc9
AM_USDC=0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2
USDT=0xdAC17F958D2ee523a2206206994597C13D831ec7
IPUSDT=0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6
T_USDT=0x28BC58e600eF718B9E97d294098abecb8c96b687
AM_USDT=0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e

echo "pin=$(cast block-number --rpc-url $R)"
echo "router_impl=$(cast storage --rpc-url $R $ROUTER 0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc)"
echo "router_reentrancyStatus=$(cast storage --rpc-url $R $ROUTER 1000004)"
echo "router_eth=$(cast balance --rpc-url $R $ROUTER)"
echo "stETH:   supply=$(u $IPSTETH 'totalSupply()(uint256)') treasury=$(u $STETH 'balanceOf(address)(uint256)' $T_STETH) am_maxWithdraw=$(u $AM_STETH 'maxWithdraw(address)(uint256)' $T_STETH) rate=$(u $ROUTER 'getIpTokenExchangeRate(address)(uint256)' $STETH)"
echo "weETH:   supply=$(u $IPWEETH 'totalSupply()(uint256)') treasury=$(u $WEETH 'balanceOf(address)(uint256)' $T_WEETH) am_maxWithdraw=$(u $AM_WEETH 'maxWithdraw(address)(uint256)' $T_WEETH) rate=$(u $ROUTER 'getIpTokenExchangeRate(address)(uint256)' $WEETH)"
echo "USDC:    supply=$(u $IPUSDC 'totalSupply()(uint256)') float=$(u $USDC 'balanceOf(address)(uint256)' $T_USDC) am_maxWithdraw=$(u $AM_USDC 'maxWithdraw(address)(uint256)' $T_USDC) rate=$(u $ROUTER 'getIpTokenExchangeRate(address)(uint256)' $USDC)"
echo "USDT:    supply=$(u $IPUSDT 'totalSupply()(uint256)') float=$(u $USDT 'balanceOf(address)(uint256)' $T_USDT) am_maxWithdraw=$(u $AM_USDT 'maxWithdraw(address)(uint256)' $T_USDT) rate=$(u $ROUTER 'getIpTokenExchangeRate(address)(uint256)' $USDT)"

# identities: legacy LP is wad, asset is 6 decimals -> LP_asset = rate*supply/1e18/1e12
python3 - "$(u $IPUSDC 'totalSupply()(uint256)')" "$(u $USDC 'balanceOf(address)(uint256)' $T_USDC)" \
  "$(u $AM_USDC 'maxWithdraw(address)(uint256)' $T_USDC)" "$(u $ROUTER 'getIpTokenExchangeRate(address)(uint256)' $USDC)" \
  "$(u $IPUSDT 'totalSupply()(uint256)')" "$(u $USDT 'balanceOf(address)(uint256)' $T_USDT)" \
  "$(u $AM_USDT 'maxWithdraw(address)(uint256)' $T_USDT)" "$(u $ROUTER 'getIpTokenExchangeRate(address)(uint256)' $USDT)" \
  "$(u $IPSTETH 'totalSupply()(uint256)')" "$(u $STETH 'balanceOf(address)(uint256)' $T_STETH)" \
  "$(u $AM_STETH 'maxWithdraw(address)(uint256)' $T_STETH)" "$(u $ROUTER 'getIpTokenExchangeRate(address)(uint256)' $STETH)" \
  "$(u $IPWEETH 'totalSupply()(uint256)')" "$(u $WEETH 'balanceOf(address)(uint256)' $T_WEETH)" \
  "$(u $AM_WEETH 'maxWithdraw(address)(uint256)' $T_WEETH)" "$(u $ROUTER 'getIpTokenExchangeRate(address)(uint256)' $WEETH)" <<'PY'
import sys
from decimal import Decimal as D
a = [D(x) for x in sys.argv[1:17]]
def legacy(name, supply, flo, am, rate):
    lp_wad = rate * supply / D(10**18)
    lp = lp_wad / D(10**12)
    surplus = flo + am - lp
    print(f"{name}: LP(accrued)={lp:.6f} float={flo/D(10**6):.6f} AM={am/D(10**6):.6f} "
          f"surplus(float+AM-LP)={surplus/D(10**6):.6f} coverage={(flo+am)/lp:.6f}x")
def basev1(name, supply, flo, am, rate, dec):
    lp = rate * supply / D(10**18)
    assets = flo + am
    print(f"{name}: LP={lp/D(10**dec):.18f} treasury={flo/D(10**dec):.18f} AM={am/D(10**dec):.18f} "
          f"coverage={assets/lp:.6f}x rate={rate/D(10**18):.18f} rate_vs_LPoverSupply={(lp/supply):.18f}")
legacy("USDC", a[0], a[1], a[2], a[3])
legacy("USDT", a[4], a[5], a[6], a[7])
basev1("stETH", a[8], a[9], a[10], a[11], 18)
basev1("weETH", a[12], a[13], a[14], a[15], 18)
PY
