#!/usr/bin/env bash
# Read-only probe: msg.value handling on non-ETH weETH provide paths.
#   A : provideLiquidity(weETH, WETH,  P1, 0.1e18) + msg.value 0.05  -> refund?
#   B : provideLiquidity(weETH, weETH, P2, w)      + msg.value 0.05  -> refund?
#   B2: same but beneficiary = BEN (third party)                     -> who gets the refund?
#   C : provideLiquidity(weETH, ETH,   P1, 0.1e18) + msg.value 0.15  -> must revert
# Local anvil fork only. No mainnet transaction is ever sent.
#
# IMPORTANT: anvil's default accounts carry EIP-7702 delegation on mainnet
# (code 0xef0100<delegate>) and that delegate sweeps ETH sent to them, which makes
# ETH-delta measurements meaningless. This probe uses fresh random keys funded via
# anvil_setBalance + impersonation instead.
set -u
export PATH="$HOME/.foundry/bin:$PATH"
RPC="${RPC:-https://ethereum-rpc.publicnode.com}"
LOCAL=http://127.0.0.1:8545
PIN=$(cast block-number --rpc-url "$RPC")

ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
WEETH=0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee
EETH=0x35fA164735182de50811E8e2E824cFb9B6118ac2
WETH=0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2
EETH_POOL=0x308861A430be4cce5502d0A12724771Fc6DaF216
IPWEETH=0xaC5B04988BC71bEE96f8D93040777Db3ef166125

AMT=100000000000000000
EXTRA=50000000000000000

echo "RPC=$RPC pin=$PIN"
anvil --fork-url "$RPC" --fork-block-number "$PIN" --port 8545 --silent &
APID=$!
trap 'kill $APID 2>/dev/null' EXIT
for i in $(seq 1 60); do cast chain-id --rpc-url "$LOCAL" >/dev/null 2>&1 && break; sleep 1; done

newacct() { cast wallet new | awk '/Address:/{a=$2} /Private key:/{k=$3} END{print a, k}'; }
read -r P1 K1 <<<"$(newacct)"
read -r P2 K2 <<<"$(newacct)"
read -r BEN _ <<<"$(newacct)"
for a in "$P1" "$P2"; do
  cast rpc --rpc-url "$LOCAL" anvil_setBalance "$a" 0x21e19e0c9bab2400000 >/dev/null
  cast rpc --rpc-url "$LOCAL" anvil_impersonateAccount "$a" >/dev/null
done
echo "P1=$P1"
echo "P2=$P2"
echo "BEN=$BEN (unfunded third party)"
echo "code(P1)=$(cast code "$P1" --rpc-url "$LOCAL")  code(BEN)=$(cast code "$BEN" --rpc-url "$LOCAL")"

bal() { cast call --json --rpc-url "$LOCAL" "$1" "balanceOf(address)(uint256)" "$2" | jq -r '.[0]'; }
tick() { local ts; ts=$(( $(cast block --rpc-url "$LOCAL" latest --json | jq -r '.timestamp') + 12 )); cast rpc --rpc-url "$LOCAL" evm_setNextBlockTimestamp "$ts" >/dev/null; cast rpc --rpc-url "$LOCAL" evm_mine >/dev/null; }
recon() {
  python3 - "$1" "$2" "$3" "$4" <<'PY'
import sys,json
def dec(x): return int(x,16) if str(x).lower().startswith("0x") else int(x)
label,before,after,rcpt=sys.argv[1],dec(sys.argv[2]),dec(sys.argv[3]),json.loads(sys.argv[4])
fee=dec(rcpt['gasUsed'])*dec(rcpt['effectiveGasPrice'])
delta=after-before
print(f"  {label}: delta={delta}  gas_fee={fee}  value_kept={-(delta+fee)}")
PY
}

echo
echo "== A. WETH path, msg.value = 0.05, beneficiary = msg.sender =="
cast send --rpc-url "$LOCAL" --private-key "$K1" "$WETH" "deposit()" --value "$AMT" >/dev/null 2>&1
cast send --rpc-url "$LOCAL" --private-key "$K1" "$WETH" "approve(address,uint256)" "$ROUTER" "$AMT" >/dev/null 2>&1
B=$(cast balance --rpc-url "$LOCAL" "$P1")
R=$(cast send --rpc-url "$LOCAL" --private-key "$K1" --json "$ROUTER" "provideLiquidity(address,address,address,uint256)" "$WEETH" "$WETH" "$P1" "$AMT" --value "$EXTRA")
echo "  $R" | jq -c '{status,gasUsed,effectiveGasPrice}'
recon "A(WETH +0.05 value)" "$B" "$(cast balance --rpc-url "$LOCAL" "$P1")" "$R"
echo "  ipweETH(P1)=$(bal "$IPWEETH" "$P1") routerETH=$(cast balance --rpc-url "$LOCAL" "$ROUTER") routerWETH=$(bal "$WETH" "$ROUTER")"
tick

