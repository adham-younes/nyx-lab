#!/usr/bin/env bash
# s2r: stETH pool provide/redeem round-trip with an INDEPENDENT holder, on a local
# fork, with a FRESH key (M-027: anvil default accounts carry EIP-7702 delegation).
# Measures: mint vs rate*supply, stETH in/out vs the 0.5% redeem fee, treasury<->AM
# moves, and the rebalance-deposit share rounding, at amounts just below / exactly at
# / just above the 1 stETH auto-rebalance threshold. Read-only: fork, no mainnet tx.
#
# NOTE (M-028, discovered here): AM.maxWithdraw() -> getLiquidityPoolBalance() is
# time-dependent (the out-of-scope ERC-4626 vault 0xB8a45110 accrues a continuous
# fee). Every mined block advances block.timestamp, so wei-level LP deltas are
# contaminated by ~1e10 wei/block of vault-fee drift. We therefore print a DRIFT
# CONTROL (two empty evm_mine steps) and never attribute sub-drift deltas to IPOR.
set -uo pipefail
export PATH=$HOME/.foundry/bin:$PATH
R="${RPC:-https://ethereum-rpc.publicnode.com}"
BLOCK="${BLOCK:-26704076}"
PORT="${PORT:-8599}"
A="http://127.0.0.1:$PORT"

STETH=0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84
IPT=0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c
TRE=0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E
AM=0xB8a451107A9f87FDe481D4D686247D6e43Ed715e
STG=0x08a8Ec037DF2e54194B397cd7c761631440197c6
ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
WHALE=0xDC24316b9AE028F1497c275EB9192a3Ea0f67022   # Curve stETH/ETH pool, real holder
MAXU=115792089237316195423570985008687907853269984665640564039457584007913129639935

call() { cast call "$@" --rpc-url "$A" | awk '{print $1}'; }
rpc()  { cast rpc "$@" --rpc-url "$A" | tr -d '"'; }
cleanup(){ [[ -n "${ANVIL_PID:-}" ]] && kill "$ANVIL_PID" 2>/dev/null; }
trap cleanup EXIT

echo "### fork $R @ block $BLOCK"
anvil --fork-url "$R" --fork-block-number "$BLOCK" --port "$PORT" --silent >/dev/null 2>&1 &
ANVIL_PID=$!
for i in $(seq 1 40); do cast chain-id --rpc-url "$A" >/dev/null 2>&1 && break; sleep 1; done

read NEWADDR NEWPK < <(cast wallet new --json | python3 -c "import sys,json;d=json.load(sys.stdin)['data'][0];print(d['address'],d['private_key'])")
echo "### fresh actor $NEWADDR (not treasury)"
rpc anvil_setBalance "$NEWADDR" 0x21e19e0c9bab2400000 >/dev/null
rpc anvil_impersonateAccount "$WHALE" >/dev/null
rpc anvil_setBalance "$WHALE" 0xde0b6b3a7640000 >/dev/null
cast send "$STETH" "transfer(address,uint256)" "$NEWADDR" 30ether --from "$WHALE" --unlocked --rpc-url "$A" --json >/dev/null
cast send "$STETH" "approve(address,uint256)" "$ROUTER" "$MAXU" --private-key "$NEWPK" --rpc-url "$A" --json >/dev/null
echo "### seeded stETH.fresh = $(call $STETH 'balanceOf(address)(uint256)' $NEWADDR)"

send_status() { # args: <cast send args...> <receipt_out_file>; prints status string
  local rf="${!#}"; local -a sargs=("${@:1:$#-1}")
  local out; out=$(cast send "${sargs[@]}" --rpc-url "$A" --json 2>/dev/null) || true
  printf '%s' "$out" > "$rf"
  printf '%s' "$out" | python3 -c "import sys,json
try: print(json.load(sys.stdin).get('status'))
except Exception: print('SEND_ERROR')" 2>/dev/null
}

