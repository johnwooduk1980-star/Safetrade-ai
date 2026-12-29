# SAFETRADE discrete verification report — 2026-12-29 06:31 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** This is one discrete verification check. No orders, signal generation, broker, Trading 212 account, hosted Streamlit paper state, live `paper_state.json`, AWS account/resource, production setting, deployment, merge, or credentials were accessed or changed. V24 remains rejected. Approved risk settings remain 0.5% per trade, 1% daily loss limit, 20% maximum position fraction and 5% maximum drawdown.

## Branch and original V64 artifact

- Research branch: `v64-reproducible-market-audit`.
- Latest observed branch HEAD: `adfb020745bd6f51269ab27167f953883b723b4b`, a documentation-only report commit whose parent is `6a2dd20a28f5d5165f4d67814ed3fd934ff2f412). No push workflow was returned for this documentation commit.
- Original requested workflow [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265): job [146782338935](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/job/146782338935) completed successfully; all six substantive steps (checkout, Python setup, dependency install, isolated historical audit, artifact upload) completed.
- Original artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798) remains unexpired at the time of inspection; size 1,268,715 bytes; GitHub artifact digest SHA-256 `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`. It was created 2026-12-07 from code commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`.
- This confirms the original workflow/artifact identity, not acceptance of the underlying market data.

## Fresh public market-data research — 2026-12-29

