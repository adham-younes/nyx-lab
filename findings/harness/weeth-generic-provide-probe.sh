#!/usr/bin/env bash
# Read-only probe: does the weETH generic provideLiquidity(eth) credit the router's WHOLE eETH claim?
# Local anvil fork only. No mainnet transaction is ever sent.
set -u
export PATH="$HOME/.foundry/bin:$PATH"
RPC="${RPC:-https://ethereum-rpc.publicnode.com}"
PIN=$(cast block-number --rpc-url "$RPC")
ROUTER=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
WEETH=0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee
EETH=0x35fA164735182de50811E8e2E824cFb9B6118ac2
EETH_POOL=0x308861A430be4cce5502d0A12724771Fc6DaF216
IPWEETH=0xaC5B04988BC71bEE96f8D93040777Db3ef166125
A=0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266   # anvil acct0
B=0x70997970C51812dc3A010C7d01b50e0d17dc79C8   # anvil acct1

echo "RPC=$RPC pin=$PIN"
anvil --fork-url "$RPC" --fork-block-number "$PIN" --port 8545 --silent &
APID=$!
trap 'kill $APID 2>/dev/null' EXIT
for i in $(seq 1 40); do cast chain-id --rpc-url http://127.0.0.1:8545 >/dev/null 2>&1 && break; sleep 1; done

# 1. baseline: B provides 0.1 ETH through the router generic path
cast send --rpc-url http://127.0.0.1:8545 --unlocked --from "$B" "$ROUTER" \
  "provideLiquidity(address,address,address,uint256)" "$WEETH" 0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE "$B" 100000000000000000 \
  --value 100000000000000000 >/dev/null 2>&1 && echo "baseline provide: OK" || echo "baseline provide: FAILED"
BASE=$(cast call --json --rpc-url http://127.0.0.1:8545 "$IPWEETH" "balanceOf(address)(uint256)" "$B" | jq -r ".[0]")
echo "ipweETH(B) after 0.1 ETH provide = $BASE"

# 2. strand eETH in the router: A deposits 1 ETH into ether.fi, then transfers the eETH to the router
cast send --rpc-url http://127.0.0.1:8545 --unlocked --from "$A" "$EETH_POOL" "deposit(address)" "$A" \
  --value 1000000000000000000 >/dev/null 2>&1 && echo "eeth deposit: OK" || echo "eeth deposit: FAILED"
EETH_BAL=$(cast call --json --rpc-url http://127.0.0.1:8545 "$EETH" "balanceOf(address)(uint256)" "$A" | jq -r ".[0]")
echo "eETH(A) = $EETH_BAL"
cast send --rpc-url http://127.0.0.1:8545 --unlocked --from "$A" "$EETH" "transfer(address,uint256)" "$ROUTER" "$((EETH_BAL - 1000000000))" >/dev/null 2>&1 \
  && echo "eETH donation to router: OK" || echo "eETH donation to router: FAILED"
echo "router eETH after donation = $(cast call --json --rpc-url http://127.0.0.1:8545 "$EETH" 'balanceOf(address)(uint256)' "$ROUTER" | jq -r ".[0]")"

# 3. second 0.1 ETH provide by B: does it capture the stranded eETH?
cast send --rpc-url http://127.0.0.1:8545 --unlocked --from "$B" "$ROUTER" \
  "provideLiquidity(address,address,address,uint256)" "$WEETH" 0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE "$B" 100000000000000000 \
  --value 100000000000000000 >/dev/null 2>&1 && echo "second provide: OK" || echo "second provide: FAILED"
AFTER=$(cast call --json --rpc-url http://127.0.0.1:8545 "$IPWEETH" "balanceOf(address)(uint256)" "$B" | jq -r ".[0]")
echo "ipweETH(B) after second 0.1 ETH provide = $AFTER"
echo "delta minted for the same 0.1 ETH = $((AFTER - BASE)) wei ipweETH"
echo "router eETH after second provide = $(cast call --json --rpc-url http://127.0.0.1:8545 "$EETH" 'balanceOf(address)(uint256)' "$ROUTER" | jq -r ".[0]")"
echo "router ETH = $(cast balance --rpc-url http://127.0.0.1:8545 "$ROUTER")"
