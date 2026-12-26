# SAFETRADE hourly monitor — 2026-12-26 11:36 UTC

## Decision
NO-GO / NO TRADE for VUSA.L, VUAG.L, MSFT and AAPL. No orders, broker actions, production changes, merges, deployments, or protected paper-account access occurred.

## Fresh public-data lookup
Searches on 2026-12-26 identified HF Market Data as a potentially useful independent candidate. Its public site advertises no-signup daily stock and ETF bars since 2010, split-adjusted, split+dividend-adjusted and unadjusted variants, and 79 FX pairs. It provides an example AAPL daily endpoint:
https://www.hfmarketdata.io/
https://www.hfmarketdata.io/v1/bars/stock/AAPL?timeframe=1day&start=2024-06-03&end=2024-06-07&limit=5

Direct web retrieval attempts for AAPL, VUSA.L and VUAG.L endpoints failed with "URL is not accessible via this tool". No payloads, retrieval timestamps, row counts or hashes were obtained. The provider's marketing/documentation is not itself independent data evidence.

LSE's official Data Shop confirms historical datasets can be purchased as one-off downloads or subscribed to; the Total Market Volume report is described as free but provides volume corroboration, not full daily OHLC:
https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products
https://marketdata.londonstockexchange.com/historical-home
LSEG historical equity series describe raw and corporate-action-adjusted OHLCV and instrument metadata, but access is via paid data products:
https://www.lseg.com/en/data-catalogue/equities/pricing/equities-ordinary-shares-eod-historical-data

No accounts, trials, subscriptions or purchases were initiated.

| Instrument | Status | Blocker |
|---|---|---|
| VUSA.L | DATA REJECTED | No independent full history; 36 prior OHLC range exceptions, volume/session reconciliation unresolved |
| VUAG.L | DATA REJECTED | No independent full history; 161 prior OHLC range exceptions and 46 volume <=1 observations unresolved |
| MSFT | DATA REJECTED | No independent full history and no exact US close-time USD/GBP observations |
| AAPL | DATA REJECTED | No independent full history and no exact US close-time USD/GBP observations |

Candidate XLON missing sessions 2025-10-24 and 2026-03-06 remain unverified. GBP/GBp/GBX/GBXP scaling remains unresolved. No interpolation, repair or silent exclusion. Full OOS/multi-cost/benchmark audit not rerun because data gates failed.

## CI recheck and action
PR #7 remains open/draft: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7
The previous revisioned-store workflow 51599289455 had Ubuntu and Windows success but macOS cancelled. I requested another rerun of the cancelled macOS job. GitHub accepted the request. A subsequent job-list check showed:
- macOS job 160594754306: queued, no conclusion yet.
- Ubuntu job 160594755241: completed success.
No macOS pass is claimed. No new completed macOS test logs or numeric test totals are available yet.

Prior successful PR test and S3 integration runs remain historical evidence only:
https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520
https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469
No new test suite was run directly in this monitor check.

## Engineering/security blockers
The V64 artifact forensic findings remain unresolved: 36 VUSA.L and 161 VUAG.L impossible OHLC range rows; 46 VUAG.L volume observations <=1; original audit JSON exclusion counts and row counts did not reconcile to the CSVs. Indicator edge-case fixtures, ATR SMA versus Wilder ATR, RSI zero-loss NaN, and custom-ledger parity against bot._simulate_backtest and bot.run_backtest remain outstanding.
No fresh PaperBroker regression or synthetic stop-loss suite was executed this check.
Main branch protection and security alerts were not freshly verified through the current connected API in this run. No settings changed. AWS remains design-only; no AWS access or resource verification.
Protected Streamlit paper_state.json was not accessed. Read-only paper-account export remains outstanding. Risk settings remain approved and unchanged: 0.5% per trade, 1% daily loss limit, 20% maximum position fraction, 5% maximum drawdown. V24 remains rejected.

## Next sequence
1. Retry HF Market Data retrieval when the endpoint is accessible; preserve raw response and SHA-256.
2. Obtain independent full-history London ETF OHLC and resolve every disputed row and expected XLON session.
3. Obtain exact-time USD/GBP observations and authoritative currency metadata.
4. Complete V64 indicator fixtures and detailed per-instrument/per-segment ledger reconciliation only after data provenance is acceptable.
5. Inspect macOS job 160594754306 after it completes; do not report success while queued or cancelled.
6. Keep PR #7 isolated and draft; no merge/deploy.

This is a discrete monitor check, not continuous execution.
