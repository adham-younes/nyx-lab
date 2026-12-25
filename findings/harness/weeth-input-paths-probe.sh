#!/usr/bin/env bash
# Read-only probe: the two never-measured weETH provide input paths.
#   provideLiquidity(weETH, WETH, beneficiary, amount)  -> _unwrapWethToEth -> eEthPool.deposit -> wrap
#   provideLiquidity(weETH, eETH, beneficiary, amount)   -> transferFrom eETH -> approve(weETH) -> wrap
# Also measures the two known paths (weETH, ETH) as controls, router residue after each
# step and the eETH allowance the service leaves behind on the router.
# Local anvil fork only. No transaction is ever sent to mainnet.
# NOTE (M-027): this script drives anvil's DEFAULT accounts, which carry EIP-7702 delegation
# on mainnet and sweep any ETH sent to them. Its balance readings are therefore valid only for
# token/router balances, NOT for sender ETH deltas -- see weeth-msgvalue-refund-probe.sh.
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
TREASURY=0xcC2fF2D38666723ea56c122097F6215B90d74196
LENS=0xce96dEF6B8e6c0C8a8A2FaF27B8b6dF48a0d6bB6   # lensBaseV1 (reference only)

# anvil default accounts 0..4 (well-known test keys, not secrets)
PK0=0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80
PK1=0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d
PK2=0x5de4111afa1a4b94908f83103eb1f1706367c2e68ca870fc3fb9a804cdab365a
PK3=0x7c852118294e51e653712a81e05800f419141751be58f605c371e15141b007a6
ADDR0=0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266
ADDR1=0x70997970C51812dc3A010C7d01b50e0d17dc79C8
ADDR2=0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC
ADDR3=0x90F79bf6EB2c4f870365E785982E1f101E93b906
AMT=100000000000000000   # 0.1 ETH-equivalent per path

echo "RPC=$RPC pin=$PIN"
anvil --fork-url "$RPC" --fork-block-number "$PIN" --port 8545 --silent &
APID=$!
trap 'kill $APID 2>/dev/null' EXIT
for i in $(seq 1 60); do cast chain-id --rpc-url "$LOCAL" >/dev/null 2>&1 && break; sleep 1; done

send() { local pk="$1"; shift; cast send --rpc-url "$LOCAL" --private-key "$pk" --json "$@" 2>&1 | tail -1; }
tick() { local ts; ts=$(( $(cast block --rpc-url "$LOCAL" latest --json | jq -r '.timestamp') + 12 )); cast rpc --rpc-url "$LOCAL" evm_setNextBlockTimestamp "$ts" >/dev/null; cast rpc --rpc-url "$LOCAL" evm_mine >/dev/null; }
bal() { cast call --json --rpc-url "$LOCAL" "$1" "balanceOf(address)(uint256)" "$2" | jq -r '.[0]'; }

residue() {
  echo "    router ETH   = $(cast balance --rpc-url "$LOCAL" "$ROUTER")"
  echo "    router WETH  = $(bal "$WETH" "$ROUTER")"
  echo "    router eETH  = $(bal "$EETH" "$ROUTER")"
  echo "    router weETH = $(bal "$WEETH" "$ROUTER")"
  echo "    eETH allowance router->weETH = $(cast call --json --rpc-url "$LOCAL" "$EETH" 'allowance(address,address)(uint256)' "$ROUTER" "$WEETH" | jq -r '.[0]')"
}

supply() { cast call --json --rpc-url "$LOCAL" "$IPWEETH" "totalSupply()(uint256)" | jq -r '.[0]'; }
lpbal()  { cast call --json --rpc-url "$LOCAL" "$TREASURY" "getLiquidityPoolBalance()(uint256)" 2>/dev/null | jq -r '.[0]'; }

echo
echo "== 0. pool state at fork =="
S0=$(supply); L0=$(lpbal)
echo "ipweETH totalSupply = $S0"
echo "treasury weETH bal  = $(bal "$WEETH" "$TREASURY")"
echo "treasury LP balance = $L0"
echo "implied rate        = $(python3 -c "print(f'{int('$L0')*10**18//int('$S0')}')")"
echo "router residue @start:"; residue

echo
echo "== 1. control: inputAsset = ETH (msg.value == amount) =="
send "$PK1" "$ROUTER" "provideLiquidity(address,address,address,uint256)" "$WEETH" 0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE "$ADDR1" "$AMT" --value "$AMT" | jq -c '{status,gasUsed}'
WB1=$(bal "$IPWEETH" "$ADDR1"); echo "  ipweETH(1) after ETH path        = $WB1"
residue
tick

echo
echo "== 2. inputAsset = WETH =="
send "$PK2" "$WETH" "deposit()" --value "$AMT" | jq -c '{status,gasUsed}'
echo "  WETH(2) = $(bal "$WETH" "$ADDR2")"
send "$PK2" "$WETH" "approve(address,uint256)" "$ROUTER" "$AMT" | jq -c '{status,gasUsed}'
R2=$(send "$PK2" "$ROUTER" "provideLiquidity(address,address,address,uint256)" "$WEETH" "$WETH" "$ADDR2" "$AMT")
echo "$R2" | jq -c '{status,gasUsed,logs:(.logs|length)}'
WB2=$(bal "$IPWEETH" "$ADDR2"); echo "  ipweETH(2) after WETH path       = $WB2"
echo "  WETH(2) left = $(bal "$WETH" "$ADDR2")"
residue
tick

