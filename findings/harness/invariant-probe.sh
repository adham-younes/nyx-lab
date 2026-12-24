#!/usr/bin/env bash
# IPOR accounting identity probe (read-only, live chain).
# assets      = token.balanceOf(ammTreasury) + balanceOfAmmTreasuryInAssetManagement(asset)
# liabilities = collatPayFixed + collatReceiveFixed + liquidityPool + pubFee + treasuryBucket
# delta = assets - liabilities ; delta < 0 => unbacked LP/swap claims.
# Sources: router lens = accrued view; AmmStorage.getExtendedBalance = stored buckets.
set -uo pipefail
export PATH=$HOME/.foundry/bin:$PATH
R="${RPC:-https://ethereum-rpc.publicnode.com}"
BLOCK="${BLOCK:-latest}"
RT=0x16d104009964e694761C0bf09d7Be49B7E3C26fd
c() { cast call "$1" "$2" "${@:3}" --block "$BLOCK" --rpc-url "$R" 2>&1; }
n() { grep -oE '^[0-9]+' <<<"$1" | head -1; }

for asset in 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48 0xdAC17F958D2ee523a2206206994597C13D831ec7 0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee; do
  cfg=$(c $RT "getAmmPoolsLensConfiguration(address)((address,uint256,address,address,address,address))" $asset)
  ipToken=$(cut -d, -f3 <<<"$cfg" | tr -d ' '); storage=$(cut -d, -f4 <<<"$cfg" | tr -d ' ')
  treasury=$(cut -d, -f5 <<<"$cfg" | tr -d ' '); dec=$(cut -d, -f2 <<<"$cfg" | tr -d ' ')
  bal=$(c $RT "getAmmBalance(address)((uint256,uint256,uint256,uint256))" $asset)
  am=$(n "$(c $RT "balanceOfAmmTreasuryInAssetManagement(address)(uint256)" $asset)")
  tok=$(n "$(c $asset "balanceOf(address)(uint256)" "$treasury")")
  eb=$(c "$storage" "getExtendedBalance()((uint256,uint256,uint256,uint256,uint256,uint256))")
  echo "ASSET=$asset dec=$dec ipToken=$ipToken storage=$storage treasury=$treasury"
  echo "  lens_balance=$bal"
  echo "  am=$am tokenBalRaw=$tok"
  echo "  stored_extended=$eb"
  python3 - "$asset" "$dec" "$tok" "$am" "$bal" "$eb" <<'PY'
import sys, re
asset, dec, tok, am, bal, eb = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6]
strip = lambda s: re.sub(r"\[[^\]]*\]", "", s)
nums = lambda s: [int(x) for x in re.findall(r"\d+", strip(s))] if re.search(r"\d", s) and not s.startswith("Error") else None
b = nums(bal); e = nums(eb)
if not b: print("  INVARIANT: UNMEASURED (lens balance failed)"); sys.exit()
cp, cr, lp, vault = b[:4]
assets = int(tok) * 10**(18-dec) + int(am)
if not e or len(e) < 6:
    print(f"  PARTIAL: collatPF={cp} collatRF={cr} lp={lp} vault={vault} assets={assets} "
          f"-> liab unmeasurable (storage buckets reverted); surplus_before_pub_tre={assets-(cp+cr+lp)}")
    sys.exit()
pub, tre = e[4], e[5]
liab = cp + cr + lp + pub + tre
print(f"  buckets: collatPF={cp} collatRF={cr} lp={lp} vault={vault} pub={pub} tre={tre}")
print(f"  assets={assets} liabilities={liab} DELTA={assets-liab} (stored_vault-AM={vault-int(am)})")
PY
done
