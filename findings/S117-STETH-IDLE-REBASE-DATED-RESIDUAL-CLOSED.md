# S117 — the s89 residual was the Lido rebase, located to the block and reproduced wei-exactly; the stETH `idle` has exactly three dated writers

tick s90 · 2026-12-31T00:2xZ (sandbox clock; order by file position) · read-only chain access
(`eth_call` / `eth_getLogs` / `eth_blockNumber` only). No transaction, no fork, no gate op.
Stage `post_window_readonly` (grant `G-5c3e21e6a836` expired 2026-12-25T04:45Z; renewal operator-held,
`findings/RENEWAL-REQUEST.md`).
Pins: structure `0x1981f22` (26,746,658) · params `0x1981f6e` (26,746,734) · lanes/authority 26,746,726 ·
measurement pins 26,741,102 / 26,744,300 / 26,744,310 / 26,744,470 / 26,746,657 (`blockNumber−1`, rule 90).

**This tick closed the one open prediction left by s89** (§2 of S116): the `+142,370,829,613,899`-wei
residual on the stETH `idle` outflow was labelled INFERRED Lido rebase with the falsifier "if flat, the
residual is a mis-accounted fuse credit and must be chased". It is **not** flat: the rebase is found, dated
and reproduced wei-exactly (§1). The alarm set is green and the economics are unchanged (§2), so the
engagement verdict is unchanged: **NOT PAYABLE, S28 stands.**

## 0. Per-tick alarm set (OBSERVED)

```
$ env -u RPC -u NYX_RPC bash findings/harness/standing-watch.sh s90
WATCH 0x1981f22 | impl_drift=0 wiring_drift=0 soap_nonzero=0 dRate_bad=0 pause_disagree=0 emerg_not_owner=0
# SUMMARY 24 paused / 52 not-paused of 76 state-changing selectors; 7 not present in impl compare set
WIRING GREEN - every pointer matches the S2/S20 baseline
stETH supply=26.099860015917816652 float=0.025631646988380073 AM=31.420325259132611229 LP=30.374186646745077099 coverage=1.035286x
weETH supply=0.438684912160995870 float=0.486320372188819783 AM=0.000000000000000000 LP=0.486320372188819783 coverage=1.000000x
USDC  supply=70196.480104 float=2750.208094 AM=90586.908679 LP=92628.477292 surplus=708.639481 coverage=1.007650x
USDT  supply=12839.637171 float=751.222950 AM=17204.066860 LP=17056.703920 surplus=898.585890 coverage=1.052682x

$ RPC=https://eth.drpc.org python3 findings/harness/param-watch.py
PARAM 0x1981f6e | keys=75 drift=0 new=0

$ RPC=https://eth.drpc.org python3 findings/harness/fee-update-watch.py
  26746657  11011733042269290     1.101173      2225970955420390693     31420325223264569695      2250755676068630790
```

Six structural terms 0, param drift 0 (`drift=1` at s89 was the fee; the re-taken baseline absorbs it), and
the **fee did not move this tick** (`11,011,733,042,269,290`, the s89 value at 26,746,436) despite four
steps in the preceding 1,190 blocks — so per the standing rule there is **no re-bisect** and no new
`WithdrawFeeUpdated` attribution to do. `idle` is bit-identical to the s89 read.

```
$ RPC=https://eth.drpc.org python3 findings/harness/fee-edge-threshold.py
# f* = 929155058647448552 wad = 92.915506%   live fee = 1.101173%   distance 91.814333 pp   (no alarm)
```

Per-lane row at 26,746,726 (`fee-edge-four-pool.py`, per-lane lines only — the `# TABLE` row is the
recorded S116 §4 display defect):

| lane | idle | mw | X_obs | residual vs model | failure mode |
|---|---|---|---|---|---|
| stETH | 2,225,970,955,420,390,693 | 31,420,322,712,501,662,295 | **2,250,755,676,068,630,790** | **0** | ceiling = `ceil(idle/(1−fee))`, +1 reverts `BALANCE_EXCEEDED` |
| weETH | 0 | 0 | 0 | 0 | `mw=0` (no shares / no idle) |
| USDC | 11,268,535,883 | 90,586,884,197 | 90,586,884,197 | +79,192,880,587 | **mw-payable** (same mode as s89, NOT a re-flip) |
| USDT | 11,111,648,450 | 17,204,062,211 | 17,204,062,211 | +5,968,692,873 | mw-payable (unchanged since s89) |

