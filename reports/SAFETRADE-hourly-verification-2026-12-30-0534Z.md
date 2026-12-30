# SAFETRADE hourly verification — 2026-12-30 05:34 UTC

## Decision

**DATA REJECTED / NO-GO / NO TRADE.** This was one discrete verification pass. No signal was enabled, no demo or live order was submitted, no merge/deployment/production change was made, and the protected Streamlit paper account was not accessed.

## V64 branch and artifact review

- Branch: `v64-reproducible-market-audit`
- Head observed before this report: `64d1303ba3ba47d23b92e0ebb257d7127f2fb837` (commit message: “Document 2026-12-30 SAFETRADE verification findings”, 2026-12-30 02:40:29 UTC).
- Workflow [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265): completed successfully; one job, `reproducible-audit`, all 13 listed steps completed.
- Artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798): ZIP SHA-256 `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53` (verified against downloaded bytes; 1,268,715 bytes).
- The artifact source is Yahoo Finance via yfinance, `auto_adjust=True`, daily bars. It is not an independent feed.

### Artifact file integrity

| Member | CSV rows / bytes | SHA-256 |
|---|---:|---|
| VUSA_L-adjusted-ohlc.csv | 2,523 / 248,902 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| VUAG_L-adjusted-ohlc.csv | 1,911 / 181,304 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| MSFT-adjusted-ohlc.csv | 2,512 / 254,568 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| AAPL-adjusted-ohlc.csv | 2,512 / 256,624 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| audit.json | 13,726 | `298016135031bcb5ee1d63488339eef1d39937fec5cd844b7d5267623f150e5c` |
| indicator-comparison.csv | 9,406 rows / 2,232,468 bytes | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| trade-by-trade-ledger.csv | 1,005 rows / 214,910 bytes | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |
| equity-curves.csv | 1,625,121 bytes | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |

The artifact does not include a provider download timestamp, provider revision identifier, or raw HTTP response bytes. Its generated timestamp is not a substitute for download time. The JSON manifest reports source row counts 2,524 / 1,912 / 2,513 / 2,513 while the CSVs contain 2,523 / 1,911 / 2,512 / 2,512 rows, respectively, and reports zero excluded rows. This one-row-per-instrument discrepancy is unexplained and must be corrected at source/extraction level; do not invent exclusions.

### ETF OHLC and volume exceptions

Range check used: High must be at least Open, Close and Low; Low must be no greater than Open, Close and High.

- **VUSA.L:** 36 range inversions; no zero-volume or volume ≤1 observations. All 36 dates are:
  `2017-03-27, 2017-06-22, 2017-07-07, 2017-07-17, 2017-08-18, 2017-09-13, 2017-09-18, 2017-10-10, 2017-11-02, 2018-01-24, 2018-01-26, 2018-02-21, 2018-03-05, 2018-03-09, 2018-06-04, 2018-07-09, 2018-07-23, 2018-07-25, 2018-08-02, 2018-09-18, 2018-09-27, 2018-10-16, 2018-11-12, 2019-01-18, 2019-02-04, 2019-03-04, 2019-06-10, 2019-06-11, 2019-07-26, 2019-08-09, 2019-08-27, 2019-09-30, 2019-11-14, 2020-01-31, 2020-02-18, 2021-04-16`.
- **VUAG.L:** 161 range inversions; 45 zero-volume observations and 46 observations with volume ≤1. The low/zero-volume observations are concentrated near launch in 2019. The complete source rows remain in the downloaded CSV; no row was repaired or removed in this review. The earlier audit evidence reports these 161 rows also invalid in the unadjusted Yahoo download, which argues against attributing them solely to the adjusted-price transform. It does not prove the underlying venue bars are invalid without independent venue data.

Classification remains **unresolved source/vendor OHLC construction or stale/sparse observations**; no corporate-action cause is proven. Do not label these as adjustment artefacts or genuine exchange errors without independent raw tape and corporate-action corroboration.

### Expected sessions

Both ETF CSVs omit the specifically disputed **2025-10-24** and **2026-03-06** rows. They are candidate missing XLON sessions; the current artifact does not contain a complete independently reproducible official XLON calendar extract, so final exchange-session classification is still open. Do not insert candles. Both US files contain no equivalent row-level exception in this check. All four CSVs end on **2026-12-04**, so they are stale for current completed-candle screening as of this report.

## Indicator and backtest evidence

