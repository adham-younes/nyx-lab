#!/usr/bin/env bash
# s2s-b: does the stETH pool's ETH provide path run the auto-rebalance at >= 1 stETH?
# Direct A/B against provideLiquidityStEth, which does. Read-only: local anvil fork.
#
# Static basis (AmmPoolsServiceBaseV1._provideLiquidity calls _rebalanceIfNeededAfterProvideLiquidity;
# AmmPoolsServiceStEth._depositEth does not). Threshold = autoRebalanceThreshold * 1e18 * multiplier = 1e18.
# Measures: treasury stETH delta and AM.maxWithdraw delta per route. Carry the M-034 per-second vault-fee
# control so a +0 AM delta is not confused with a +3e9 wei/s fee.
set -uo pipefail
export PATH=$HOME/.foundry/bin:$PATH
R="${RPC:-https://ethereum-rpc.publicnode.com}"
BLOCK="${BLOCK:-26704271}"
PORT="${PORT:-8615}"
A="http://127.0.0.1:$PORT"

STETH=0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84
IPT=0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c
TRE=0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E
AM=0xB8a451107A9f87FDe481D4D686247D6e43Ed715e
ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
WHALE=0xDC24316b9AE028F1497c275EB9192a3Ea0f67022
MAXU=115792089237316195423570985008687907853269984665640564039457584007913129639935

call() { cast call "$@" --rpc-url "$A" | awk '{print $1}'; }
rpc()  { cast rpc "$@" --rpc-url "$A" | tr -d '"'; }
cleanup(){ [[ -n "${ANVIL_PID:-}" ]] && kill "$ANVIL_PID" 2>/dev/null; }
trap cleanup EXIT

echo "### fork $R @ block $BLOCK (read-only; local fork only)"
anvil --fork-url "$R" --fork-block-number "$BLOCK" --port "$PORT" --silent >/dev/null 2>&1 &
ANVIL_PID=$!
for i in $(seq 1 40); do cast chain-id --rpc-url "$A" >/dev/null 2>&1 && break; sleep 1; done
rpc anvil_impersonateAccount "$WHALE" >/dev/null
rpc anvil_setBalance "$WHALE" 0xde0b6b3a7640000 >/dev/null

newkey() { cast wallet new --json | python3 -c "import sys,json
d=json.load(sys.stdin)
if isinstance(d,dict): d=d.get('data',[d])
x=d[0]; print(x['address'],x['private_key'])"; }

echo "=== DRIFT CONTROL (M-034: AM fee is per second) ==="
d0=$(call $AM 'maxWithdraw(address)(uint256)' $TRE)
rpc evm_setNextBlockTimestamp $(($(cast block latest --rpc-url $A --field timestamp)+60)) >/dev/null; rpc evm_mine >/dev/null
d1=$(call $AM 'maxWithdraw(address)(uint256)' $TRE)
python3 - "$d0" "$d1" <<'PY'
import sys
d0,d1=map(int,sys.argv[1:3]); print(f"AM.maxWithdraw {d0} -> {d1} over +60s: delta {d1-d0} ({ (d1-d0)/60:.2f} wei/s)")
PY

run_case() { # label route(eth|direct) amount
  local label=$1 route=$2 amt=$3
  local S; S=$(rpc evm_snapshot)
  read ADDR PK < <(newkey)
  rpc anvil_setBalance "$ADDR" 0x21e19e0c9bab2400000 >/dev/null
  local t0 a0 m0
  t0=$(call $STETH 'balanceOf(address)(uint256)' $TRE)
  a0=$(call $AM 'maxWithdraw(address)(uint256)' $TRE)
  m0=$(call $IPT 'balanceOf(address)(uint256)' $ADDR)
  local st
  if [[ "$route" == eth ]]; then
    st=$(cast send "$ROUTER" "provideLiquidityEth(address,uint256)" "$ADDR" "$amt" --value "$amt" --gas-limit 2000000 --private-key "$PK" --rpc-url "$A" --json 2>/dev/null | python3 -c "import sys,json;print(json.load(sys.stdin).get('status','ERR'))" 2>/dev/null || echo ERR)
  else
    cast send "$STETH" "transfer(address,uint256)" "$ADDR" $(($amt*2)) --from "$WHALE" --unlocked --rpc-url "$A" --json >/dev/null
    cast send "$STETH" "approve(address,uint256)" "$ROUTER" "$MAXU" --private-key "$PK" --rpc-url "$A" --json >/dev/null
    st=$(cast send "$ROUTER" "provideLiquidityStEth(address,uint256)" "$ADDR" "$amt" --gas-limit 2000000 --private-key "$PK" --rpc-url "$A" --json 2>/dev/null | python3 -c "import sys,json;print(json.load(sys.stdin).get('status','ERR'))" 2>/dev/null || echo ERR)
  fi
  local t1 a1 mint
  t1=$(call $STETH 'balanceOf(address)(uint256)' $TRE)
  a1=$(call $AM 'maxWithdraw(address)(uint256)' $TRE)
  mint=$(( $(call $IPT 'balanceOf(address)(uint256)' $ADDR) - m0 ))
  python3 - "$label" "$route" "$amt" "$st" "$((t1-t0))" "$((a1-a0))" "$mint" <<'PY'
import sys
label,route,amt,st,dt,da,mint=sys.argv[1],sys.argv[2],int(sys.argv[3]),sys.argv[4],int(sys.argv[5]),int(sys.argv[6]),int(sys.argv[7])
print(f"[{label}] route={route} amount={amt} status={st} mint={mint} treasury_stETH_delta={dt} AM_maxWithdraw_delta={da}")
PY
  rpc evm_revert "$S" >/dev/null
}

echo
echo "=== K: provideLiquidityEth 1.1 ETH (>= 1 stETH threshold) ==="
run_case K_eth eth 1100000000000000000
echo "=== L: provideLiquidityStEth 1.1 stETH (control) ==="
run_case L_direct direct 1100000000000000000
echo "=== M: provideLiquidityEth 0.999 ETH (below threshold, control) ==="
run_case M_eth_below eth 999000000000000000

echo
echo "### done (no mainnet transaction; local fork only)"