Rule 94 read: the failure **modes** are identical to s89 on all four lanes (stETH liquidity-bound, USDC and
USDT mw-payable, weETH zero) — the USDC `mw-payable` state has now persisted 4,545 blocks since the
26,742,181 flip, so the s89 flip is not a one-block artefact.

## 1. M-416 (OBSERVED, wei-exact) — the s89 residual is the Lido rebase at block 26,743,087

New harness (one command; also usable as a standing check):

```
$ RPC=https://rpc.mevblocker.io CHUNK=9000 python3 findings/harness/steth-rebase-locate.py 26730000 26746657
```

`eth_blockNumber`-free pins + a `TokenRebased` census on stETH
(`0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84`, topic0
`0xff08c3ef606d198e316ef5b822193c489965899eb4e3c248cea1a4626c3eda50`):

```
events=2 in [26730000,26746657]
   block=26735941 tx=0x637ff3c8…0c9f54 data_words=[86400, 7696716817435792015256716, 9645615782574911530383598,
                                                  7673810423420789221688608, 9617546183948127266218344,
                                                  52745035565947407484]
   block=26743087 tx=0x0ddc621a…1d206ba data_words=[86400, 7674867282416807741621202, 9618870739761117775196510,
                                                  7674121925939590714867782, 9618544782092353935219237,
                                                  53749699267417804012]
```

`TokenRebased(reportTimestamp indexed, timeElapsed, preTotalShares, preTotalEther, postTotalShares,
postTotalEther, sharesMintedAsFees)` ⇒ both are ordinary 86,400-s oracle reports, and the second one
(**26,743,087**, ts 1,798,632,011) sits **inside the s89 residual window** [26,741,204 … 26,746,566].

Vault-side reads (stETH AM vault `0xb8a451107a9f87fde481d4d686247d6e43ed715e`), exact integers:

| pin | rate = pooled/shares | shares_vault | bal_vault (wei) | `bal − shares·pooled//shares_t` |
|---|---|---|---|---|
| 26,741,102 | 1.253294732769912434022785 | 1,796,419,700,456,140,442 | 2,251,443,348,425,784,830 | **0** |
| 26,744,300 | 1.253373985312944416392611 | 1,796,419,700,456,140,442 | 2,251,585,719,255,398,729 | **0** |
| 26,744,310 | 1.253373985312944416392611 | 1,796,454,984,087,575,723 | 2,251,629,942,841,147,080 | **0** |
| 26,744,470 | 1.253373985312944416392611 | 1,775,983,051,750,197,739 | 2,225,970,955,420,390,693 | **0** |
| 26,746,657 | 1.253373985312944416392611 | 1,775,983,051,750,197,739 | 2,225,970,955,420,390,693 | **0** |

**The share count is constant across the rebase and the balance steps by exactly the s89 residual:**

```
floor(1,796,419,700,456,140,442 · 9,634,828,762,835,078,786,677,015 / 7,687,114,042,365,765,812,218,646)
  − floor(1,796,419,700,456,140,442 · 9,618,494,641,627,792,391,857,522 / 7,674,567,194,876,749,093,880,071)
  = 2,251,585,719,255,398,729 − 2,251,443,348,425,784,830
  = 142,370,829,613,899  ==  the s89 residual, to the wei.
```

Rate step of that rebase: `1.253294732769912434` → `1.253373985312944416` = **+0.006323535953645 %**
(s89's INFERRED "+0.006325 %/22 h" was the right order; the exact figure is +0.00632354 % per 86,400 s
≈ **2.31 %/yr**).

Transfer census across the whole window (stETH, vault as `from` and as `to`, 26,741,102 → 26,744,470):