- Indicator CSV has 9,406 rows. Reported max differences are zero for EMA/RSI/ATR/ADX on compared rows, but this is a same-formula numerical reproduction, not a third-party oracle. Independent reference fixtures are not fully evidenced in this artifact.
- Production ATR is a 14-period simple moving average of true range; this is not Wilder's recursive ATR. The artifact does not demonstrate the requested comprehensive SMA-versus-Wilder edge-case suite.
- RSI zero-average-loss produces NaN in the production/reference comparison; it must remain a fail-closed missing indicator, not be filled with 100 or zero.
- The artifact's audit JSON claims zero excluded invalid rows despite the 36/161 range exceptions. This is an evidence inconsistency.
- Ledger has 1,005 rows, but this artifact does not provide a row-by-row reconciliation against both production backtest entry points, including direct execution-date and fee-component parity. No exact production execution-date proof is available.
- Existing run uses one chronological 70/30 split and 0.10% per-side cost only. Three chronological OOS windows, 0.25% and 0.50% costs, documented spread/slippage, and matched-cost buy-and-hold comparisons are not established. No profitability claim is made.

Historical single-OOS figures in the artifact are unaccepted research output only: VUSA.L 63 trades / -£90.09 net / -3.82% max drawdown; VUAG.L 36 / -£114.33 / -3.71%; MSFT 33 / +£38.86 / -2.54%; AAPL 45 / -£12.29 / -2.44%. They are not validated performance results and must not be used for trade readiness.

## Independent data and FX access check

- [GetMarketHistory documentation](https://getmarkethistory.com/docs/guides/download-historical-price-data) describes a no-key public daily US-stock route for the latest two years. Its public API URL could not be retrieved through the available web retrieval path in this pass, so no data bytes, row count, source timestamp or hash are claimed. Even if obtained, its documented two-year window does not cover the frozen full-history period and it does not cover VUSA.L/VUAG.L.
- [Alpha Vantage documentation](https://www.alphavantage.co/documentation/) requires an API key; full daily history is premium. Not used.
- [EODData](https://www.eoddata.com/) requires registration and/or paid history for the required full history. Not used.
- [LSE Data Shop](https://docs.londonstockexchange.com/sites/default/files/documents/data-shop-factsheet.pdf) offers official historical datasets, including one-off purchases/subscriptions; no purchase or account was made.
- No exact-timestamp USD/GBP quote observations were retrieved for MSFT/AAPL. Daily FX bars or hourly bar-start timestamps are not acceptable substitutes.
- Currency metadata and GBP/GBp/GBX/GBXP scale cannot be independently validated for this full dataset.

Therefore all four instruments remain **DATA REJECTED** for the required full-history audit and no complete indicator/backtest/OOS/cost/benchmark rerun was performed.

## PR #7 and CI

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open, draft, and unmerged at head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

- Push workflow [51599282749](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282749): completed success; OSV `pip-audit` reported “No known vulnerabilities found”; full suite 64 passed, 4 subtests passed.
- Push revisioned-state-store workflow [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): Ubuntu, Windows and macOS all completed success. On macOS the logs show 26 state-store tests, 23 signature/S3 tests and 9 dashboard/PaperBroker integration tests (4 subtests).
- PR S3 workflow [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed success; one Ubuntu test job.
- PR #7 persistence workflow [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed success; job log shows 26 state-store tests, 2 persistence tests, 14 S3 tests, 9 signed-manifest tests and 9 dashboard/PaperBroker tests (4 subtests).
- Additional PR-triggered revisioned matrix [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455) reported `startup_failure` and exposed no job records; no platform conclusion can be drawn from that run. The successful push matrix above is valid platform evidence for that workflow execution.
- V64 current head `64d1303...` has no workflow run returned for push and its commit status is pending with zero checks. Do not claim current-head CI passed.
- V64 branch metadata reports `protected=false`. Direct main and PR-branch protection reads returned HTTP 403 “Resource not accessible by integration”; main-branch protection remains unverified in this pass. Do not change settings.
- Dependency scanning: the successful PR push OSV audit reported no known vulnerabilities for the requirements set at that commit. This is not proof that all repository security alerts are clear.

## Other workstreams and safety

Daily-bar synthetic execution cases are represented in PR #7 integration tests: overnight gap-through-stop at open, intraday stop at stop price, previous-close strategy exit before gap stop, invalid OHLC rejection, same-session entry then stop, duplicate-candle idempotency, risk-lock blocking, and cash/fee/trade-history reconciliation. Deeper uncertain-commit and process-restart PaperBroker coverage remains outstanding beyond these CI fixtures.

AWS remains design-only. PR #7 states S3 integration is opt-in and not production-enabled; no bucket policy, versioning, encryption, Object Lock, IAM/KMS/signing service, lifecycle retention or real restore has been configured or verified. No AWS account/credentials were accessed.

The protected Streamlit Community Cloud paper-account export remains outstanding. No `paper_state.json` was read, reset, overwritten or modified. Preserve the approved settings: risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%. V24 remains rejected.

## Gate result

**NO TRADE** for VUSA.L, VUAG.L, MSFT and AAPL. Blockers: independent full-history OHLC, unresolved ETF row/session exceptions, exact-close FX for USD assets, currency-scale provenance, comprehensive independent indicator fixtures, exact production execution-date/fee reconciliation, full OOS/cost/benchmark evidence, deeper PaperBroker recovery evidence, and approved read-only paper-account state. No order will be submitted autonomously.
