# SAFETRADE V64 monitor report — 2026-12-21

## Decision

**Overall: NO-GO / NO TRADE.** This is a research-evidence review only. No signal is authorised, no order was placed, and no production paper-account state was accessed.

## Latest reproducible audit inspected

- Branch: `v64-reproducible-market-audit`
- Audited commit: `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`
- Workflow: [run 50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856) — completed success, 2026-12-18 08:33:26 UTC.
- Job: [reproducible-audit / job 155008480301](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/job/155008480301) — completed success.
- Test log: 25 tests passed in 0.258s; compile step and historical audit step completed.
- Artifact: [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473), ZIP SHA-256 `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`.
- The earlier user-referenced workflow 47863153265/artifact 16079447798 is superseded by this newer branch artifact. The latest artifact was downloaded and inspected locally; no source observations were altered.

## Provenance and freshness

All four datasets in this artifact are Yahoo Finance via yfinance, daily bars, adjusted and unadjusted requests, `actions=True`. They are not independent sources. The downloads completed on 2026-12-18 between 08:33:10 and 08:33:16 UTC; audit generated 08:33:21 UTC. As of this report date, the source snapshot is stale relative to the next completed XLON/XNYS sessions and must not be treated as a fresh signal feed.

| Instrument | Currency | Source rows | Adjusted CSV SHA-256 | Unadjusted CSV SHA-256 |
|---|---:|---:|---|---|
| VUSA.L | GBP | 2,524 | `5473d2df926c5ceafee900d529819981ba9e05a5fe15858bd8d21fc1e753fa39` | `5b017abe8ff67a3a881eabb93b7dfbe55410685950757a3365bfaebded5adaa5` |
| VUAG.L | GBP | 1,920 | `9dc9a055398fc50a53a891f63ba121e2f0654ed6a36f8fad5399e6bc405a0bec` | `7551f683eba3c29d3d005e728f0a249ca96a6f7f3b75357a96a22f6814eb4d8d` |
| MSFT | USD | 2,513 | `c3cc95806d46526414d5f3aa6c0721bb4841f6b23d37f1c94fd45555f72e42a2` | `4dc6222d00be834810fbd9e3c419ce1bdadacc9cb7ebdb5e474628c29da3ee13` |
| AAPL | USD | 2,513 | `9881a51bf6e9d3a7a52a141a3e7c39a7731fcc22869e7a6eeb0f2ec5ae617ae3` | `d671b4333dcca60a3b2078de0714794dc107231f957b101615377955510a36a6` |

The ZIP includes source-observation, excluded-row, missing-session, indicator-comparison, trade-ledger, equity-curve, segment-summary and production-reconciliation CSVs plus `audit.json`. The artifact records per-file hashes, row counts and download start/completion timestamps.

## Data exceptions — do not repair or drop silently

- **VUSA.L / XLON:** 36 finite OHLC range-inversion rows; zero volume rows and zero volume<=1 rows. All 36 are also invalid in the paired Yahoo unadjusted download. The vendor's adjustment transform is therefore not established as the cause. No same-session corporate-action event explains all rows. Keep all 36 DATA REJECTED pending independent venue/vendor corroboration.
- **VUAG.L / XLON:** 161 finite OHLC range-inversion rows, all also invalid in the paired Yahoo unadjusted download; 45 zero-volume rows and 46 rows with volume<=1. Same-session actions do not establish a common cause. Keep the 161 OHLC exceptions and all 46 low/zero-volume observations explicitly flagged; no independent volume confirmation exists.
- **Missing expected XLON sessions in both adjusted and unadjusted files:** 2025-10-24, 2026-03-06 and 2026-12-17 for both ETFs. The first two were previously disputed; the latest audit also identifies 2026-12-17. These are vendor-source omissions until independent exchange evidence determines otherwise; they are not proof of exchange closure.
- **MSFT / AAPL:** no OHLC range or expected-session exceptions in this Yahoo snapshot, but both remain DATA REJECTED for the full independent-feed/FX trade gate.

No missing observation was interpolated. The exact exception rows and reasons are in `VUSA_L-excluded-rows.csv`, `VUAG_L-excluded-rows.csv`, and `missing-expected-sessions.csv` in the artifact.

## Indicators and ledger

- Reference EMA, RSI, ATR and ADX recurrences compare equal to production over the retained rows in the artifact. The branch's 25-test suite includes all-gains RSI NaN, all-loss RSI=0, flat-series RSI/ADX NaN and ATR=0, zero-denominator, overnight-gap, machine-precision OHLC, material inversion, exact FX timestamp, and missing-observation/gap-policy fixtures.
- Production ATR remains a rolling SMA of true range; canonical Wilder ATR is separately computed and is not interchangeable. Production RSI returns NaN when average loss is zero; the all-gains case is not forced to 100.
- Missing-value semantics are now explicitly tested: recursive EMA/RSI/ADX smoothing carries prior state across a missing input; Wilder ATR refuses a non-contiguous initial seed and does not reseed after an internal gap. These are documented behaviours, not proof that gap carry-forward is an appropriate trading policy.
- Across 20 instrument/segment rows, the custom ledger reconciles trade counts, fee-inclusive net P&L, equity curves, ending equity and drawdown against `bot._simulate_backtest`; `bot.run_backtest` dynamic split counts/equity/drawdown are also reported and match their corresponding dynamic segments.
- **Execution-date limitation remains:** production APIs do not expose per-trade execution dates or fee breakdown. Ledger dates are mapped to production equity-curve sessions, and fee arithmetic is reconstructed from ledger fills/config; direct date-by-date production execution trace comparison is not independently certifiable. Do not mark this gate complete.
- Frozen OOS starts remain unchanged: VUSA.L 2023-12-12; VUAG.L 2024-09-04; MSFT and AAPL 2023-12-08. Dynamic `run_backtest` 70/30 splits are reported separately and not substituted for frozen OOS.

