#!/usr/bin/env bash
# s2s: the stETH pool's ETH and WETH provide paths (never measured before).
# Deployed source (Sourcify match, AmmPoolsServiceStEth 0xcd96ba89):
#   _depositEth(): IStETH.submit{value: ethAmount}(0) then
#                  stEthAmount = IStETH(stEth).balanceOf(address(this))   <-- WHOLE router balance
#                  safeTransfer(treasury, stEthAmount); mint(beneficiary, stEthAmount*1e18/rate)
#   provideLiquidityWEth(): transferFrom WETH -> router, WETH.withdraw, then _depositEth
#   provideLiquidityEth():  NO msg.value == ethAmount check (router refunds the whole ETH balance)
# Measures, on a local fork with FRESH keys (M-027) and a two-block drift control (M-028):
#   mint-per-value for ETH / WETH vs the direct provideLiquidityStEth path, Lido submit
#   slippage, msg.value refund on both payable paths, router ETH/WETH/stETH residue, and
#   capture of pre-stranded router stETH by the next ETH provider.
# READ-ONLY: fork only, no transaction is ever sent to mainnet.
set -uo pipefail
export PATH=$HOME/.foundry/bin:$PATH
R="${RPC:-https://ethereum-rpc.publicnode.com}"
PORT="${PORT:-8601}"
A="http://127.0.0.1:$PORT"
BLOCK="${BLOCK:-$(cast block-number --rpc-url "$R")}"

STETH=0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84
WETH=0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2
IPT=0xc40431b6C510AeB45Fbb5e21E40D49F12b0c1F0c
TRE=0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E
AM=0xB8a451107A9f87FDe481D4D686247D6e43Ed715e
ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
AMT=100000000000000000   # 0.1 ETH-equivalent per case

call() { cast call "$@" --rpc-url "$A" | awk '{print $1}'; }
rpc()  { cast rpc "$@" --rpc-url "$A" | tr -d '"'; }
bal()  { call "$1" 'balanceOf(address)(uint256)' "$2"; }
cleanup(){ [[ -n "${ANVIL_PID:-}" ]] && kill "$ANVIL_PID" 2>/dev/null; }
trap cleanup EXIT
tick() { local ts; ts=$(( $(cast block --rpc-url "$A" latest --json | jq -r '.timestamp') + 12 )); \
         rpc evm_setNextBlockTimestamp "$ts" >/dev/null; rpc evm_mine >/dev/null; }