```
as `to`:   block 26,744,303  tx 0x46d13e502bd29b2f8e79e735d493fd0708cce698cb24b1d9118b897eac10404a
           0x7f39c581…5e2ca0 (wstETH) -> vault   44,223,585,748,352
as `from`: block 26,744,468  tx 0xeab569a38c802bb9436026464fdb6331e04e94e65af70030de5b92770c00f24c
           vault -> 0xf9039d4f…f910c4 ("Solid ETH")   25,658,987,420,756,388
(n = 1 each direction over the whole span; no other vault transfer)
```

**Full wei-exact decomposition of the idle step** (OBSERVED):

```
rebase (26,743,087)      +142,370,829,613,899
in-flow  (26,744,303)     +44,223,585,748,351     (transfer log 44,223,585,748,352; 1 wei lost to share rounding)
out-flow (26,744,468)   −25,658,987,420,756,387   (transfer log 25,658,987,420,756,388; 1 wei kept by rounding)
                        ───────────────────────
observed idle step      −25,472,393,005,394,137   == 2,225,970,955,420,390,693 − 2,251,443,348,425,784,830
```

Note on the S116/§M-413 figures: s89 recorded the outflow as `−25,658,987,420,756,389`, i.e. **1 wei above
the `Transfer` log value** (`…388`); the log is authoritative and the difference is the stETH
amount→shares→amount rounding on the sending side. With the log values the decomposition above closes with
**residual 0** — which is a second, independent confirmation of the rebase attribution.

**Verdict: the S116 §2 falsifier is resolved in the CONFIRMED direction.** The residual is a rebase, not a
mis-accounted fuse credit; nothing has to be chased. M-413's "INFERRED Lido rebase" is upgraded to
OBSERVED with the block, the tx and the rate step.

**Bonus dating (OBSERVED):** the *first* of the two events (26,735,941) has
pre `1.253211727983050139` / post `1.253294732769912434`, which are **exactly** the two `tokensPerShare`
values recorded in S105/M-380 for the window [26,733,168 … 26,740,110]. M-380's "the token-level residual
`+149,173,304,578,729` wei is the Lido rebase" is therefore now **block-dated to 26,735,941**, not merely
attributed.

## 2. M-417 (OBSERVED) — the stETH `idle` has exactly three writers, all dated, and a flat `idle` is bounded by the rebase period

Rebase period measured here: **7,146 blocks / 86,400 s exactly** (26,735,941 → 26,743,087; both events carry
`timeElapsed = 86,400`). The next is therefore due ≈ **26,750,233**, i.e. ~3,500 blocks after this pin.

Consequences (INFERRED, each falsifiable next tick):

1. Between 26,744,468 and 26,746,657 (2,189 blocks) `idle` is **bit-identical** and `shares` is bit-identical
   to the pin — no transfer, no rebase. The three writers are `{vault in-transfer, vault out-transfer,
   TokenRebased}` and there is no fourth.
2. A flat `idle` therefore has a **maximum lifetime of one rebase period (~7,146 blocks ≈ 23.8 h)**. The
   s65..s88 flat epoch was legal only because it began *after* 26,735,941: the recorded value
   `2,251,443,348,425,784,830` is exactly `1,796,419,700,456,140,442 · 1.253294732769912434`, i.e. the
   post-26,735,941 epoch. This refines rule 92 (a flat `idle` is not a property, it is one rebase epoch).
3. **Falsifiable prediction for s91 (HYPOTHESIS):** if no vault transfer intervenes, the next
   `TokenRebased` at ≈26,750,233 will raise `idle` by `1,775,983,051,750,197,739 · Δrate`, i.e.
   **≈ +140,236,170,191,484 wei** at the observed +0.0063235 %/day (band +122,428,402,548,121 …
   +213,693,211,720,357 wei for a 2.0 %…3.5 % APR), and the S94 ceiling `X_obs = ceil(idle/(1−fee))` will
   rise by the same wei if the fee is unchanged. If `idle` is still bit-identical at 26,750,240 with no
   transfer, the "`idle = shares × rate`" model is broken and must be chased.

