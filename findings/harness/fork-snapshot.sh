#!/usr/bin/env bash
# IPOR fork harness: read-only snapshot + accounting invariant probe.
# Starts an anvil fork of mainnet, probes deployed AmmStorage/AmmTreasury read surface,
# then checks: assets held == sum of recorded buckets (delta = unexplained funds).
# Usage: RPC=https://ethereum-rpc.publicnode.com ./fork-snapshot.sh [outdir]
set -uo pipefail

RPC="${RPC:-https://ethereum-rpc.publicnode.com}"
PORT="${PORT:-8545}"
OUT="${1:-$(dirname "$0")/../snapshots/$(date -u +%Y%m%dT%H%M%SZ)}"
FOUNDRY_BIN="${FOUNDRY_BIN:-$HOME/.foundry/bin}"
CAST="$FOUNDRY_BIN/cast"
ANVIL="$FOUNDRY_BIN/anvil"
mkdir -p "$OUT"

ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
declare -A STORAGE=(
  [usdc]=0xB3d1c1aB4D30800162da40eb18B3024154924ba5
  [usdt]=0x364f116352EB95033D73822bA81257B8c1f5B1CE
  [weeth]=0x77Fe3a8E8d1d73Df54Ca07674Bf1bD6C5841e3b5
)
declare -A TREASURY=(
  [usdc]=0x137000352B4ed784e8fa8815d225c713AB2e7Dc9
  [usdt]=0x28BC58e600eF718B9E97d294098abecb8c96b687
  [eth]=0x63395EDAF74a80aa1155dB7Cd9BBA976a88DeE4E
  [weeth]=0xcC2fF2D38666723ea56c122097F6215B90d74196
)
declare -A TOKEN=(
  [usdc]=0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48
  [usdt]=0xdAC17F958D2ee523a2206206994597C13D831ec7
  [weeth]=0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee
)

"$ANVIL" --fork-url "$RPC" --port "$PORT" --silent >"$OUT/anvil.log" 2>&1 &
ANVIL_PID=$!
trap 'kill $ANVIL_PID 2>/dev/null' EXIT
for _ in $(seq 1 40); do
  "$CAST" block-number --rpc-url "http://127.0.0.1:$PORT" >/dev/null 2>&1 && break
  sleep 1
done
RPC_LOCAL="http://127.0.0.1:$PORT"
BLOCK=$("$CAST" block-number --rpc-url "$RPC_LOCAL")
echo "{\"rpc\":\"$RPC\",\"fork_block\":$BLOCK}" > "$OUT/meta.json"
echo "fork block: $BLOCK"

probe() { # label addr sig [args...]
  local label=$1 addr=$2 sig=$3; shift 3
  local out
  out=$("$CAST" call "$addr" "$sig" "$@" --rpc-url "$RPC_LOCAL" 2>&1)
  if [[ $? -ne 0 ]]; then echo "$label|$addr|$sig|REVERT:$(echo "$out" | head -1)"; else echo "$label|$addr|$sig|$out"; fi
}

{
  probe router_version "$ROUTER" "getVersion()(uint256)"
  for pool in usdc usdt weeth; do
    s=${STORAGE[$pool]}
    probe "${pool}_storage_version"    "$s" "getVersion()(uint256)"
    probe "${pool}_last_swap_id"       "$s" "getLastSwapId()(uint256)"
    probe "${pool}_balance"            "$s" "getBalance()((uint256,uint256,uint256,uint256))"
    probe "${pool}_extended_balance"   "$s" "getExtendedBalance()((uint256,uint256,uint256,uint256,uint256,uint256))"
    probe "${pool}_balances_open_swap" "$s" "getBalancesForOpenSwap()((uint256,uint256,uint256,uint256,uint256))"
    probe "${pool}_soap_indicators"    "$s" "getSoapIndicators()((uint256,uint256,uint256,uint256))"
  done
  for pool in usdc usdt eth weeth; do
    t=${TREASURY[$pool]}
    probe "${pool}_treasury_version" "$t" "getVersion()(uint256)"
    tok=${TOKEN[$pool]:-}
    if [[ -n $tok ]]; then probe "${pool}_token_bal_of_treasury" "$tok" "balanceOf(address)(uint256)" "$t"; fi
  done
} | tee "$OUT/probe.raw"

python3 - "$OUT" <<'PY'
import json, re, sys, os
out = sys.argv[1]
rows = [l.rstrip("\n").split("|") for l in open(os.path.join(out, "probe.raw")) if l.strip()]
data = {r[0]: r[3] for r in rows if len(r) == 4}
def ints(v):
    # cast prints "123 [1.23e2]" annotations; strip them before parsing
    if not v or v.startswith("REVERT"):
        return None
    return [int(x) for x in re.findall(r"\d+", re.sub(r"\[[^\]]*\]", "", v))]
snap = {"fork_block": json.load(open(os.path.join(out, "meta.json")))["fork_block"], "raw": data, "invariant": {}}
for pool in ("usdc", "usdt", "weeth"):
    eb = ints(data.get(f"{pool}_extended_balance"))
    tb = ints(data.get(f"{pool}_token_bal_of_treasury"))
    if not eb or not tb:
        snap["invariant"][pool] = {"status": "UNMEASURED", "reason": "probe reverted or empty"}
        continue
    cp, cr, lp, vault, pub, tre = eb
    buckets = cp + cr + lp + vault + pub + tre
    held = tb[0]
    snap["invariant"][pool] = {
        "status": "MEASURED",
        "held_raw": held,
        "buckets_sum_raw": buckets,
        "delta_raw": held - buckets,
        "note": "held=token.balanceOf(treasury); buckets=collatPF+collatRF+liquidity+vault+pubFee+treasury",
    }
json.dump(snap, open(os.path.join(out, "snapshot.json"), "w"), indent=2)
print(json.dumps(snap["invariant"], indent=2))
PY
echo "written: $OUT"
