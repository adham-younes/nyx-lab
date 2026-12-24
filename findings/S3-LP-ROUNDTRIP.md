# S3 — LP provide/redeem round-trip on the weETH pool (fork, local anvil, no mainnet tx)

Block 26,703,122 (fresh fork after restart). Actor: impersonated 0x000000000004444c5dc75cB358380D2e3dE08A90
(80.910 weETH holder), which is NOT the treasury.

| step | observation |
|---|---|
| xrate before | 1.108586957762390199 (re-measured: `getIpTokenExchangeRate(weETH)`) |
| provide 1.000000000000000000 weETH | ipweETH minted **902049219502306049** (= 1e18 / 1.108586957762390199, exact) |
| redeem all 902049219502306049 ipweETH | weETH returned **995000000000000001** |
| net | **-4999999999999999 wei (-0.5%)** |

OBSERVED: the round-trip is charged a 0.5% exit/redemption fee; the depositor cannot
extract more than they put in. No value leak, no unbacked redemption.

INFERRED: `_provideLiquidity` mints correctly against the live exchange rate, and the
redeem path burns before transferring. The earlier "mint without received-amount check"
observation (VERIFY-2026-12-24.md) stays a HYPOTHESIS: it needed sender == treasury,
which no external actor can be.

Status: NOT a finding. Pool LP accounting on weETH behaves as designed at this block.
