#!/usr/bin/env bash
# s2k_rebalance_ordering probe (READ-ONLY: eth_call only, no tx, no keys).
# The lens helper getAmmPoolsLensConfiguration reverts IPOR_017 on BaseV1 assets, so
# treasury/AM addresses are resolved from the treasury's public immutable getters.
# Reads: pool params, treasury asset balance, AM maxWithdraw/maxDeposit/position/pause,
# then evaluates the two rebalance predicates from AmmPoolsServiceBaseV1:
#   _rebalanceIfNeededAfterProvideLiquidity  threshold + ratio => deposit into AM
#   _rebalanceIfNeededBeforeRedeem           opAmount > treasury balance => withdraw from AM
# Usage: RPC=... BLOCK=... ./rebalance-probe.sh
set -uo pipefail
export PATH="$HOME/.foundry/bin:$PATH"
R="${RPC:-https://ethereum-rpc.publicnode.com}"
B="${BLOCK:-latest}"
RT=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
c() { cast call "$1" "$2" "${@:3}" --block "$B" --rpc-url "$R" 2>&1; }
n() { grep -oE '^[0-9]+' <<<"$1" | head -1; }

for pair in "stETH:0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84:0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E:0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c" \
            "weETH:0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee:0xcC2fF2D38666723ea56c122097F6215B90d74196:0xaC5B04988BC71bEE96f8D93040777Db3ef166125"; do
  IFS=: read -r name asset treasury ipToken <<<"$pair"
  am=$(c "$treasury" "ammAssetManagement()(address)")
  echo "########## $name asset=$asset treasury=$treasury ipToken=$ipToken am=$am"
  echo "params(maxLP,autoRebalThreshold,ratio)|$(c $RT 'getAmmPoolsParams(address)((uint256,uint256,uint256))' $asset)"
  echo "treasury_asset_balance|$(c $asset 'balanceOf(address)(uint256)' $treasury)"
  echo "treasury_lp_balance_view|$(c $treasury 'getLiquidityPoolBalance()(uint256)')"
  echo "am_asset|$(c $am 'asset()(address)')"
  echo "am_paused|$(c $am 'paused()(bool)')"
  echo "am_totalAssets|$(c $am 'totalAssets()(uint256)')"
  echo "am_totalSupply|$(c $am 'totalSupply()(uint256)')"
  echo "am_position_shares|$(c $am 'balanceOf(address)(uint256)' $treasury)"
  echo "am_maxWithdraw_treasury|$(c $am 'maxWithdraw(address)(uint256)' $treasury)"
  echo "am_maxDeposit_treasury|$(c $am 'maxDeposit(address)(uint256)' $treasury)"
  echo "am_maxDeposit_arbitrary|$(c $am 'maxDeposit(address)(uint256)' 0x00000000000000000000000000000000DeaDBeef)"
  echo "am_convertToAssets_position|$(c $am 'convertToAssets(uint256)(uint256)' "$(n "$(c $am 'balanceOf(address)(uint256)' $treasury)")")"
  echo "ipToken_supply|$(c $ipToken 'totalSupply()(uint256)')"
done
