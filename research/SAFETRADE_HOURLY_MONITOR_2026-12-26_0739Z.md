# SAFETRADE hourly monitor — 2026-12-26 07:39Z

## Decision

**NO-GO / NO TRADE.** No instrument passes the independent-data, expected-session, FX, indicator, ledger, or approved account-state gates. This report is research-only. No production or protected paper-account files were accessed.

## New public-data findings

- HF Market Data advertises open/keyless daily stock and ETF data from 2010 and FX coverage, but its live API/status endpoints were inaccessible from this run. Documentation/search is not evidence of retrieved rows; no raw response or SHA-256 available.
- Market Data (marketdata.app) documentation states its AAPL daily candles endpoint can be queried without authentication; other tickers require a free account. No account was created. A web-accessible sample for AAPL returned a 2022 calendar-year daily series, and a rolling 252-bar sample was crawled with its last bar 2026-07-24. That sample is stale for current screening and was not downloaded as a raw file, so no file hash/retrieval timestamp can be claimed. This does not supply the required full history, MSFT, ETFs, or FX.
- Alpha Vantage documents full daily history but requires an API key; not used.
- LSE confirms historical price/analytics data are provided via one-off purchase or subscription. No purchase or account was made. Free Total Market Volume is not a complete OHLC feed.
- Result: no new complete, independently reconciled dataset retrieved for VUSA.L, VUAG.L, MSFT or AAPL. All four remain DATA REJECTED for the requested full audit. USD/GBP exact-close FX remains unresolved.

## Existing V64 artifact and exceptions

Artifact 16079447798 from workflow 47863153265 remains the only inspected audit bundle. Artifact SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`. Its provider is Yahoo Finance via yfinance with adjusted OHLC; it is not independent. The forensic review at commit `fed6889704ece213fbd1ac276b78dc40240f37e7` records file hashes, row counts and reproduced anomalies:
- VUSA.L: 2,523 rows, 36 impossible OHLC range rows.
- VUAG.L: 1,911 rows, 161 impossible OHLC range rows, including 46 volume <= 1.
- MSFT/AAPL: 2,512 rows each, no OHLC range violation in that check.
- Source-row count mismatch of +1 per instrument versus CSV; audit JSON's zero-exclusion declaration conflicts with reproduced invalid rows.
- Candidate missing XLON sessions 2025-10-24 and 2026-03-06 remain unverified against an official calendar.
- No independent corporate-action comparison, FX alignment, edge-case indicator fixture report, or per-instrument/segment ledger parity is established.
- Do not run the full performance audit until every source, session, currency and FX gate passes.

## CI and PR #7 — freshly checked

PR #7 remains open and draft; head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

- PR workflow run [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed success; steps for state persistence, S3 adapter, signed manifest/restore and dashboard/PaperBroker reconciliation all completed. Logs show 2 + 14 + 9 tests passed across the reported test steps.
- S3 integration run [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed success. OSV pip-audit reported “No known vulnerabilities found”; Pillow-specific regression 2 passed; full test suite 64 passed, 4 subtests passed.
- Revisioned JSON store PR run [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455): Ubuntu completed success; Windows completed success; macOS cancelled (no job steps/logs, therefore not passed). Windows and Ubuntu logs each show 23 state-store tests passed and 9 dashboard/PaperBroker tests passed with 4 subtests passed.
- Matching push run [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): Ubuntu/Windows success, macOS cancelled.
- The earlier S3 Pillow failure on run 51599026109 is superseded by successful PR run 51599289469, which built Pillow 13.1.0.dev0 and passed its targeted regression test. This is not a claim about upstream security status beyond the exact OSV scan snapshot.
- PR head's push/pull_request checks above are actual completed runs. No new CI was triggered for the V64 documentation-only commit.

## Repository controls and AWS

- Main branch protection: disabled (`protected:false`).
- V64 research branch protection: disabled.
- PR #7 branch protection: disabled.
- No repository settings changed. Dependabot alert endpoint was not available through the connected GitHub interface; OSV pip-audit is the only fresh dependency scan evidence here.
- No AWS account, credentials, bucket, policy, Object Lock, KMS, IAM, or restore resource was accessed or verified. PR #7 remains design/test code only.

## Unchanged safety boundaries

No code, strategy, production configuration, broker connectivity, live trading, deployment, merge, or Streamlit Community Cloud paper_state.json access. Paper-account export remains outstanding. Preserve risk settings: 0.5% per trade, 1% daily loss, 20% max position fraction, 5% max drawdown. V24 remains rejected.

## Next gates

1. Retrieve raw, lawful independent full-history data for all four instruments; capture retrieval time, provider identifiers, currency, adjustment basis, row counts and SHA-256.
2. Resolve every VUSA/VUAG disputed row, zero/low-volume observation and expected XLON session against authoritative calendars and corporate-action evidence.
3. Obtain exact US-session-close USD/GBP observations and prove quote currency and GBP/pence scaling.
4. Independently test EMA/RSI/ATR/ADX edge cases; document ATR SMA versus Wilder and RSI zero-loss NaN.
5. Reconcile custom ledger against both production backtest functions by instrument and segment, including dates, fees, equity and drawdown.
6. Obtain a fresh completed macOS state-store job and inspect logs.
7. Keep stop-loss diagnostics synthetic; keep PaperBroker tests isolated; do not access production state.

No OOS metrics or profitability claims are published because the source-data gates remain failed.