1. **Market History US equities:** [US coverage](https://getmarkethistory.com/data/stocks/us/) says its US stock universe is sourced from the US consolidated tape, supports daily bars and corporate-action adjustment options, with newest data through 2026-12-28. [Download documentation](https://getmarkethistory.com/docs/guides/download-historical-price-data) says no-key dated daily US-stock downloads cover at most the latest two years, with one dated request per address every 30 seconds. This is potentially useful for a recent MSFT/AAPL cross-check, but does not cover the entire frozen research history.
2. **Download attempt:** attempted to retrieve the documented dated AAPL CSV endpoint through the web retrieval interface; it returned inaccessible/internal error. A public alternative CSV mirror (Pubmarks) was also investigated. Its README documents daily AAPL/MSFT CSVs, but does not disclose the upstream OHLC data vendor or adjustment provenance; direct CDN retrieval was inaccessible in this run. Therefore Pubmarks cannot be certified as an independent source. **No new raw data file, row count, retrieval timestamp or SHA-256 is claimed.**
3. **London ETFs:** [EODData LSE downloads](https://www.eoddata.com/download.aspx?e=LSE) lists daily LSE files through 28 December 2026, but its page requires free registration for downloads and says historical data can be purchased (up to 30 years). No account was created and no purchase made. [LSE official historical products](https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products) provide official historical market data through Data Shop; paid/one-off historical access is a blocker. The free Total Market Volume information is not complete daily instrument OHLCV.
4. **FX:** [FXCM public tick archive](https://github.com/fxcm/MarketData/blob/master/TickData/README.md) documents UTC weekly tick files for GBPUSD, but the published archive is limited to 2019–2023. [Candl Replay](https://candlreplay.com/free-forex-data/) advertises free UTC 1-minute GBPUSD candles from 2016, but each timestamp is the candle start, not a tick quote guaranteed at the exact US close. Neither supplies the required full-period, timestamp-aligned USD/GBP bid/ask observations through 2026. Do not invert a bid-only GBPUSD quote and represent it as an executable USD/GBP bid/ask.
5. Consequently independent complete OHLC for all four instruments and exact-close FX remain unavailable. No dataset is promoted from candidate to accepted.

## Existing V64 exceptions — unchanged, unresolved

Latest available Yahoo-based audit records:
- VUSA.L: 37 invalid OHLC range rows; zero zero-volume rows.
- VUAG.L: 162 invalid OHLC range rows; 45 zero-volume rows.
- Missing expected-session candidates in both ETF series: 2025-10-24, 2026-03-06, 2026-12-18 and 2026-12-21.

The 37/162 counts are not reconciled to the older 36/161 exception inventory; this one-row-per-instrument difference must be explained by a dated row-level diff before either count is treated as final. The four missing dates have not been individually classified against official instrument-level XLON calendar and listing records. The anomalies appear in adjusted and unadjusted Yahoo representations, so they are not established as adjustment-transform-only errors. No observation has been interpolated, repaired or silently dropped. Volume thresholds must be documented before low-volume classifications are compared.

Prior hashes are normalized CSV hashes, not raw provider response hashes. Raw Yahoo response hashes and exact provider retrieval timestamps were null. These are not independent feeds.

## Indicators and backtest reconciliation

Prior V64 workflow evidence reports 25 tests passed and 2,499-row ATR/ADX reference comparisons with zero numeric difference. Fixtures document all-gains RSI NaN for zero average loss, all-loss RSI zero after a valid change, flat RSI NaN, zero-TR ATR zero/ADX NaN, gap-inclusive true range, and the production ATR SMA distinction from Wilder ATR. These tests validate the implementation under its specified semantics; they do not validate market-data provenance.

The production API limitation remains: `bot._simulate_backtest` does not expose per-trade entry/exit dates or a separate fee breakdown. Aggregate ledger totals do not establish trade-by-trade date/fee parity. Frozen OOS starts remain VUSA.L 2023-12-12, VUAG.L 2024-09-04, MSFT/AAPL 2023-12-08. Three chronological OOS periods, 0.10%/0.25%/0.50% per-side costs with documented spread/slippage, and matched-date/matched-cost buy-and-hold comparisons have not all been completed. No profitability claim is made.

## CI and PR #7 — latest actual job evidence inspected

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open, draft and unmerged. Current PR head observed: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

- [PR workflow 51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520), job [159483759036](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520/job/159483759036): completed success. Actual log confirms 26 revisioned-store tests, 2 persistence tests, 14 S3 adapter tests, 9 signed-manifest tests and 9 dashboard/PaperBroker tests; compileall completed.
- [S3 integration workflow 51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469), job [159483758485](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469/job/159483758485): completed success. Actual log confirms OSV reported no known vulnerabilities, Pillow regression 2 passed, and full suite 64 passed plus 4 subtests.
- [Revisioned state-store matrix 51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): prior observed Ubuntu and Windows jobs completed successfully; Windows reported 26 tests and 2 POSIX-only skips. macOS job 162146274368 was cancelled and log endpoint returned 404. Matrix is not green.
- [PR-event matrix 51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455) ended in startup_failure with no jobs.
- Latest push-event workflow lookup for documentation commit `adfb020745bd6f51269ab27167f953883b723b4b` returned no runs. No new CI result is inferred from that.

Synthetic dashboard tests include duplicate-candle idempotency, gap-through-stop fill at open, intraday stop fill, prior-close strategy-exit precedence, invalid OHLC rejection before mutation, same-session entry/stop reconciliation, cash/fee/history reconciliation and risk-lock blocking.

## Security, AWS and protected account

- GitHub repository rulesets endpoint returned an empty list. The repository settings/branch-protection page was not accessible through the current connector; branch-protection status is not newly certified in this check. No settings changed.
- Dependency scan result above applies only to the S3 workflow's requirements audit; Dependabot and code-scanning alert inventories remain unverified.
- PR #7 uses isolated mocked signer/verifier keys. AWS bucket policy, versioning, encryption, IAM, Object Lock/retention, scheduled backup and real restore are not configured or verified. No AWS credentials or account access.
- Hosted Streamlit paper-account export remains outstanding and requires explicit approval via an approved read-only route. Protected live `paper_state.json` was not read or modified. No balance, positions or trade history are asserted.

## Instrument decision

| Instrument | Independent complete OHLC | FX/currency | Result |
|---|---|---|---|
| VUSA.L | No; 37 current exceptions unresolved and 36/37 count drift unexplained | GBP/GBp/GBX scale and XLON reconciliation not certified | DATA REJECTED |
| VUAG.L | No; 162 current exceptions, 45 zero-volume rows and 161/162 count drift unexplained | GBP/GBp/GBX scale and XLON reconciliation not certified | DATA REJECTED |
| MSFT | No complete independent full-history acquisition | Exact-close USD/GBP unavailable | DATA REJECTED |
| AAPL | No complete independent full-history acquisition | Exact-close USD/GBP unavailable | DATA REJECTED |

**Final: NO-GO / NO TRADE.** Required blockers: independent data retrieval, disputed ETF row-by-row classification, missing-session reconciliation, exact-close FX, currency scale provenance, production execution-date/fee trace, full three-fold OOS and cost/benchmark audit, macOS CI, and approved read-only hosted paper-account export. No demo order is proposed or submitted.