echo
echo "== 3. inputAsset = eETH =="
send "$PK3" "$EETH_POOL" "deposit(address)" "$ADDR3" --value "$AMT" | jq -c '{status,gasUsed}'
E3=$(bal "$EETH" "$ADDR3"); echo "  eETH(3) = $E3"
send "$PK3" "$EETH" "approve(address,uint256)" "$ROUTER" "$E3" | jq -c '{status,gasUsed}'
R3=$(send "$PK3" "$ROUTER" "provideLiquidity(address,address,address,uint256)" "$WEETH" "$EETH" "$ADDR3" "$E3")
echo "$R3" | jq -c '{status,gasUsed,logs:(.logs|length)}'
WB3=$(bal "$IPWEETH" "$ADDR3"); echo "  ipweETH(3) after eETH path       = $WB3"
echo "  eETH(3) left = $(bal "$EETH" "$ADDR3")"
residue
tick

echo
echo "== 4. inputAsset = weETH (direct control) =="
# account0 wraps part of its eETH to weETH: deposit 0.1 ETH -> eETH -> approve weETH -> wrap
send "$PK0" "$EETH_POOL" "deposit(address)" "$ADDR0" --value "$AMT" | jq -c '{status,gasUsed}'
E0=$(bal "$EETH" "$ADDR0")
send "$PK0" "$EETH" "approve(address,uint256)" "$WEETH" "$E0" | jq -c '{status,gasUsed}'
send "$PK0" "$WEETH" "wrap(uint256)" "$E0" | jq -c '{status,gasUsed}'
WE0=$(bal "$WEETH" "$ADDR0"); echo "  weETH(0) from $E0 eETH = $WE0"
send "$PK0" "$WEETH" "approve(address,uint256)" "$ROUTER" "$WE0" | jq -c '{status,gasUsed}'
send "$PK0" "$ROUTER" "provideLiquidity(address,address,address,uint256)" "$WEETH" "$WEETH" "$ADDR0" "$WE0" | jq -c '{status,gasUsed}'
WB4=$(bal "$IPWEETH" "$ADDR0"); echo "  ipweETH(0) after weETH path      = $WB4"
residue
tick

echo
echo "== 5. WETH path with unintended msg.value (refund test) =="
send "$PK1" "$WETH" "deposit()" --value "$AMT" | jq -c '{status,gasUsed}'
send "$PK1" "$WETH" "approve(address,uint256)" "$ROUTER" "$AMT" | jq -c '{status,gasUsed}'
B_BEFORE=$(cast balance --rpc-url "$LOCAL" "$ADDR1")
WB1B=$(bal "$IPWEETH" "$ADDR1")
R5=$(send "$PK1" "$ROUTER" "provideLiquidity(address,address,address,uint256)" "$WEETH" "$WETH" "$ADDR1" "$AMT" --value 50000000000000000)
echo "$R5" | jq -c '{status,gasUsed}'
echo "  msg.value = 0.05 ETH + WETH 0.1; ipweETH delta = $(( $(bal "$IPWEETH" "$ADDR1") - WB1B ))"
echo "  sender ETH delta (incl. gas) = $(( $(cast balance --rpc-url "$LOCAL" "$ADDR1") - B_BEFORE ))"
residue
tick

echo
echo "== 6. eETH path: does the service leave an allowance on the router? =="
send "$PK3" "$EETH_POOL" "deposit(address)" "$ADDR3" --value 1 | jq -c '{status}' >/dev/null 2>&1
E3B=$(bal "$EETH" "$ADDR3"); echo "  eETH(3) second deposit = $E3B"
send "$PK3" "$EETH" "approve(address,uint256)" "$ROUTER" "$E3B" | jq -c '{status}'
send "$PK3" "$ROUTER" "provideLiquidity(address,address,address,uint256)" "$WEETH" "$EETH" "$ADDR3" "$E3B" | jq -c '{status}'
echo "  post-call eETH allowance router->weETH = $(cast call --json --rpc-url "$LOCAL" "$EETH" 'allowance(address,address)(uint256)' "$ROUTER" "$WEETH" | jq -r '.[0]')"
echo "  router wETH/eETH/weETH = $(bal "$WETH" "$ROUTER") / $(bal "$EETH" "$ROUTER") / $(bal "$WEETH" "$ROUTER")"
echo "  router ETH = $(cast balance --rpc-url "$LOCAL" "$ROUTER")"
tick

echo
echo "== 7. per-path mint comparison (same 0.1 ETH of value) =="
python3 - <<PY
eth   = $WB1
weth  = $WB2
eeth  = $WB3
weeth = $WB4
for name, v in (("ETH",eth),("WETH",weth),("eETH",eeth),("weETH",weeth)):
    print(f"  {name:6s} ipweETH = {v}  ({v/1e18:.9f})")
best = max(eth,weth,eeth,weeth); worst = min(eth,weth,eeth,weeth)
print(f"  spread = {best-worst} wei ({(best-worst)/1e18*1e4:.6f} bp of 0.1 ETH)")
PY

echo
echo "== 8. pool state after =="
S1=$(supply); L1=$(lpbal)
echo "ipweETH totalSupply = $S1  (delta $(( S1 - S0 )))"
echo "treasury weETH bal  = $(bal "$WEETH" "$TREASURY")"
echo "treasury LP balance = $L1  (delta $(( L1 - L0 )))"
