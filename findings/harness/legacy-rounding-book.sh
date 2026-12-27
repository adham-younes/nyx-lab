#!/usr/bin/env bash
# S63 / M-199: the legacy 6-decimal rounding/fee book, measured on a LOCAL anvil fork.
# Read-only with respect to mainnet: every state change happens in anvil's memory.
#
# What it measures, per case:
#   provide(x asset units)  -> ipToken minted (balance delta)
#   redeem(that amount)     -> asset payout (balance delta), LP-bucket debit (wad), treasury debit
#   delta = LP debit - (gross - fee) = value moved from the remaining LPs to the redeemer
#
# usage: RPC=https://ethereum-rpc.publicnode.com PORT=8546 bash legacy-rounding-book.sh
set -u
export PATH="$HOME/.foundry/bin:$PATH"
RPC=${RPC:-https://ethereum-rpc.publicnode.com}
PORT=${PORT:-8546}
R="http://127.0.0.1:$PORT"

ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
SVC=0x912AE5D95BD86F4aE6E580a0fA14A124C998f337
USDC=0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
USDT=0xdAC17F958D2ee523a2206206994597C13D831ec7
FAKE=0x1111111111111111111111111111111111111111
BEN=$FAKE   # sender == beneficiary: the redeem burns msg.sender's ipToken

pkill -f "anvil --fork-url $RPC --port $PORT" 2>/dev/null
anvil --fork-url "$RPC" --port "$PORT" --chain-id 1 --no-rate-limit >/tmp/anvil-s63.log 2>&1 &
APID=$!
for i in $(seq 1 60); do cast block-number --rpc-url "$R" >/dev/null 2>&1 && break; sleep 1; done
BLOCK=$(cast block-number --rpc-url "$R")
echo "# fork block $BLOCK  rpc $RPC  (local anvil pid $APID)"
trap 'kill $APID 2>/dev/null' EXIT

cast rpc anvil_impersonateAccount $FAKE --rpc-url "$R" >/dev/null
cast rpc anvil_setBalance $FAKE 0x56BC75E2D63100000 --rpc-url "$R" >/dev/null   # 100 ETH

# fund the fake EOA with the 6-decimal asset and an unlimited allowance to the treasury
fund6() { # $1 asset  $2 balanceSlot  $3 allowanceSlot  $4 spender  $5 amount
  local k ka ks
  k=$(cast index address $FAKE "$2")
  cast rpc anvil_setStorageAt "$1" "$k" "$(python3 -c 'import sys; print("0x%064x" % int(sys.argv[1]))' "$5")" --rpc-url "$R" >/dev/null
  ka=$(cast index address $FAKE "$3")
  ks=$(cast index address "$4" "$ka")
  cast rpc anvil_setStorageAt "$1" "$ks" 0xffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff --rpc-url "$R" >/dev/null
}

# IporTypes.AmmBalancesMemory word 3 = liquidityPool (wad)
lp() { cast call "$1" "getBalance()(uint256,uint256,uint256,uint256)" --rpc-url "$R" | sed -n '3p' | awk '{print $1}'; }

run_asset() { # $1 label  $2 asset  $3 balSlot  $4 allowSlot  $5 provideSel  $6 redeemSel  $7 amount
  local label=$1 asset=$2 prov=$5 red=$6 x=$7
  local cfg ip tre sto rate
  cfg=$(cast call $SVC "getAmmPoolServiceConfiguration(address)(address,uint8,address,address,address,address,uint256,uint256)" "$asset" --rpc-url "$R")
  ip=$(echo "$cfg" | sed -n '3p'); sto=$(echo "$cfg" | sed -n '4p'); tre=$(echo "$cfg" | sed -n '5p')
  fund6 "$asset" "$3" "$4" "$ROUTER" 1000000000000000
  echo "# $label funded balance = $(cast call "$asset" "balanceOf(address)(uint256)" $FAKE --rpc-url "$R")"
  rate=$(cast call $ROUTER "getIpTokenExchangeRate(address)(uint256)" "$asset" --rpc-url "$R" | awk '{print $1}')

  local ip0 u0 l0 t0
  ip0=$(cast call "$ip" "balanceOf(address)(uint256)" $BEN --rpc-url "$R" | awk '{print $1}')
  u0=$(cast call "$asset" "balanceOf(address)(uint256)" $BEN --rpc-url "$R" | awk '{print $1}')
  l0=$(lp "$sto"); t0=$(cast call "$asset" "balanceOf(address)(uint256)" "$tre" --rpc-url "$R" | awk '{print $1}')

  local ptx
  ptx=$(cast send --json --unlocked --from $FAKE "$ROUTER" "$prov" $BEN $x --rpc-url "$R" 2>/tmp/s63-prov.err | python3 -c 'import json,sys;print(json.load(sys.stdin)["transactionHash"])' 2>/dev/null) || { echo "$label provide FAILED: $(cat /tmp/s63-prov.err)"; return; }
  local ip1 u1 l1 t1 gas1
  ip1=$(cast call "$ip" "balanceOf(address)(uint256)" $BEN --rpc-url "$R" | awk '{print $1}')
  u1=$(cast call "$asset" "balanceOf(address)(uint256)" $BEN --rpc-url "$R" | awk '{print $1}')
  l1=$(lp "$sto"); t1=$(cast call "$asset" "balanceOf(address)(uint256)" "$tre" --rpc-url "$R" | awk '{print $1}')
  gas1=$(cast receipt "$ptx" gasUsed --rpc-url "$R" 2>/dev/null || echo 0)

  local minted rate2 rtx
  minted=$(python3 -c 'import sys; print(int(sys.argv[2]) - int(sys.argv[1]))' "$ip0" "$ip1")
  echo "#   raw ip0=$ip0 ip1=$ip1 asset0=$u0 asset1=$u1 lp0=$l0 lp1=$l1"
  rate2=$(cast call $ROUTER "getIpTokenExchangeRate(address)(uint256)" "$asset" --rpc-url "$R" | awk '{print $1}')

  rtx=$(cast send --json --unlocked --from $FAKE "$ROUTER" "$red" $BEN "$minted" --rpc-url "$R" 2>/tmp/s63-red.err | python3 -c 'import json,sys;print(json.load(sys.stdin)["transactionHash"])' 2>/dev/null) || { echo "$label redeem FAILED (minted=$minted): $(cat /tmp/s63-red.err)"; return; }
  local ip2 u2 l2 t2 gas2
  ip2=$(cast call "$ip" "balanceOf(address)(uint256)" $BEN --rpc-url "$R" | awk '{print $1}')
  u2=$(cast call "$asset" "balanceOf(address)(uint256)" $BEN --rpc-url "$R" | awk '{print $1}')
  l2=$(lp "$sto"); t2=$(cast call "$asset" "balanceOf(address)(uint256)" "$tre" --rpc-url "$R" | awk '{print $1}')
  gas2=$(cast receipt "$rtx" gasUsed --rpc-url "$R" 2>/dev/null || echo 0)

  python3 "$(dirname "$0")/legacy-rounding-row.py" "$label" "$x" "$rate2" "$ip0" "$ip1" "$u1" "$u2" "$l1" "$l2" "$t1" "$t2" "${gas1:-0}" "${gas2:-0}"
}

echo
echo "## USDC (6 decimals) — provide then redeem the exact minted amount, same fork"
for x in 1 2 3 6 1000000 100000000; do run_asset USDC $USDC 9 10 "provideLiquidityUsdc(address,uint256)" "redeemFromAmmPoolUsdc(address,uint256)" $x; done
echo
echo "## USDT (6 decimals) — same book on the second legacy pool"
for x in 1 1000000; do run_asset USDT $USDT 2 5 "provideLiquidityUsdt(address,uint256)" "redeemFromAmmPoolUsdt(address,uint256)" $x; done
echo
echo "# done"
