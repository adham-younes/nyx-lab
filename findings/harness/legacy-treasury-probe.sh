#!/usr/bin/env bash
# s2o_legacy_treasury_static — READ-ONLY probe of the legacy USDC/USDT pool contracts.
# Only eth_call / eth_getBalance against a public RPC. No transaction is signed or sent.
# usage: bash legacy-treasury-probe.sh [pin-block] [outdir]
set -u
export PATH="$HOME/.foundry/bin:$PATH"
RPC="${RPC:-https://ethereum-rpc.publicnode.com}"
PIN="${1:-}"
OUT="${2:-$(dirname "$0")/../snapshots/$(date -u +%Y%m%dT%H%M%SZ)}"
mkdir -p "$OUT"
BLKARG=""; [ -n "$PIN" ] && BLKARG="--block $PIN"

ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
USDC=0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
USDT=0xdAC17F958D2ee523a2206206994597C13D831ec7
declare -A TRE=(
  [USDC]=0x137000352B4ed784e8fa8815d225c713AB2e7Dc9
  [USDT]=0x28BC58e600eF718B9E97d294098abecb8c96b687
)
declare -A STO=(
  [USDC]=0xB3d1c1aB4D30800162da40eb18B3024154924ba5
  [USDT]=0x364f116352EB95033D73822bA81257B8c1f5B1CE
)
declare -A TOK=(
  [USDC]=$USDC
  [USDT]=$USDT
)

c() { local t=$1 f=$2; shift 2; cast call "$t" "$f" "$@" $BLKARG --rpc-url "$RPC" 2>&1 | tr '\n' ' '; }

echo "# pin: ${PIN:-latest}  rpc: $RPC"
echo "# router.getVersion: $(c $ROUTER 'getVersion()(uint256)')"
for A in USDC USDT; do
  T=${TRE[$A]}; S=${STO[$A]}; K=${TOK[$A]}
  echo "=== $A ==="
  echo "treasury        = $T"
  echo "storage         = $S"
  echo "token           = $K"
  echo "storage.getVersion              : $(c $S 'getVersion()(uint256)')"
  echo "storage.getConfiguration        : $(c $S 'getConfiguration()(address,address)')"
  echo "treasury.getVersion             : $(c $T 'getVersion()(uint256)')"
  echo "treasury.getConfiguration       : $(c $T 'getConfiguration()(address,uint256,address,address,address)')"
  echo "storage.getBalance              : $(c $S 'getBalance()((uint256,uint256,uint256,uint256))')"
  echo "storage.getExtendedBalance      : $(c $S 'getExtendedBalance()((uint256,uint256,uint256,uint256,uint256,uint256))')"
  echo "storage.getSoapIndicators       : $(c $S 'getSoapIndicators()((uint256,uint256,uint256,uint256,uint256),(uint256,uint256,uint256,uint256,uint256))')"
  echo "storage.owner                   : $(c $S 'owner()(address)')"
  echo "treasury.owner                  : $(c $T 'owner()(address)')"
  echo "treasury.paused                 : $(c $T 'paused()(bool)')"
  echo "storage.paused                  : $(c $S 'paused()(bool)')"
  echo "token.balanceOf(treasury)       : $(c $K 'balanceOf(address)(uint256)' $T)"
  echo "token.balanceOf(storage)        : $(c $K 'balanceOf(address)(uint256)' $S)"
  echo "token.balanceOf(router)         : $(c $K 'balanceOf(address)(uint256)' $ROUTER)"
  echo "token.allowance(treasury,router): $(c $K 'allowance(address,address)(uint256)' $T $ROUTER)"
  AM=$(cast call $T 'getConfiguration()(address,uint256,address,address,address)' $BLKARG --rpc-url "$RPC" 2>/dev/null | sed -n '4p')
  echo "AM (from treasury config)       = $AM"
  if [ -n "$AM" ] && [ "$AM" != "0x0000000000000000000000000000000000000000" ]; then
    echo "AM.asset                        : $(c $AM 'asset()(address)')"
    echo "AM.totalAssets                  : $(c $AM 'totalAssets()(uint256)')"
    echo "AM.totalSupply                  : $(c $AM 'totalSupply()(uint256)')"
    echo "AM.balanceOf(treasury) shares   : $(c $AM 'balanceOf(address)(uint256)' $T)"
    echo "AM.maxWithdraw(treasury) assets : $(c $AM 'maxWithdraw(address)(uint256)' $T)"
    echo "AM.maxDeposit(treasury) assets  : $(c $AM 'maxDeposit(address)(uint256)' $T)"
    echo "AM.paused?                      : $(c $AM 'paused()(bool)')"
  fi
done
