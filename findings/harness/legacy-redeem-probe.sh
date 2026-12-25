#!/usr/bin/env bash
# s2t_legacy_redeem — READ-ONLY fork measurement of a legacy (USDC/USDT) LP exit.
# anvil fork of mainnet at a pinned block; every tx is local, nothing is broadcast.
# usage: bash legacy-redeem-probe.sh [pin-block] [outdir]
set -uo pipefail
export PATH="$HOME/.foundry/bin:$PATH"
RPC="${RPC:-https://ethereum-rpc.publicnode.com}"
PIN="${1:-26704379}"
OUT="${2:-$(dirname "$0")/../snapshots/$(date -u +%Y%m%dT%H%M%SZ)}"
PORT="${PORT:-8549}"
FORK="http://127.0.0.1:$PORT"
mkdir -p "$OUT"

ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
USDC=0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
USDT=0xdAC17F958D2ee523a2206206994597C13D831ec7
T_USDC=0x137000352B4ed784e8fa8815d225c713AB2e7Dc9
T_USDT=0x28BC58e600eF718B9E97d294098abecb8c96b687
S_USDC=0xB3d1c1aB4D30800162da40eb18B3024154924ba5
S_USDT=0x364f116352EB95033D73822bA81257B8c1f5B1CE
IP_USDC=0x7c0e72f431FD69560D951e4C04A4de3657621a88
IP_USDT=0x9Bd2177027edEE300DC9F1fb88F24DB6e5e1edC6
AM_USDC=0x43Ee0243eA8CF02f7087d8B16C8D2007CC9c7cA2
AM_USDT=0xAbAb980f0eCB232D52f422C6B68D25C3d0c18E3e

start_anvil() {
  pkill -f "anvil.*--port $PORT" 2>/dev/null
  sleep 1
  anvil --fork-url "$RPC" --fork-block-number "$PIN" --port "$PORT" --chain-id 1 \
        --no-request-size-limit > "$OUT/anvil.log" 2>&1 &
  for _ in $(seq 1 40); do
    cast chain-id --rpc-url "$FORK" >/dev/null 2>&1 && return 0
    sleep 1
  done
  echo "anvil failed to start"; tail -5 "$OUT/anvil.log"; return 1
}

c()  { local to=$1 f=$2; shift 2; cast call "$to" "$f" "$@" --rpc-url "$FORK" 2>&1 | tr '\n' ' '; }
n()  { grep -oE '^[0-9]+' <<<"$1" | head -1; }
snap() { cast rpc evm_snapshot --rpc-url "$FORK" | tr -d '"'; }
rev()  { cast rpc evm_revert "$1" --rpc-url "$FORK" >/dev/null; }

# state of one pool: label treasury/token/ipToken/storage/AM
state() {
  local L=$1 T=$2 K=$3 IP=$4 S=$5 AM=$6
  local sup bal_tok bal_router am_mw am_ta ext
  sup=$(n "$(c "$IP" 'totalSupply()(uint256)')")
  bal_tok=$(n "$(c "$K" 'balanceOf(address)(uint256)' "$T")")
  bal_router=$(n "$(c "$K" 'balanceOf(address)(uint256)' "$ROUTER")")
  am_mw=$(n "$(c "$AM" 'maxWithdraw(address)(uint256)' "$T")")
  am_ta=$(n "$(c "$AM" 'totalAssets()(uint256)')")
  ext=$(c "$S" 'getExtendedBalance()((uint256,uint256,uint256,uint256,uint256,uint256))')
  echo "  $L supply=$sup float=$bal_tok router=$bal_router am_maxWithdraw=$am_mw am_totalAssets=$am_ta"
  echo "  $L stored=$ext"
}

echo "# pin=$PIN rpc=$RPC fork=$FORK"
start_anvil || exit 1
echo "## pre-state"
state USDC "$T_USDC" "$USDC" "$IP_USDC" "$S_USDC" "$AM_USDC"
state USDT "$T_USDT" "$USDT" "$IP_USDT" "$S_USDT" "$AM_USDT"
echo "## lens accrued"
echo "  USDC getAmmBalance=$(c "$ROUTER" 'getAmmBalance(address)((uint256,uint256,uint256,uint256))' "$USDC")"
echo "  USDT getAmmBalance=$(c "$ROUTER" 'getAmmBalance(address)((uint256,uint256,uint256,uint256))' "$USDT")"

