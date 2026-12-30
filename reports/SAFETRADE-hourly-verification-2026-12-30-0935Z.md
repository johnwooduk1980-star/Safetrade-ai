# SAFETRADE hourly verification — 2026-12-30 09:35 UTC

## Decision

**NO-GO / NO TRADE.** Discrete verification pass only. No order, broker request, production deployment, merge, AWS access, or protected Streamlit paper-state read/write occurred.

## New public-source research

Fresh searches found the following relevant evidence:

- London Stock Exchange Data Shop: https://marketdata.londonstockexchange.com/historical-home and https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products. LSE offers authoritative one-off historical downloads and subscriptions for tick data, end-of-day summaries, Daily Official List and other products. The general product pages do not provide a free full-history OHLCV file for VUSA.L/VUAG.L. Its Total Market Volume report is described as free, but is a volume report, not the complete OHLCV history required here. No paid order or account was created.
- FT historical page for VUSA:LSE:GBP: https://markets.ft.markitdigital.com/data/etfs/tearsheet/historical?s=VUSA%3ALSE%3AGBP. Search result shows a one-year-at-a-time history table. This may help spot-check recent observations but cannot independently supply the complete frozen history; no file was downloaded or hashed in this pass.
- FXCM public CandleData archive: https://github.com/fxcm/MarketData/blob/master/CandleData/README.md. Its README describes minute/hourly files for GBPUSD and other pairs for historical years 2012–2018, with timestamps in UTC, while D1 files are updated yearly. This is not a current synchronized USD/GBP tick feed for the required recent US session closes. GBPUSD inversion alone does not make stale or nonmatching observations eligible.
- MarketParquet: https://marketparquet.com/ advertises split-adjusted US daily samples and a $79 complete archive. The free sample is not the required full history, and the archive was not purchased.
- Alpha Vantage: https://www.alphavantage.co/documentation/ documents full daily histories but states full output requires a premium plan and an API key. No account, key or subscription was requested.

No new source file bytes were retrieved in this pass. Therefore no new row counts, retrieval timestamps or SHA-256 hashes can be claimed. VUSA.L, VUAG.L, MSFT and AAPL remain DATA REJECTED for the full-history audit.

## V64 audit state

Baseline:
- Workflow 47863153265 completed successfully; its single `reproducible-audit` job completed all listed steps and uploaded artifact 16079447798.
- Workflow link: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265
- Artifact link: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798

The success conclusion means the workflow executed; it does not mean the audit acceptance gates passed.

Previously inspected exception register remains:
- VUSA.L: 36 OHLC range violations.
- VUAG.L: 161 OHLC range violations; 45 zero-volume observations and 46 observations with volume at or below one.
- Candidate missing XLON sessions: 2025-10-24 and 2026-03-06.
- Manifest/CSV row-count and excluded-row accounting inconsistency remains unresolved.
- No independently reconciled four-instrument full-history dataset, verified currency metadata, exact-XNAS-close FX observations, independent indicator oracle, or full execution-ledger parity result is available.

Do not infer whether any exception is a vendor adjustment, corporate-action treatment, exchange-data defect or invalid observation until row-level corroboration is obtained. No interpolation, silent repair or dropping is permitted.

No new V64 workflow runs were returned for previously reported commits 5ed539d136ebf3a71218a76fdf647b2862195230 or b638111dd35c039566d191b94f0b6ba18112a5e6. No V64 CI pass is claimed for those report commits. The original 47863153265 remains the only verified V64 audit run in this check.

## Fresh CI and PR #7 evidence

PR #7 remains open and draft: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7

The PR head recorded in the 07:33 report was a71b1075aaccad6b39153c539b4cac4cbb25b1aa. GitHub returned the following runs for that head:

- PR run 51599289520: completed success. Actual job log confirms 26 revisioned-store tests, 23 signed-manifest/S3 tests, and 9 dashboard/PaperBroker integration tests plus 4 subtests.
- PR S3 integration run 51599289469: completed success. Its job completed OSV audit, Pillow CVE test, compile and full test steps. Actual log reports “No known vulnerabilities found”, 2 Pillow tests passed, and 64 tests plus 4 subtests passed.
- PR run 51599289455: startup_failure; no job records, so no pass is inferred.
- Push run 51599282649: completed success with macOS, Windows and Ubuntu jobs. Actual logs fetched for all three platforms report 26 revisioned-store tests, 23 signed-manifest/S3 tests, and 9 dashboard/PaperBroker integration tests plus 4 subtests.
- Push S3 integration run 51599282749: completed success; actual log reports no known vulnerabilities, 2 Pillow tests passed, and 64 tests plus 4 subtests passed.

Workflow links:
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282749

The inspected integration-test names cover active risk-lock rejection, dashboard buy/cash/position-cost reconciliation, duplicate-candle idempotency, intraday stop fill, invalid OHLC rejection, overnight gap-through-stop fill at session open, prior-close strategy exit precedence, same-session entry then stop, and strategy-exit cash/fees/trade-history reconciliation.

These workflow results apply only to their recorded commits. They do not certify V64 audit data or configure real AWS resources.

## Source/code boundary note

The repository's default-branch commit history includes commit 219caa5e9069c35b9859e1791365a66f7bd71057 (2026-12-08), titled “Add read-only Trading 212 demo connection”. No such connection, credentials, app or endpoint was used in this verification. The current hard boundary remains no broker connectivity; do not invoke or deploy that path.

## Remaining work and blockers

- Independent full-history OHLC for all four instruments, including a provenance-qualified source chain.
- Row-level resolution of all 197 ETF OHLC exceptions and the two candidate missing XLON sessions.
- Verified GBP/GBp/GBX/GBXP metadata and one-time pence conversion.
- Timestamp-exact, fresh USD/GBP observations at each eligible XNAS session close.
- Independent EMA/RSI/ATR/ADX implementations and edge-case fixtures; explicitly preserve production ATR SMA versus Wilder ATR and RSI zero-loss NaN semantics.
- Custom ledger reconciliation against both bot._simulate_backtest and bot.run_backtest: trade counts, ending equity, fees, drawdown and execution dates by instrument and segment.
- Full three chronological OOS periods, 0.10%, 0.25%, 0.50% per-side costs plus documented spread/slippage, and date/cost-matched buy-and-hold comparison. Do not run until all source gates pass.
- Deeper PaperBroker uncertain-commit/restart/recovery regression beyond the completed CI suites.
- Current branch protection and code-scanning configuration are not independently readable from the available GitHub integration. No settings changed.
- AWS remains design-only; no bucket, encryption, versioning, Object Lock, IAM/KMS, retention or restore is configured/verified.
- Streamlit Community Cloud paper-account export remains outstanding. Do not read or write protected paper_state.json.

Approved risk configuration remains 0.5% per trade, 1% daily loss limit, 20% maximum position fraction and 5% maximum drawdown. V24 remains rejected.

## Gate

**NO TRADE for VUSA.L, VUAG.L, MSFT and AAPL.** The complete data, FX, indicator, execution/ledger, PaperBroker and approved paper-account-state gates have not all passed. No profitability claim or READY FOR USER REVIEW alert is justified.
