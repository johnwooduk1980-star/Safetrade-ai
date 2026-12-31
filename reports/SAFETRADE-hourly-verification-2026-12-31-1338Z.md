# SAFETRADE verification monitor — 2026-12-31 13:38 UTC

## Decision

**DATA REJECTED / NO-GO / NO TRADE** for VUSA.L, VUAG.L, MSFT and AAPL. This was one discrete check. No order, broker request, production deployment, merge, production configuration change, AWS access, or protected Streamlit paper-state access occurred.

## V64 artifact re-inspection

Re-downloaded and inspected artifact `16079447798` from [workflow 47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265).

- Artifact ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- Workflow head: `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`; completed/successful on 2026-12-07.
- Current V64 research branch head: `44c9cdc387e24c1304b4b17c4393d4b79af4a002` (2026-12-30 13:38:48 UTC). The artifact predates this branch head and does not prove that the current audit script/tests have run.
- Artifact source: Yahoo Finance via yfinance, daily, `auto_adjust=True`, actions enabled. Its generated timestamp is 2026-12-07 16:11 UTC, not a separately recorded source-download timestamp. No source response hash, vendor revision ID, or source timestamp was captured.

The four artifact CSV hashes and row counts remain:
- VUSA_L-adjusted-ohlc.csv: 2,523 rows; SHA-256 `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342`.
- VUAG_L-adjusted-ohlc.csv: 1,911 rows; SHA-256 `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3`.
- MSFT-adjusted-ohlc.csv: 2,512 rows; SHA-256 `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615`.
- AAPL-adjusted-ohlc.csv: 2,512 rows; SHA-256 `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47`.

The audit JSON source-row counts exceed CSV rows by one per instrument while reporting zero excluded rows. That remains unexplained. No original source download timestamp or complete excluded-row register exists in the artifact.

## Market-data and calendar findings

The previously recorded expected-session reconciliation remains unchanged:
- VUSA.L / XLON: 2,525 expected, 2,523 observed; missing 2025-10-24 and 2026-03-06.
- VUAG.L / XLON: 1,913 expected, 1,911 observed; missing 2025-10-24 and 2026-03-06.
- MSFT / XNAS: 2,512 expected, 2,512 observed; no missing sessions in the artifact date range.
- AAPL / XNAS: 2,512 expected, 2,512 observed; no missing sessions in the artifact date range.

Reinspection confirms 36 VUSA.L OHLC range anomalies and 161 VUAG.L OHLC range anomalies. VUSA.L has no zero/low-volume exceptions under the prior review threshold. VUAG.L has 45 zero-volume rows and 94 rows at or below 1,000 volume. These remain row-level exceptions, not corrected observations. Available adjusted data alone cannot distinguish vendor/corporate-action adjustment effects from invalid raw OHLC or venue-volume coverage. No anomaly has been silently repaired or dropped.

The artifact is stale for current signal screening (its final candle is 2026-12-04). No current signal is inferred.

## Independent source check

A new review of [Market History's US stock data](https://getmarkethistory.com/data/stocks/us/) and [download documentation](https://getmarkethistory.com/docs/guides/download-historical-price-data) confirms a no-account/no-key route for daily US bars covering the most recent two years. It is a potentially independent source for a recent MSFT/AAPL cross-check only; it cannot satisfy the full 10-year history requirement. The published endpoint request was attempted through this run's web retrieval path for AAPL and MSFT, but both returned inaccessible/internal errors. No CSV bytes were obtained, so no download timestamp, row count, or SHA-256 is claimed. No account, trial, subscription, API key, or password was created or requested.

This provider does not resolve VUSA.L/VUAG.L. [LSE historical products](https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products) point to Data Shop subscriptions or one-off historical datasets. No purchase or account was made. Pubmarks remains rejected as independent because its OHLCV workflow uses yfinance/Yahoo-derived data. Stooq remains blocked by browser verification and cannot be treated as a verified retrieval.

## Indicator and execution audit

The branch now contains a separate recursive reference module and an expanded audit script that requests adjusted and unadjusted Yahoo downloads, records download timing and hashes, compares corporate-action adjustment factors, and builds row-level/calendar exception outputs. This is useful diagnostic progress but remains within one vendor and is not an independent market-data feed. The 2026-12-07 artifact does not contain the newer output shape.

Reference code documents production ATR as a 14-row SMA of true range versus Wilder's seeded recursive ATR; it also preserves production RSI zero-average-loss NaN behaviour. The artifact's earlier equality comparisons used the same formula definitions and are not canonical-method validation. A completed current V64 CI run executing the new edge-case fixtures was not evidenced in this check.

The artifact's custom ledger/equity curves do not establish three-way, trade-by-trade parity against current `bot._simulate_backtest` and `bot.run_backtest` for all instruments and segments. Execution-date, fees and drawdown parity remains unproven. Preserve the frozen OOS start dates; do not rerun the full cost/OOS/buy-and-hold audit until complete accepted independent data and FX are available.

## PR #7 and state-store CI

[PR #7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open and draft, head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`. No merge or deployment occurred.

- [Push revisioned-state-store run 51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): completed success; Ubuntu, Windows and macOS job metadata each completed successfully. Actual logs show 26 revisioned-store tests, 23 signed-manifest/S3 tests, 9 dashboard/PaperBroker integration tests plus 4 subtests, and successful compilation. Note: timestamps in retrieved job logs are not uniform across platforms; preserve the logs and verify run/job association in a subsequent check rather than inferring more than the completed job status.
- [PR state-store run 51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455): startup_failure; no job records returned. This remains a PR-trigger startup blocker.
- [PR test run 51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed success.
- [Push S3 integration 51599282749](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282749) and [PR S3 integration 51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed success. Actual logs: OSV reported no known vulnerabilities, Pillow regression tests 2 passed, full test suite 64 passed plus 4 subtests. The pinned Pillow source commit resolved in logs was `f1d7ae17507a9131ee5f7599dd045a6ef4d40e08`.
- Earlier Windows/macOS/Ubuntu checks were not substituted for these results. No new V64 workflow run was evidenced here.

## Repository controls and remaining blockers

- Main branch metadata reports `protected=false`; the V64 branch metadata also reports protection disabled. No settings were changed.
- The available GitHub connection did not expose a usable Dependabot/code-scanning alert result in this check; dependency/security status beyond the successful OSV run remains unconfirmed.
- AWS remains design/research only. No AWS account, credentials, bucket, KMS signer, IAM, versioning, Object Lock, retention, or real restore configuration was accessed or verified.
- Hosted Streamlit read-only paper-account export remains outstanding. Protected `paper_state.json` was not read or written. Approved risk settings remain 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction, and 5% maximum drawdown.
- Synthetic-only stop-loss diagnostics remain research-only. PR #7's passing integration suite exercises overnight gap, intraday stop, prior-close exit precedence, invalid OHLC, same-session entry/stop, duplicate-candle and cash/fee/ledger scenarios.
- V24 remains rejected and was not tuned or rescued.

## Gate

**DATA REJECTED / NO-GO / NO TRADE.** Outstanding blockers: independent complete full-history feeds for all four instruments; individual resolution of 197 ETF OHLC anomalies and VUAG volume exceptions; both missing XLON sessions; verified currency metadata/scaling; timestamp-exact USD/GBP at each eligible XNAS close; current V64 edge-case CI; full three-way trade-ledger parity; and an approved read-only hosted paper-account export. No profitability claim and no READY FOR USER REVIEW alert is justified.