# drift control: one empty block
D0=$(n "$(c "$AM_USDC" 'maxWithdraw(address)(uint256)' "$T_USDC")")
cast rpc evm_mine --rpc-url "$FORK" >/dev/null
D1=$(n "$(c "$AM_USDC" 'maxWithdraw(address)(uint256)' "$T_USDC")")
echo "## drift control (1 empty block) USDC am_maxWithdraw $D0 -> $D1 delta=$((D1-D0))"

run_case() {   # label pool_token ip_token treasury am beneficiary amount selector
  local L=$1 K=$2 IP=$3 T=$4 AM=$5 B=$6 AMT=$7 SEL=$8 S=$9
  echo "## CASE $L beneficiary=$B amount=$AMT"
  local s; s=$(snap)
  cast rpc anvil_setBalance "$B" 0x8ac7230489e80000 --rpc-url "$FORK" >/dev/null
  cast rpc anvil_impersonateAccount "$B" --rpc-url "$FORK" >/dev/null
  local ipb0 tokb0 f0 mw0 sup0
  ipb0=$(n "$(c "$IP" 'balanceOf(address)(uint256)' "$B")")
  [ "$AMT" = "MAX" ] && AMT=$ipb0
  tokb0=$(n "$(c "$K" 'balanceOf(address)(uint256)' "$B")")
  f0=$(n "$(c "$K" 'balanceOf(address)(uint256)' "$T")")
  mw0=$(n "$(c "$AM" 'maxWithdraw(address)(uint256)' "$T")")
  sup0=$(n "$(c "$IP" 'totalSupply()(uint256)')")
  local outp
  outp=$(cast send "$ROUTER" "$SEL" "$B" "$AMT" --from "$B" --unlocked --gas-limit 3000000 \
          --json --rpc-url "$FORK" 2>&1)
  local st txh; st=$(grep -oE '"status":"0x[0-9a-f]+"' <<<"$outp" | head -1); txh=$(grep -oE '"transactionHash":"0x[0-9a-f]+"' <<<"$outp" | head -1)
  echo "  send: status=$st $txh"
  [ -n "$txh" ] && grep -oE '"(transactionHash|blockNumber|gasUsed)":"[^"]*"' <<<"$outp" | tr '\n' ' ' && echo
  echo "  ipToken $ipb0 -> $(n "$(c "$IP" 'balanceOf(address)(uint256)' "$B")") (supply $sup0 -> $(n "$(c "$IP" 'totalSupply()(uint256)')"))"
  echo "  beneficiary token $tokb0 -> $(n "$(c "$K" 'balanceOf(address)(uint256)' "$B")")"
  echo "  treasury float $f0 -> $(n "$(c "$K" 'balanceOf(address)(uint256)' "$T")")"
  echo "  AM maxWithdraw $mw0 -> $(n "$(c "$AM" 'maxWithdraw(address)(uint256)' "$T")")"
  echo "  router token balance=$(n "$(c "$K" 'balanceOf(address)(uint256)' "$ROUTER")")"
  echo "  stored after=$(c "$S" 'getExtendedBalance()((uint256,uint256,uint256,uint256,uint256,uint256))')"
  echo "  lens after=$(c "$ROUTER" 'getAmmBalance(address)((uint256,uint256,uint256,uint256))' "$K")"
  rev "$s" >/dev/null
  cast rpc anvil_stopImpersonatingAccount "$B" --rpc-url "$FORK" >/dev/null 2>&1
}

# Case A: whole position of the largest ipUSDC holder (EIP-7702 EOA, 49,110 ipUSDC)
run_case USDC-full "$USDC" "$IP_USDC" "$T_USDC" "$AM_USDC" \
  0x9c7689d597869665816d453219615eaa10536005 MAX \
  "redeemFromAmmPoolUsdc(address,uint256)" "$S_USDC"
# Case B: small EOA holder (998.86 ipUSDC), payout below the treasury float
run_case USDC-small "$USDC" "$IP_USDC" "$T_USDC" "$AM_USDC" \
  0xd320f94e6395a71dfa2f6191a4d78e0ed37108ce MAX \
  "redeemFromAmmPoolUsdc(address,uint256)" "$S_USDC"
# Case C: whole position of the largest ipUSDT holder (contract, 10,508 ipUSDT)
run_case USDT-full "$USDT" "$IP_USDT" "$T_USDT" "$AM_USDT" \
  0xcc3fc4c9ba7f8b8aa433bc586d390a70560ff366 MAX \
  "redeemFromAmmPoolUsdt(address,uint256)" "$S_USDT"

echo "## done"
