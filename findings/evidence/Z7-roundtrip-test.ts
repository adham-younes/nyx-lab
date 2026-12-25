import { describe, it, expect, beforeEach } from 'vitest';
import { cvToValue } from '@stacks/transactions';
import { txOk, rovOk } from '@clarigen/test';

import {
  deployer, alice, bob,
  initializeProtocol, executeDaoProposal, contracts, proposalCreateMultipleEgroups,
} from '../../setup/helpers';
import { init_pyth, set_initial_price, PythFeedIds, scalePriceForPyth, priceFeeds } from '../../setup/helpers/pyth-helpers';

const { market, usdc: usdcToken, vaultUsdc } = contracts;

describe('Round-trip invariance: supply-collateral-add -> collateral-remove-redeem', () => {
  beforeEach(async () => {
    initializeProtocol();
    init_pyth(deployer);
    executeDaoProposal(contracts.proposalSetPriceStaleness);
    await set_initial_price(PythFeedIds.BTC, scalePriceForPyth(60000, -8), deployer);
    await set_initial_price(PythFeedIds.USDC, scalePriceForPyth(1, -8), deployer);
    txOk(usdcToken.mint(1000000000000n, bob), deployer);
    txOk(vaultUsdc.deposit(1000000000000n, 0n, bob), bob);
    executeDaoProposal(proposalCreateMultipleEgroups);
  });

  it('never returns more underlying than was supplied (20 odd-sized loops)', async () => {
    txOk(usdcToken.mint(100000000n, alice), deployer);
    const balance = () => BigInt(rovOk(usdcToken.getBalance(alice)) as unknown as bigint);
    const before = balance();
    let profit = 0n;

    for (let i = 1n; i <= 20n; i++) {
      const amt = i;
      const shares = BigInt(rovOk(vaultUsdc.convertToShares(amt)) as unknown as bigint);
      if (shares === 0n) continue;
      const pre = balance();
      txOk(market.supplyCollateralAdd(usdcToken.identifier, amt, 0n, priceFeeds()), alice);
      txOk(market.collateralRemoveRedeem(vaultUsdc.identifier, shares, 0n, null, priceFeeds()), alice);
      const post = balance();
      if (post > pre) profit += post - pre;
    }

    const after = balance();
    console.log(`roundtrip: before=${before} after=${after} profit=${profit}`);
    expect(after <= before).toBe(true);
  });
});
