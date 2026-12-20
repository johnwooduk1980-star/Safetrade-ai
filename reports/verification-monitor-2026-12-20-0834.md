# SAFETRADE monitor — 2026-12-20 08:34 UTC

## Decision

**NO-GO / NO TRADE.** This was a discrete verification check. No order, broker action, deployment, merge, production configuration change, AWS operation, or access to the protected Streamlit Community Cloud `paper_state.json` occurred. V24 remains rejected.

## V64 reproducible audit

- Branch: `v64-reproducible-market-audit`
- Current branch HEAD: `341014a8c72ed148368e5dc0317d895890564eca` — “Document V64 audit artifact evidence gaps and data rejection” (2026-12-20 03:38:36 UTC).
- No `push` workflow run is associated with this HEAD. The latest report-only commit does not constitute fresh V64 execution evidence.
- Requested artifact run [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) completed successfully on older code commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`; its only job `reproducible-audit` completed all 13 listed steps successfully. Artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798) is 1,268,715 bytes; GitHub ZIP digest `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- The downloaded archive was inspected locally. It contains 8 files: four adjusted OHLC CSVs, `audit.json`, equity curves, indicator comparisons and a custom trade ledger. It does not contain raw unadjusted source data or a venue-backed calendar/FX evidence bundle.
- The artifact's source is Yahoo Finance via yfinance (`auto_adjust=True`, daily, actions enabled), not an independent provider. The audit metadata reports one more source row than the actual CSV data rows for all four instruments.
- Recalculated from the artifact: VUSA.L has 36 OHLC range violations and no zero/low-volume rows; VUAG.L has 161 OHLC range violations, 45 zero-volume rows and 46 rows with volume <=1. MSFT and AAPL have no OHLC range violations in these files. The audit's zero-exclusion count is inconsistent with the ETF violations. No cause can be conclusively assigned to corporate actions/vendor adjustments without independent venue data.
- Prior XLON review identifies unresolved missing sessions 2025-10-24, 2026-03-06 and 2026-12-17. The first two remain unresolved; 2026-12-17 has public S&P Global Market Intelligence-backed spot-price corroboration but not a hashed full-history file.
- The artifact does not evidence independent formula provenance/edge-case coverage, exact per-trade production execution-date/fee-component reconciliation, exact-close USD/GBP data, multi-cost results or matched buy-and-hold. Earlier later V64 runs documented 25 reference/FX tests, SMA ATR versus Wilder ATR distinction, and RSI zero-loss NaN semantics, but do not cure the source-data/ledger acceptance blockers.
- ZIP member SHA-256 hashes were recorded in the existing [artifact evidence review](https://github.com/johnwooduk1980-star/Safetrade-ai/blob/v64-reproducible-market-audit/reports/V64-artifact-evidence-review-2026-12-20.md). No source row was modified or dropped.

## Independent data acquisition check

No new raw market-data file was retrieved in this check, so no new raw-data hash, row count or retrieval timestamp is claimed.

- Market History documents no-key US daily bars only for the last two years, with a 30-second per-address rate limit; this is a potential partial AAPL/MSFT cross-check, not the full frozen history: https://getmarkethistory.com/docs/quickstart and https://getmarkethistory.com/docs/guides/download-historical-price-data/.
- MarketParquet advertises no-signup downloads for the newest seven days of split-adjusted US daily files, current through 2026-12-17. This could provide a limited recent AAPL/MSFT spot-check, but does not cover the full audit period; the source provenance and adjustment lineage still need independent scrutiny: https://marketparquet.com/guides/free-historical-stock-data.
- OHLC.io free coverage is restricted to selected US tickers and five years, with API key/account creation required; UK/London coverage is paid Pro tier. It cannot satisfy the current no-account/full-history London requirement: https://ohlc.io/pricing and https://ohlc.io/data/historical-stock-prices.
- LSEG/London Stock Exchange historical products remain paid one-off/subscription downloads; EODData requires registration and sells historical data. Neither was accessed: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products and https://www.eoddata.com/download.aspx?e=LSE.
- No exact timestamped USD/GBP tick/quote observations aligned to each eligible US close were obtained.

## PR #7, CI and security evidence

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains **open, draft, unmerged and undeployed**, head `6c9046111b04f31a73f001e560f01effb2c40e00`.

Latest inspected completed runs associated with that PR head:
- [Revisioned JSON store matrix — 47923539109](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539109): Ubuntu, Windows and macOS all completed successfully. Each platform log shows 26 revisioned-store tests, 23 signed-manifest/S3 tests, 9 dashboard/PaperBroker tests and 4 subtests; compilation succeeded.
- [PR persistence/backup — 47923539068](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539068): completed successfully; logs show 26 revisioned-store tests, 2 state-persistence tests, 14 S3 tests, 9 signed-manifest tests and 9 dashboard/PaperBroker tests; compilation succeeded.
- [S3 integration — 47923539230](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539230): completed successfully; `pip-audit` reported “No known vulnerabilities found”; full pytest step reported 62 passed and 4 subtests passed.
- These runs are historical (2026-12-07/08), not fresh 2026-12-20 CI. A separate run 47921995136 had Ubuntu and Windows succeed but macOS cancelled; it is not counted as a full matrix pass.

AWS remains design-only: no signer service/KMS custody, AWS credentials/account access, IAM, bucket policy, versioning, Object Lock, TLS-only policy, retention/lifecycle or genuine restore has been configured or verified. Mock-key tests are not AWS deployment evidence.

## Repository protection and scanning

- The GitHub integration returned HTTP 403 for the main-branch protection endpoint; current main protection cannot be freshly confirmed here. No settings were changed.
- The V64 branch protection status was previously recorded as disabled; no changes made.
- The latest `pip-audit` CI scan found no known vulnerabilities in the tested requirements set, but repository-wide Dependabot/code-scanning alert status remains unverified because those alert endpoints are not available through this read connection.

## PaperBroker, stop-loss and protected account

The successful PR #7 test evidence covers revisioned persistence, crash/replace recovery, concurrent/stale revisions, duplicate-candle idempotency, risk-lock blocking, cash/fee/position reconciliation, overnight gap stop fills, intraday stop fills, strategy-exit precedence, invalid OHLC rejection and same-session entry/stop accounting. It does not certify a live account state or current Streamlit deployment.

The real read-only Streamlit paper-account export remains outstanding. The protected production `paper_state.json` was not read, reset, written or modified. Preserve approved settings: 0.5% risk per trade, 1% daily loss limit, 20% max position fraction and 5% max drawdown.

## Outstanding gates

1. Full-history independent daily OHLC for VUSA.L, VUAG.L, MSFT and AAPL, with source identity, currency, adjustment basis, retrieval timestamps and raw-file hashes.
2. Resolve all 36 VUSA.L and 161 VUAG.L invalid OHLC rows, VUAG low/zero-volume observations and the dated XLON session gaps without repair/interpolation.
3. Same-timestamp USD/GBP observations for each eligible US close and independent currency-scale verification.
4. Reconcile production execution dates and individual fee components to every custom-ledger trade.
5. Fresh current-head V64 CI evidence; no push run exists for current HEAD `341014a8...`.
6. Fresh PR #7 CI evidence; latest completed runs remain 2026-12-07/08.
7. Approved read-only paper-account export.
8. Main protection and current repository security-alert status need an accessible authoritative read.

**All four instruments remain DATA REJECTED for signal use. Overall NO-GO / NO TRADE.** No backtest was rerun because prerequisite data gates remain unresolved. No signal is authorised and no order was submitted.