echo
echo "== B. weETH path, msg.value = 0.05, beneficiary = msg.sender =="
cast send --rpc-url "$LOCAL" --private-key "$K2" "$EETH_POOL" "deposit(address)" "$P2" --value "$AMT" >/dev/null 2>&1
E=$(bal "$EETH" "$P2")
cast send --rpc-url "$LOCAL" --private-key "$K2" "$EETH" "approve(address,uint256)" "$WEETH" "$E" >/dev/null 2>&1
cast send --rpc-url "$LOCAL" --private-key "$K2" "$WEETH" "wrap(uint256)" "$E" >/dev/null 2>&1
W=$(bal "$WEETH" "$P2")
cast send --rpc-url "$LOCAL" --private-key "$K2" "$WEETH" "approve(address,uint256)" "$ROUTER" "$W" >/dev/null 2>&1
B=$(cast balance --rpc-url "$LOCAL" "$P2")
R=$(cast send --rpc-url "$LOCAL" --private-key "$K2" --json "$ROUTER" "provideLiquidity(address,address,address,uint256)" "$WEETH" "$WEETH" "$P2" "$W" --value "$EXTRA")
echo "  $R" | jq -c '{status,gasUsed,effectiveGasPrice}'
recon "B(weETH +0.05 value)" "$B" "$(cast balance --rpc-url "$LOCAL" "$P2")" "$R"
echo "  ipweETH(P2)=$(bal "$IPWEETH" "$P2") routerETH=$(cast balance --rpc-url "$LOCAL" "$ROUTER")"
tick

echo
echo "== B2. weETH path, beneficiary = third party, msg.value = 0.05 =="
cast send --rpc-url "$LOCAL" --private-key "$K2" "$EETH_POOL" "deposit(address)" "$P2" --value "$AMT" >/dev/null 2>&1
E=$(bal "$EETH" "$P2")
cast send --rpc-url "$LOCAL" --private-key "$K2" "$EETH" "approve(address,uint256)" "$WEETH" "$E" >/dev/null 2>&1
cast send --rpc-url "$LOCAL" --private-key "$K2" "$WEETH" "wrap(uint256)" "$E" >/dev/null 2>&1
W=$(bal "$WEETH" "$P2")
cast send --rpc-url "$LOCAL" --private-key "$K2" "$WEETH" "approve(address,uint256)" "$ROUTER" "$W" >/dev/null 2>&1
B2=$(cast balance --rpc-url "$LOCAL" "$P2"); BB=$(cast balance --rpc-url "$LOCAL" "$BEN")
R=$(cast send --rpc-url "$LOCAL" --private-key "$K2" --json "$ROUTER" "provideLiquidity(address,address,address,uint256)" "$WEETH" "$WEETH" "$BEN" "$W" --value "$EXTRA")
echo "  $R" | jq -c '{status,gasUsed,effectiveGasPrice}'
echo "  BEN ETH delta = $(( $(cast balance --rpc-url "$LOCAL" "$BEN") - BB ))  (expect 0: refund -> msg.sender)"
echo "  BEN ipweETH   = $(bal "$IPWEETH" "$BEN")"
recon "B2(weETH beneficiary=BEN +0.05)" "$B2" "$(cast balance --rpc-url "$LOCAL" "$P2")" "$R"
tick

echo
echo "== C. ETH path, msg.value 0.15 for amount 0.1 (must revert) =="
OUT=$(cast send --rpc-url "$LOCAL" --private-key "$K1" --json "$ROUTER" "provideLiquidity(address,address,address,uint256)" "$WEETH" 0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE "$P1" "$AMT" --value "$((AMT+EXTRA))" 2>&1 | tail -1)
echo "  ${OUT:0:300}"
echo "  router ETH after = $(cast balance --rpc-url "$LOCAL" "$ROUTER")"

echo
echo "== D. residue table =="
echo "  router ETH=$(cast balance --rpc-url "$LOCAL" "$ROUTER") WETH=$(bal "$WETH" "$ROUTER") eETH=$(bal "$EETH" "$ROUTER") weETH=$(bal "$WEETH" "$ROUTER")"
echo "  eETH allowance router->weETH = $(cast call --json --rpc-url "$LOCAL" "$EETH" 'allowance(address,address)(uint256)' "$ROUTER" "$WEETH" | jq -r '.[0]')"
echo "  WETH allowance P1->router    = $(cast call --json --rpc-url "$LOCAL" "$WETH" 'allowance(address,address)(uint256)' "$P1" "$ROUTER" | jq -r '.[0]')"