### Frozen OOS diagnostic outputs (native quote units; not validated performance)

| Instrument | Trades | Net P&L | Ending equity (10,000 start) | Max drawdown | Fees |
|---|---:|---:|---:|---:|---:|
| VUSA.L (GBP) | 63 | -90.0887 | 9,909.9113 | -3.8203% | 217.5923 |
| VUAG.L (GBP) | 36 | -114.3265 | 9,885.6735 | -3.7075% | 135.8671 |
| MSFT (USD) | 32 | +67.4493 | 10,067.4493 | -2.5403% | 87.6113 |
| AAPL (USD) | 45 | -12.2914 | 9,987.7086 | -2.4407% | 103.8925 |

These are diagnostics from a single Yahoo-derived snapshot and 0.10% per-side cost; they are not profitability claims, do not establish the requested multi-period/multi-cost gates, and are not a basis for trading.

## FX and independent data blockers

- MSFT and AAPL are provider-labelled USD. The current audit correctly rejects daily FX candles as proof of USD/GBP at the exact eligible US close timestamp. Same-timestamp, timezone-aware FX evidence remains unavailable; no USD-to-GBP authorisation.
- GBP metadata was returned for the two London ETFs. No ambiguous pence conversion was applied to this artifact. Any future provider must prove GBP/GBp/GBX/GBXP metadata and price scale before use.
- A public no-key source found in research (Market History) documents only two years of US daily history without an account; this does not cover the frozen 10-year audit period and provides no demonstrated XLON ETF coverage. OHLC.io free coverage requires account credentials for US symbols and UK ETF coverage is paid. No account, trial, subscription or credential was obtained.
- Therefore no lawful independent complete 10-year source has been acquired for all four instruments. Do not run the full acceptance backtest until that is resolved.

## CI, state-store and PR #7

- V64 run 50257749856 passed on Ubuntu with 25 tests. It is a successful reproducibility run, not a data-acceptance pass.
- PR #7 remains OPEN and DRAFT, head `6c9046111b04f31a73f001e560f01effb2c40e00`, branch `safetrade-s3-backup-recovery`; not merged or deployed. Its last revisioned-store matrix (run 47923539109, 2026-12-07/08) completed successfully on Ubuntu, Windows and macOS. Each platform ran 26 revisioned-store tests, 23 signed-manifest/S3 tests, 9 dashboard/PaperBroker integration tests (4 subtests), and compile checks. Windows reported 2 skips in the 26-test suite. These results are historical, not fresh current-head CI.
- The PR's own description confirms AWS bucket policy, versioning, encryption, IAM, retention, automated scheduling and real restore are not configured. No AWS account/credentials were accessed.
- Main and V64 branch protection are disabled (`protected=false` in GitHub branch metadata). No settings were changed.
- Code-scanning and Dependabot alert endpoints were not readable through the available GitHub connection; security alert state is therefore UNVERIFIED, not clean.

## Next blockers / gates

1. Acquire a lawful independent, complete history for VUSA.L, VUAG.L, MSFT and AAPL; preserve raw bytes, provider identity, instrument IDs, adjustment basis, retrieval times, row counts and hashes.
2. Resolve all 36 VUSA.L and 161 VUAG.L invalid OHLC rows, 46 VUAG.L volume<=1 observations and all three missing XLON sessions with independent evidence.
3. Obtain exact eligible US-close USD/GBP observations and verify currency scaling.
4. Expose or independently reconstruct a production execution-date trace and per-trade fee reconciliation.
5. Rerun unchanged strategy over the existing frozen OOS boundaries, three chronological OOS periods, 0.10/0.25/0.50% per-side costs plus documented spread/slippage, and matched-date/cost buy-and-hold only after data gates pass.
6. Obtain fresh current-head CI evidence for revisioned state-store and PR #7; inspect completed logs for every platform.

## Trading safety

**NO TRADE.** Data, FX, execution trace, fresh-candle and approved paper-account-state gates are unresolved. The Streamlit Community Cloud read-only paper-account export remains outstanding. No read/reset/write of protected `paper_state.json`; preserve the user's approved limits (0.5% risk/trade, 1% daily loss, 20% max position fraction, 5% max drawdown). No demo order, broker integration, live order, deployment, merge, AWS operation or production change was performed. V24 remains rejected.