echo
echo "=== DRIFT CONTROL: two empty blocks, measure AM.maxWithdraw / LP drift (out-of-scope vault fee) ==="
d0=$(call $AM 'maxWithdraw(address)(uint256)' $TRE); l0=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
rpc evm_mine >/dev/null; d1=$(call $AM 'maxWithdraw(address)(uint256)' $TRE); l1=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
rpc evm_mine >/dev/null; d2=$(call $AM 'maxWithdraw(address)(uint256)' $TRE); l2=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
python3 - "$d0" "$d1" "$d2" "$l0" "$l1" "$l2" <<'PY'
import sys
d0,d1,d2,l0,l1,l2=map(int,sys.argv[1:7])
print(f"AM.maxWithdraw: {d0} -> {d1} (d={d1-d0}) -> {d2} (d={d2-d1})")
print(f"getLiquidityPoolBalance: {l0} -> {l1} (d={l1-l0}) -> {l2} (d={l2-l1})")
print(f"=> out-of-scope vault fee drift ~ {abs(d1-d0)}..{abs(d2-d1)} wei/block")
PY

snap_state() {
  printf '[%s] stETH.fresh=%s ipstETH.fresh=%s LP=%s supply=%s treasury_stETH=%s AM_maxWithdraw=%s AM_shares=%s\n' "$1" \
    "$(call $STETH 'balanceOf(address)(uint256)' $NEWADDR)" \
    "$(call $IPT 'balanceOf(address)(uint256)' $NEWADDR)" \
    "$(call $TRE 'getLiquidityPoolBalance()(uint256)')" \
    "$(call $IPT 'totalSupply()(uint256)')" \
    "$(call $STETH 'balanceOf(address)(uint256)' $TRE)" \
    "$(call $AM 'maxWithdraw(address)(uint256)' $TRE)" \
    "$(call $AM 'balanceOf(address)(uint256)' $TRE)"
}

run_case() { # label provide_amount
  local label=$1 amt=$2
  local S; S=$(rpc evm_snapshot)
  local pre_lp pre_mint tre_b am_b sup_b stf_b
  pre_lp=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
  pre_mint=$(call $IPT 'balanceOf(address)(uint256)' $NEWADDR)
  tre_b=$(call $STETH 'balanceOf(address)(uint256)' $TRE)
  am_b=$(call $AM 'maxWithdraw(address)(uint256)' $TRE)
  sup_b=$(call $IPT 'totalSupply()(uint256)')
  stf_b=$(call $STETH 'balanceOf(address)(uint256)' $NEWADDR)
  local st; st=$(send_status "$ROUTER" "provideLiquidityStEth(address,uint256)" "$NEWADDR" "$amt" --private-key "$NEWPK" /tmp/S15_provide_$label.json)
  local post_mint post_lp tre_a am_a
  post_mint=$(call $IPT 'balanceOf(address)(uint256)' $NEWADDR)
  post_lp=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
  tre_a=$(call $STETH 'balanceOf(address)(uint256)' $TRE)
  am_a=$(call $AM 'maxWithdraw(address)(uint256)' $TRE)
  local mint=$((post_mint-pre_mint))
  snap_state "$label/afterProvide(status=$st)"
  local stf0 st2 ret
  stf0=$(call $STETH 'balanceOf(address)(uint256)' $NEWADDR)
  local rs; rs=$(send_status "$ROUTER" "redeemFromAmmPoolStEth(address,uint256)" "$NEWADDR" "$mint" --private-key "$NEWPK" /tmp/S15_redeem_$label.json)
  st2=$(call $STETH 'balanceOf(address)(uint256)' $NEWADDR)
  ret=$((st2-stf0))
  snap_state "$label/afterRedeem(status=$rs)"
  python3 - "$label" "$amt" "$mint" "$pre_lp" "$sup_b" "$post_lp" "$tre_b" "$tre_a" "$am_b" "$am_a" "$ret" <<'PY'
import sys
label=sys.argv[1]; amt=int(sys.argv[2]); mint=int(sys.argv[3]); prelp=int(sys.argv[4]); supb=int(sys.argv[5])
postlp=int(sys.argv[6]); treb=int(sys.argv[7]); trea=int(sys.argv[8]); amb=int(sys.argv[9]); ama=int(sys.argv[10]); ret=int(sys.argv[11])
rate=prelp*10**18//supb
expected_mint=amt*10**18//rate
print(f"[{label}] provide={amt}  rate(pre)=LP/supply={rate}  mint={mint}  expected_floor(amt*1e18/rate)={expected_mint}  diff={mint-expected_mint} wei")
print(f"[{label}] lp_delta={postlp-prelp}  neutral={amt}  delta_vs_neutral={(postlp-prelp)-amt} wei   (compare to drift control)")
print(f"[{label}] treasury_stETH_move(during provide)={trea-treb}  AM_maxWithdraw_move={ama-amb}")
print(f"[{label}] redeem_out={ret}  net_vs_principal={ret-amt}  fee_floor(-0.5%)={-(amt*5//1000)}  excess_loss={(ret-amt)-(-(amt*5//1000))} wei")
PY
  rpc evm_revert "$S" >/dev/null
}