Payability: none of this moves value between parties. A rebase raises `idle`, raises the ceiling by the same
wei, and raises every holder's claim pro-rata — it is not extractable and it is not a fee. **S28 stands.**

## 3. Authority probe (OBSERVED, unchanged; due from s89)

`RPC=https://eth.drpc.org python3 findings/harness/withdraw-manager-authority.py 26746726` — manager 8,872 B,
no EIP-1967 slots, `authority()` = `0xa3281cd6a4b7e4d324ba06be334861e867fa7238` (18,539 B, identical to
s86/s88); role 902 admin 100 / guardian 2 / grantDelay 0 / adminDelay 0 / target not closed;
`canCall(mgr, updateWithdrawFee)` = `[1,0]` for the setter EOA `0x6d3be3f8…e6e6` **only**, `[0,0]` for the
manager EOA, router, poolsTreasury, stETH AmmTreasury, stETH AM vault, `0x…DeaDBeef` and the zero address
(raw reverts `0x068ca9d8` for all of them); 9 of 28 PUSH4 constants role-gated (0xdaf635de → 902,
0xdf7843ae → 200, 0x103cd6c8 → 901). **No drift ⇒ role-graph crawler NOT run (rule 84).**

## 4. Method notes (extends the set)

- (**95**) **a residual whose sign and magnitude match a *rate* step on an unchanged share count is a
  rebase — but only the event block makes it a fact.** s89 estimated "+0.006325 %/22 h" from the residual
  itself (circular); this tick reads the `TokenRebased` event, the pre/post totals and the vault's share
  count independently, and the three agree to the wei (M-416). Date a rebase by its log, never by fitting
  the residual.
- (**96**) **`shares · totalPooled // totalShares` is the balance; a 1e18-scaled rate is not.** Every pin in
  the table of §1 checks out with residual **0** in exact integers, and is off by **1 wei** at every pin
  through `shares · getPooledEthByShares(1e18) // 1e18`. Both forms look right at 18 dp and only one is
  exact (rule 86 family; the harness prints the 1e18 form as a control).
- (**97**) **a "flat" balance of a rebasing asset has a bounded lifetime — the rebase period.** If a flat
  span is longer than the measured period (~7,146 blocks here), the "`balance = shares × rate`" model is
  falsified and the balance has a writer you have not named. Use it as a tripwire, not as a curiosity.

## 5. Queued (s91)

(a) the §2 prediction: `idle` after the ~26,750,233 rebase — check `+≈1.4024e14` wei and the band; if flat,
chase (this is the only live falsifier on the desk);
(b) per-tick: watch + param + fee (re-bisect ONLY on a fee move) + fee-edge + per-lane row at
`blockNumber−1` (quote per-lane lines; never the `# TABLE` row);
(c) `steth-rebase-locate.py` is now the standing rebase check — run it over the new span every few ticks;
(d) authority probe every few ticks (last s90, unchanged); role-graph crawler ONLY on a membership change;
(e) LOW: resolve `0x586d0bce…` (8,551 B, no metadata) and the `0x6f3334ec…` caller of the 26,744,468
outflow — does not gate payability;
(f) the freeze class stays CLOSED (S32 + S113); any new class must be NAMED first.
Do NOT re-open: S116/M-412..M-415 (+ M-416..M-417 closing its only open prediction), S115/M-410..M-411,
S114/M-405, S113/M-403..M-404, S112/M-400..M-409, S111/M-398..M-399, S110/M-396..M-397, S109/M-393..M-395,
S108/M-391..M-392, S107/M-387..M-390, S106/M-383..M-386, S105/M-379..M-381, S104, S103, S102, S101, S100,
S99, S98, S97, S96, S95, S94, S87, S85, S83, S82, S32/M-103..M-107, M-303, S28.

Raw: `findings/snapshots/s90-20261231T0021Z/` (`steth-rebase-locate.txt`, `fee-edge-four-pool.txt`,
`fee-edge-threshold.txt`, `param-watch.txt`, `withdraw-manager-authority.txt`) and
`findings/snapshots/watch-s90-20261231T0021Z/`.
