#!/usr/bin/env bash
# One standing-watch tick: every per-tick invariant in one snapshot dir, with a one-line verdict.
#
# Read-only by construction: the harnesses it calls use eth_call / eth_getCode / eth_getStorageAt /
# eth_getBlockByNumber only. No transaction, no fork, no gate operation.
#
#   findings/harness/standing-watch.sh [label]
#
# Output: findings/snapshots/watch-<label>-<UTC>/{impl,wiring,pause,soap4,emergency}.* + SUMMARY.txt
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1

LABEL="${1:-s58}"
STAMP="$(date -u +%Y%m%dT%H%MZ)"
DIR="findings/snapshots/watch-${LABEL}-${STAMP}"
mkdir -p "$DIR"
export RPC="${NYX_RPC_OVERRIDE:-https://eth.drpc.org}"
export NYX_RPC="$RPC"
echo "# standing watch $LABEL $STAMP rpc=$RPC" | tee "$DIR/SUMMARY.txt"

python3 findings/harness/upgrade-watch-pin.py            > "$DIR/impl.txt"    2>&1; echo "impl    rc=$?" >> "$DIR/SUMMARY.txt"
python3 findings/harness/wiring-watch-pin.py             > "$DIR/wiring.txt"  2>&1; echo "wiring  rc=$?" >> "$DIR/SUMMARY.txt"
python3 findings/harness/full-pause-census.py latest     > "$DIR/pause.txt"   2>&1; echo "pause   rc=$?" >> "$DIR/SUMMARY.txt"
NYX_OUT="$DIR/soap4.json" python3 findings/harness/head-soap-four-pool.py latest 2 > "$DIR/soap4.txt" 2>&1
echo "soap    rc=$?" >> "$DIR/SUMMARY.txt"
NYX_OUT="$DIR/emergency.json" python3 findings/harness/emergency-close-branch.py > "$DIR/emergency.txt" 2>&1
echo "emerg   rc=$?" >> "$DIR/SUMMARY.txt"

IMPL_DRIFT=$(grep -c 'CHANGED' "$DIR/impl.txt")
SOAP_NONZERO=$(grep -c '   soap        = [^0]' "$DIR/soap4.txt")
DRATE_BAD=$(grep -c 'MISMATCH' "$DIR/soap4.txt")
PAUSE_DISAGREE=$(grep -c 'DISAGREE' "$DIR/pause.txt")
EMERG_NOT_OWNER=$(grep -E '^   router .*emergencyCloseSwaps' "$DIR/emergency.txt" | grep -vc 'IPOR_014')
WIRING_DRIFT=$(grep -c 'CHANGED' "$DIR/wiring.txt")

{
  echo "WATCH $(grep -m1 '^# block=' "$DIR/emergency.txt" | sed 's/# block=//;s/ .*//') | impl_drift=$IMPL_DRIFT wiring_drift=$WIRING_DRIFT soap_nonzero=$SOAP_NONZERO dRate_bad=$DRATE_BAD pause_disagree=$PAUSE_DISAGREE emerg_not_owner=$EMERG_NOT_OWNER"
  grep -m1 '^\[B\] four-pool drift pin' -A5 "$DIR/impl.txt" | tail -5
  grep -m1 'SUMMARY' "$DIR/pause.txt"
  grep -m1 'WIRING' "$DIR/wiring.txt"
} >> "$DIR/SUMMARY.txt"
cat "$DIR/SUMMARY.txt"