echo
echo "=== TEST A: provide 0.999 stETH (JUST UNDER threshold) then redeem all ==="
run_case A_under 999000000000000000

echo
echo "=== TEST B: provide 1.001 stETH (JUST OVER threshold -> AM rebalance) then redeem all ==="
run_case B_over 1001000000000000000

echo
echo "=== TEST B2: provide 1.000 stETH (AT threshold, >= triggers rebalance) then redeem all ==="
run_case B2_at 1000000000000000000

echo
echo "=== TEST C: two consecutive provides (1.001 then 0.5) in one frame; post-rebalance mint check ==="
S=$(rpc evm_snapshot)
pre_lp=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
pre_mint=$(call $IPT 'balanceOf(address)(uint256)' $NEWADDR)
s1=$(send_status "$ROUTER" "provideLiquidityStEth(address,uint256)" "$NEWADDR" 1001000000000000000 --private-key "$NEWPK" /tmp/S15_C1.json)
m1=$(( $(call $IPT 'balanceOf(address)(uint256)' $NEWADDR) - pre_mint ))
mid_lp=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
mid_sup=$(call $IPT 'totalSupply()(uint256)')
mb=$(call $IPT 'balanceOf(address)(uint256)' $NEWADDR)
s2=$(send_status "$ROUTER" "provideLiquidityStEth(address,uint256)" "$NEWADDR" 500000000000000000 --private-key "$NEWPK" /tmp/S15_C2.json)
m2=$(( $(call $IPT 'balanceOf(address)(uint256)' $NEWADDR) - mb ))
post_lp=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
python3 - "$s1" "$m1" "$mid_lp" "$mid_sup" "$s2" "$m2" "$pre_lp" "$post_lp" <<'PY'
import sys
s1=sys.argv[1]; m1=int(sys.argv[2]); midlp=int(sys.argv[3]); midsup=int(sys.argv[4]); s2=sys.argv[5]; m2=int(sys.argv[6]); prelp=int(sys.argv[7]); postlp=int(sys.argv[8])
rate_mid=midlp*10**18//midsup
print(f"[C] provide1 status={s1} mint1(of 1.001)={m1} midLP={midlp} midSupply={midsup} rate_after_rebalance={rate_mid}")
print(f"[C] provide2 status={s2} mint2(of 0.5)={m2}  expected_floor={500000000000000000*10**18//rate_mid}  diff={m2-500000000000000000*10**18//rate_mid} wei")
print(f"[C] total_lp_delta={postlp-prelp} neutral=1501000000000000000 delta_vs_neutral={(postlp-prelp)-1501000000000000000} wei (since 2 provide blocks)")
PY
rpc evm_revert "$S" >/dev/null

echo
echo "### done (no mainnet transaction; local fork only)"
