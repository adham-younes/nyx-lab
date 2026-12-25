#!/usr/bin/env bash
# Read-only pin of the two BaseV1 pools (stETH, weETH): the router lens rejects them
# with IPOR_017, so liquidity / rate / exit coverage are computed from raw state.
set -uo pipefail
export PATH=$HOME/.foundry/bin:$PATH
R="${RPC:-https://ethereum-rpc.publicnode.com}"
BLOCK="${BLOCK:-latest}"
pick() { cast call "$1" "$2" "${@:3}" --block "$BLOCK" --rpc-url "$R" 2>&1 | head -1; }

pin_pool() { # asset treasury am storage ipToken amVaultSharesSource
  local asset=$1 tre=$2 am=$3 stg=$4 ipt=$5 label=$6
  local tb lp pub fee treb supply maxw
  tb=$(pick "$asset" "balanceOf(address)(uint256)" "$tre")
  lp=$(pick "$tre" "getLiquidityPoolBalance()(uint256)")
  supply=$(pick "$ipt" "totalSupply()(uint256)")
  maxw=$(pick "$am" "maxWithdraw(address)(uint256)" "$tre")
  echo "== $label asset=$asset treasury=$tre am=$am ipToken=$ipt"
  echo "   treasury_balance=$tb"
  echo "   getLiquidityPoolBalance=$lp"
  echo "   am_maxWithdraw(treasury)=$maxw"
  echo "   ipToken_supply=$supply"
  python3 - "$label" "$tb" "$lp" "$maxw" "$supply" <<'PY'
import sys
from decimal import Decimal as D
import re
f=lambda x:int(re.match(r"\s*(\d+)",x).group(1))
label=sys.argv[1]; tb,lp,maxw,sup=(f(x) for x in sys.argv[2:6])
rate = D(lp)*D(10)**18/D(sup) if sup else D(0)
assets = tb + maxw
need = D(sup)*rate/D(10)**18*D("0.995")
print(f"   rate=LP/supply={float(rate)/1e18:.18f}")
print(f"   assets(treasury+am_maxWithdraw)={assets/1e18:.18f}")
print(f"   full_exit_need(supply*rate*0.995)={float(need)/1e18:.18f}")
print(f"   coverage={float(D(assets)/need) if need else 0:.6f}x   rate*supply-LP={D(sup)*rate/D(10)**18-lp}")
PY
}
pick 0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E "getExtendedBalance()((uint256,uint256,uint256,uint256,uint256,uint256))" >/dev/null 2>&1
STG=0x08a8Ec037DF2e54194B397cd7c761631440197c6
echo "stETH stored_extended=$(pick $STG 'getExtendedBalance()((uint256,uint256,uint256,uint256,uint256,uint256))')"
pin_pool 0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84 0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E 0xB8a451107A9f87FDe481D4D686247D6e43Ed715e $STG 0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c "stETH"
echo
WSTG=0x77Fe3a8e8d1d73Df54ca07674bF1Bd6c5841E3B5
echo "weETH stored_extended=$(pick $WSTG 'getExtendedBalance()((uint256,uint256,uint256,uint256,uint256,uint256))')"
pin_pool 0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee 0xcC2fF2D38666723ea56c122097F6215B90d74196 0x087b40429637F5366175b1C9379613b01d00a860 $WSTG 0xaC5B04988BC71bEE96f8D93040777Db3ef166125 "weETH"
