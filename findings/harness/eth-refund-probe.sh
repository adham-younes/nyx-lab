#!/usr/bin/env bash
# s2l_eth_refund probe — READ-ONLY w.r.t. mainnet.
# Reads go to a public RPC; every state change happens on a LOCAL anvil fork.
# No mainnet transaction is ever signed or broadcast (anvil --fork-url keeps
# eth_sendTransaction local; --unlocked impersonation exists only in the fork).
#
# usage: bash eth-refund-probe.sh [fork-block] [port]
set -u
export PATH="$HOME/.foundry/bin:$PATH"
BLK="${1:-26703582}"
PORT="${2:-8546}"
L="http://127.0.0.1:${PORT}"
RPC="https://ethereum-rpc.publicnode.com"

ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
TRE=0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E
IP=0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c
ST=0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84
CURVE=0xDC24316b9AE028F1497c275EB9192a3Ea0f67022
A=0x00000000000000000000000000000000BadC0de5
B=0x000000000000000000000000000000000B0b0002

snap() {
  printf '%-10s routerETH=%-22s A_ETH=%-22s B_ETH=%-22s A_ip=%-22s B_ip=%-22s tre_stETH=%-22s LP=%s\n' "$1" \
    "$(cast balance $ROUTER --rpc-url $L)" \
    "$(cast balance $A --rpc-url $L)" \
    "$(cast balance $B --rpc-url $L)" \
    "$(cast call $IP 'balanceOf(address)(uint256)' $A --rpc-url $L)" \
    "$(cast call $IP 'balanceOf(address)(uint256)' $B --rpc-url $L)" \
    "$(cast call $ST 'balanceOf(address)(uint256)' $TRE --rpc-url $L)" \
    "$(cast call $TRE 'getLiquidityPoolBalance()(uint256)' --rpc-url $L)"
}

tick() { cast rpc evm_setNextBlockTimestamp $(( $(date +%s) + 3600 + ${1:-0} )) --rpc-url "$L" >/dev/null; }
send() { cast send --unlocked "$@" --rpc-url "$L" 2>&1 | grep -E '^(status|transactionHash|gasUsed|Error|error)' | tr '\n' ' '; echo; }

echo "### live pinned reads (block $BLK, $RPC)"
echo "router ETH (live)   = $(cast balance $ROUTER --block $BLK --rpc-url $RPC)"
echo "router stETH (live) = $(cast call $ST 'balanceOf(address)(uint256)' $ROUTER --block $BLK --rpc-url $RPC)"

cast rpc anvil_setBalance $A 0x21e19e0c9bab2400000 --rpc-url "$L" >/dev/null
cast rpc anvil_setBalance $B 0x21e19e0c9bab2400000 --rpc-url "$L" >/dev/null
cast rpc anvil_impersonateAccount $A --rpc-url "$L" >/dev/null
cast rpc anvil_impersonateAccount $B --rpc-url "$L" >/dev/null
snap T0_pre

echo "--- T1: A provideLiquidityEth value=2e18 ethAmount=1e18 (1e18 excess) ---"
tick 0;   send --from $A $ROUTER "provideLiquidityEth(address,uint256)" $A 1000000000000000000 --value 2000000000000000000
snap T1_post

echo "--- T2: B provideLiquidityEth value=1e18 ethAmount=1e18 (exact) ---"
tick 120; send --from $B $ROUTER "provideLiquidityEth(address,uint256)" $B 1000000000000000000 --value 1000000000000000000
snap T2_post

echo "--- T3: A provideLiquidityEth value=1e18 ethAmount=2e18 (underfunded submit) ---"
tick 240; send --from $A $ROUTER "provideLiquidityEth(address,uint256)" $A 2000000000000000000 --value 1000000000000000000
snap T3_post

echo "--- T4: residual stETH: donate 1 stETH to router (Curve pool impersonated), then B provides 1 ETH ---"
cast rpc anvil_impersonateAccount $CURVE --rpc-url "$L" >/dev/null
tick 360
cast send --unlocked --from $CURVE $ST "transfer(address,uint256)" $ROUTER 1000000000000000000 --rpc-url "$L" 2>&1 | grep -E '^(status|Error|error)' | head -2
echo "router stETH after donation = $(cast call $ST 'balanceOf(address)(uint256)' $ROUTER --rpc-url $L)"
snap T4_pre
tick 480; send --from $B $ROUTER "provideLiquidityEth(address,uint256)" $B 1000000000000000000 --value 1000000000000000000
snap T4_post
echo "router stETH after T4 = $(cast call $ST 'balanceOf(address)(uint256)' $ROUTER --rpc-url $L)"
echo "### done"