# send and echo a compact one-line result: STATUS gasUsed effectiveGasPrice
GAS=0; GP=0
sendx() { local out; out=$(cast send "$@" --rpc-url "$A" --json 2>&1); \
  read SND GAS GP < <(printf '%s' "$out" | python3 -c "import sys,json
try:
  d=json.load(sys.stdin); print(d.get('status'),int(d['gasUsed'],16),int(d.get('effectiveGasPrice','0x0'),16))
except Exception: print('SEND_ERROR 0 0')"); \
  echo "status=$SND gas=$GAS gasPrice=$GP"; [[ "$SND" != "SEND_ERROR" ]] || { printf '%s' "$out" | head -c 300; echo; return 1; }; }
residue() {
  echo "    router ETH=$(cast balance "$ROUTER" --rpc-url "$A") WETH=$(bal "$WETH" "$ROUTER") stETH=$(bal "$STETH" "$ROUTER")"
}
expect() { python3 -c "print(int($1)*10**18//int($2))"; }
pp() { python3 -c "import sys;print(f'{int(sys.argv[1])/1e18:.18f}')" "$1"; }

echo "### fork $R @ block $BLOCK  port $PORT"
anvil --fork-url "$R" --fork-block-number "$BLOCK" --port "$PORT" --silent >/dev/null 2>&1 &
ANVIL_PID=$!
for i in $(seq 1 60); do cast chain-id --rpc-url "$A" >/dev/null 2>&1 && break; sleep 1; done

mkactor() { local j; j=$(cast wallet new --json); read A_ P_ < <(printf '%s' "$j" | python3 -c "import sys,json;d=json.load(sys.stdin);d=d['data'] if isinstance(d,dict) else d;print(d[0]['address'],d[0]['private_key'])"); \
            rpc anvil_setBalance "$A_" 0xad78ebc5ac6200000 >/dev/null; echo "$A_ $P_"; }
read KEA KEP < <(mkactor)   # ETH path
read KWA KWP < <(mkactor)   # WETH path
read KDA KDP < <(mkactor)   # direct provideLiquidityStEth control
read KXA KXP < <(mkactor)   # donor of stranded stETH
echo "### actors (fresh keys, no 7702): eth=$KEA weth=$KWA direct=$KDA donor=$KXA"

echo
echo "=== 0. DRIFT CONTROL (two empty blocks; out-of-scope vault fee, M-028) ==="
d0=$(call $AM 'maxWithdraw(address)(uint256)' $TRE); l0=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
rpc evm_mine >/dev/null
d1=$(call $AM 'maxWithdraw(address)(uint256)' $TRE); l1=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
rpc evm_mine >/dev/null
d2=$(call $AM 'maxWithdraw(address)(uint256)' $TRE); l2=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
echo "  AM.maxWithdraw  $d0 -> $d1 -> $d2"
echo "  LP              $l0 -> $l1 -> $l2"
echo "  per-block delta AM=$(python3 -c "print(int('$d1')-int('$d0'))") LP=$(python3 -c "print(int('$l1')-int('$l0'))")"

S0=$(call $IPT 'totalSupply()(uint256)'); L0=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
T0=$(bal $STETH $TRE)
echo "  ipstETH supply=$S0  LP=$L0  rate=$(expect $L0 $S0)  treasury stETH=$T0"
echo "  router residue @start:"; residue

echo
echo "=== A. CONTROL: direct provideLiquidityStEth (Lido submit then approve+provide) ==="
ZERO=0x0000000000000000000000000000000000000000
cast send $STETH 'submit(address)' "$ZERO" --value "$AMT" --private-key "$KDP" --rpc-url "$A" --json >/dev/null 2>&1
SD=$(bal $STETH $KDA); echo "  Lido submit 0.1 ETH -> stETH received = $SD (slippage vs 0.1e18 = $(python3 -c "print(int('$SD')-$AMT)") wei)"
cast send $STETH 'approve(address,uint256)' $ROUTER "$AMT" --private-key "$KDP" --rpc-url "$A" --json >/dev/null 2>&1
Tb=$(bal $STETH $TRE); Sa=$(call $IPT 'totalSupply()(uint256)')
echo -n "  provide -> "; sendx $ROUTER 'provideLiquidityStEth(address,uint256)' $KDA "$AMT" --private-key "$KDP"
IA=$(python3 -c "print(int($(bal $IPT $KDA)))")
Ta=$(bal $STETH $TRE)
echo "  ipstETH minted=$IA  treasuryDelta=$(python3 -c "print(int('$Ta')-int('$Tb'))")  ipToken supplyDelta=$(python3 -c "print(int($(call $IPT 'totalSupply()(uint256)'))-int('$Sa'))")"
echo "  mint per 0.1e18 value = $IA"; residue
tick

echo
echo "=== B. provideLiquidityEth(0.1 ETH), msg.value == ethAmount ==="
Eb=$(cast balance $KEA --rpc-url "$A"); Tb=$(bal $STETH $TRE)
echo -n "  send: "; sendx $ROUTER 'provideLiquidityEth(address,uint256)' $KEA "$AMT" --value "$AMT" --private-key "$KEP"
Ea=$(cast balance $KEA --rpc-url "$A"); Ta=$(bal $STETH $TRE)
IB=$(bal $IPT $KEA)
echo "  ipstETH minted=$IB"
echo "  sender ETH spend net of gas = $(python3 -c "print(int('$Eb')-int('$Ea')-int('$GAS')*int('$GP'))")  (gross $(python3 -c "print(int('$Eb')-int('$Ea'))"), gas $(python3 -c "print(int('$GAS')*int('$GP'))"))"
echo "  treasuryDelta=$(python3 -c "print(int('$Ta')-int('$Tb'))")"; residue
tick

echo
echo "=== C. provideLiquidityEth(0.1 ETH) with msg.value = 0.15 ETH (over-send) ==="
Eb=$(cast balance $KEA --rpc-url "$A")
echo -n "  send: "; sendx $ROUTER 'provideLiquidityEth(address,uint256)' $KEA "$AMT" --value 150000000000000000 --private-key "$KEP"
Ea=$(cast balance $KEA --rpc-url "$A"); IB2=$(bal $IPT $KEA)
echo "  ipstETH minted this call = $(python3 -c "print(int('$IB2')-int('$IB'))")"
echo "  sender ETH spend net of gas = $(python3 -c "print(int('$Eb')-int('$Ea')-int('$GAS')*int('$GP'))")  (expect 1e17 == ethAmount if 0.05 refunded)"
echo "  router ETH after = $(cast balance $ROUTER --rpc-url "$A")"; residue
tick

echo
echo "=== D. provideLiquidityWEth(0.1 WETH), msg.value = 0 ==="
cast send $WETH 'deposit()' --value "$AMT" --private-key "$KWP" --rpc-url "$A" --json >/dev/null 2>&1
echo "  WETH(weth actor)=$(bal $WETH $KWA)"
cast send $WETH 'approve(address,uint256)' $ROUTER "$AMT" --private-key "$KWP" --rpc-url "$A" --json >/dev/null 2>&1
tick   # M-016: separate block timestamps so Lido's contract-share-transfer lock does not fire
Eb=$(cast balance $KWA --rpc-url "$A"); Tb=$(bal $STETH $TRE)
echo -n "  send: "; sendx $ROUTER 'provideLiquidityWEth(address,uint256)' $KWA "$AMT" --private-key "$KWP"
Ea=$(cast balance $KWA --rpc-url "$A"); Ta=$(bal $STETH $TRE); ID=$(bal $IPT $KWA)
echo "  ipstETH minted=$ID"
echo "  sender ETH spend net of gas = $(python3 -c "print(int('$Eb')-int('$Ea')-int('$GAS')*int('$GP'))") (expect 0: value came from WETH)"
echo "  treasuryDelta=$(python3 -c "print(int('$Ta')-int('$Tb'))")"
echo "  WETH allowance caller->router = $(call $WETH 'allowance(address,address)(uint256)' $KWA $ROUTER)"
residue
tick

echo
echo "=== E. provideLiquidityWEth(0.1 WETH) with msg.value = 0.05 ETH (payable path, stray value) ==="
cast send $WETH 'deposit()' --value "$AMT" --private-key "$KWP" --rpc-url "$A" --json >/dev/null 2>&1
cast send $WETH 'approve(address,uint256)' $ROUTER "$AMT" --private-key "$KWP" --rpc-url "$A" --json >/dev/null 2>&1
Eb=$(cast balance $KWA --rpc-url "$A")
echo -n "  send: "; sendx $ROUTER 'provideLiquidityWEth(address,uint256)' $KWA "$AMT" --value 50000000000000000 --private-key "$KWP"
Ea=$(cast balance $KWA --rpc-url "$A"); ID2=$(bal $IPT $KWA)
echo "  ipstETH minted this call = $(python3 -c "print(int('$ID2')-int('$ID'))")"
echo "  sender ETH spend net of gas = $(python3 -c "print(int('$Eb')-int('$Ea')-int('$GAS')*int('$GP'))") (expect 0 if 0.05 refunded)"
echo "  router ETH after = $(cast balance $ROUTER --rpc-url "$A")"; residue
tick

echo
echo "=== F. pre-stranded router stETH captured by the next ETH provider (snapshot/revert) ==="
echo "  router stETH before = $(bal $STETH $ROUTER)  (live-state dust carried by the fork)"
cast send $STETH 'submit(address)' "$ZERO" --value 1000000000000000000 --private-key "$KXP" --rpc-url "$A" --json >/dev/null 2>&1
SNAP=$(rpc evm_snapshot)
cast send $STETH 'transfer(address,uint256)' $ROUTER 1000000000000000000 --private-key "$KXP" --rpc-url "$A" --json >/dev/null 2>&1
echo "  after 1 stETH donation to router: router stETH = $(bal $STETH $ROUTER)"
Lb=$(call $TRE 'getLiquidityPoolBalance()(uint256)'); Sb=$(call $IPT 'totalSupply()(uint256)')
RATE_PRE=$(expect $Lb $Sb)
IF0=$(bal $IPT $KEA)
echo -n "  provide 0.1 ETH: "; sendx $ROUTER 'provideLiquidityEth(address,uint256)' $KEA "$AMT" --value "$AMT" --private-key "$KEP"
IF1=$(bal $IPT $KEA)
CRED=$(python3 -c "print(int('$IF1')-int('$IF0'))")
echo "  ipstETH minted = $CRED   (0.1 ETH alone would mint ~$(expect $AMT $RATE_PRE))"
echo "  implied stETH credited = $(python3 -c "print(int('$CRED')*int('$RATE_PRE')//10**18)") wei  (0.1e18 = value paid, +1.0e18 = the donation)"
echo "  router stETH after = $(bal $STETH $ROUTER)"

echo
echo "=== F2. donated router ETH lets a caller pay less than ethAmount (whole-balance submit) ==="
cast send $ROUTER --value 1000000000000000000 --private-key "$KXP" --rpc-url "$A" --json >/dev/null 2>&1
echo "  after 1 ETH donation to router: router ETH = $(cast balance $ROUTER --rpc-url "$A")"
Eb=$(cast balance $KEA --rpc-url "$A"); IF0=$(bal $IPT $KEA)
echo -n "  provideLiquidityEth(0.1 ETH) with msg.value = 1 wei: "; sendx $ROUTER 'provideLiquidityEth(address,uint256)' $KEA "$AMT" --value 1 --private-key "$KEP"
Ea=$(cast balance $KEA --rpc-url "$A"); IF1=$(bal $IPT $KEA)
echo "  ipstETH minted = $(python3 -c "print(int('$IF1')-int('$IF0'))") (0.1 ETH of credit)"
echo "  caller net ETH change (incl. gas) = $(python3 -c "print(int('$Ea')-int('$Eb')-int('$GAS')*int('$GP'))")  positive => caller was PAID the donor's ETH"
echo "  router ETH after = $(cast balance $ROUTER --rpc-url "$A")"

echo
echo "=== F3. donated router WETH is NOT swept and NOT refunded (stranded) ==="
cast send $WETH 'deposit()' --value 1000000000000000000 --private-key "$KXP" --rpc-url "$A" --json >/dev/null 2>&1
cast send $WETH 'transfer(address,uint256)' $ROUTER 1000000000000000000 --private-key "$KXP" --rpc-url "$A" --json >/dev/null 2>&1
echo "  after 1 WETH donation to router: router WETH = $(bal $WETH $ROUTER)"
cast send $WETH 'deposit()' --value "$AMT" --private-key "$KWP" --rpc-url "$A" --json >/dev/null 2>&1
cast send $WETH 'approve(address,uint256)' $ROUTER "$AMT" --private-key "$KWP" --rpc-url "$A" --json >/dev/null 2>&1
echo -n "  provideLiquidityWEth(0.1): "; sendx $ROUTER 'provideLiquidityWEth(address,uint256)' $KWA "$AMT" --private-key "$KWP"
echo "  router WETH after = $(bal $WETH $ROUTER)  (unchanged => donated WETH is stranded, no sweep path)"
echo "  router ETH after  = $(cast balance $ROUTER --rpc-url "$A")"
rpc evm_revert "$SNAP" >/dev/null; rpc evm_mine >/dev/null
echo "  reverted; router stETH back to $(bal $STETH $ROUTER)"

echo
echo "=== H. SAME-BLOCK control: direct / ETH / WETH provide in ONE block (automine off) ==="
echo "    (removes the vault-fee drift entirely: identical block.timestamp and identical rate)"
cast send $STETH 'submit(address)' "$ZERO" --value "$AMT" --private-key "$KDP" --rpc-url "$A" --json >/dev/null 2>&1
cast send $STETH 'approve(address,uint256)' $ROUTER "$AMT" --private-key "$KDP" --rpc-url "$A" --json >/dev/null 2>&1
cast send $WETH 'deposit()' --value "$AMT" --private-key "$KWP" --rpc-url "$A" --json >/dev/null 2>&1
cast send $WETH 'approve(address,uint256)' $ROUTER "$AMT" --private-key "$KWP" --rpc-url "$A" --json >/dev/null 2>&1
HB=$(bal $IPT $KDA); HD0=$(bal $IPT $KDA); HE0=$(bal $IPT $KEA); HW0=$(bal $IPT $KWA)
LHb=$(call $TRE 'getLiquidityPoolBalance()(uint256)'); SHb=$(call $IPT 'totalSupply()(uint256)')
rpc evm_setAutomine false >/dev/null
TX1=$(cast send $ROUTER 'provideLiquidityStEth(address,uint256)' $KDA "$AMT" --private-key "$KDP" --rpc-url "$A" --async)
TX2=$(cast send $ROUTER 'provideLiquidityEth(address,uint256)' $KEA "$AMT" --value "$AMT" --private-key "$KEP" --rpc-url "$A" --async)
TX3=$(cast send $ROUTER 'provideLiquidityWEth(address,uint256)' $KWA "$AMT" --private-key "$KWP" --rpc-url "$A" --async)
echo "  pending txs: $TX1 $TX2 $TX3"
rpc evm_mine >/dev/null
rpc evm_setAutomine true >/dev/null
BN=$(cast block-number --rpc-url "$A"); TS=$(cast block --rpc-url "$A" latest --json | jq -r '.timestamp')
MA=$(python3 -c "print(int($(bal $IPT $KDA))-int('$HD0'))")
MB=$(python3 -c "print(int($(bal $IPT $KEA))-int('$HE0'))")
MD=$(python3 -c "print(int($(bal $IPT $KWA))-int('$HW0'))")
RATE_H=$(expect $LHb $SHb)
echo "  block=$BN timestamp=$TS  rate(pre-block)=$RATE_H"
echo "  direct provideLiquidityStEth minted = $MA   (expect $(expect $AMT $RATE_H))"
echo "  ETH    provideLiquidityEth    minted = $MB   (expect $(expect $(python3 -c "print($AMT+1)") $RATE_H), +1 wei recycled dust)"
echo "  WETH   provideLiquidityWEth   minted = $MD   (same expectation)"
echo "  spread ETH-vs-direct = $(python3 -c "print($MB-$MA)") wei ; WETH-vs-ETH = $(python3 -c "print($MD-$MB)") wei"
echo "  router residue after same-block batch:"; residue

echo
echo "=== G. fresh pool pin (drift check) ==="
SP=$(call $IPT 'totalSupply()(uint256)'); LP=$(call $TRE 'getLiquidityPoolBalance()(uint256)')
DP=$(call $AM 'maxWithdraw(address)(uint256)' $TRE); TP=$(bal $STETH $TRE)
echo "  block=$(cast block-number --rpc-url "$A") ipstETH supply=$SP LP=$LP rate=$(expect $LP $SP)"
echo "  treasury stETH=$TP AM.maxWithdraw=$DP assets=$(python3 -c "print(int('$TP')+int('$DP'))") coverage=$(python3 -c "print(f'{(int('$TP')+int('$DP'))/int('$LP'):.9f}')")"
echo "  router residue @end:"; residue
echo
echo "### DONE (fork only, no mainnet tx)"
