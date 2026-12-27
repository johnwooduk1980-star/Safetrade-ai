# SAFETRADE monitor — 2026-12-27 09:29 UTC

## Decision

**NO-GO / NO TRADE.** This check inspected the existing V64 artifact and current PR #7 CI. It did not download or replace market data, change strategy parameters, access broker credentials, read/write the hosted paper account, or touch the protected production `paper_state.json`.

## V64 artifact reinspection

- Branch head at check: `v64-reproducible-market-audit`, commit `2d0726106e90b84812a25a28b8458838133e2e14`.
- Historical audit workflow: [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265), completed successfully 2026-12-07 16:11 UTC on commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`.
- Artifact: `safetrade-v64-reproducible-audit`, ID `16079447798`, 1,268,715 bytes; GitHub SHA-256 digest `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`. Downloaded ZIP independently hashed to the same digest on 2026-12-27 09:29 UTC.
- Artifact metadata states Yahoo Finance via yfinance, daily, `auto_adjust=True`, `actions=True`, generated 2026-12-07 16:11:09 UTC. The original provider-response download time, raw response bytes/hash and vendor revision identifier are absent. Artifact retrieval time is not the original data download time.
- The four source CSV row counts are VUSA.L 2,523; VUAG.L 1,911; MSFT 2,512; AAPL 2,512. The JSON summary claims respectively 2,524; 1,912; 2,513; 2,513 source rows: each summary is one row higher than its corresponding archived CSV. No missing row was invented.

### Archived CSV SHA-256

| File | Rows | SHA-256 |
|---|---:|---|
| VUSA_L-adjusted-ohlc.csv | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| VUAG_L-adjusted-ohlc.csv | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| MSFT-adjusted-ohlc.csv | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| AAPL-adjusted-ohlc.csv | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| indicator-comparison.csv | 9,406 | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| trade-by-trade-ledger.csv | 1,005 | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |
| equity-curves.csv | 18,804 | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |

### OHLC and volume exceptions

Rechecking the actual CSV rows using the invariant `Low <= Open, Close <= High` identifies **36 VUSA.L** exceptions (2017-03-27 through 2021-04-16) and **161 VUAG.L** exceptions (2019-05-16 through 2023-06-27). These are the previously disputed counts, reproduced directly from the archived values. The files use vendor auto-adjusted OHLC; the observed range violations are consistent with an adjustment/rounding or vendor-field alignment issue, but the archive alone cannot establish the precise cause or corporate-action event for each row. Treat all 197 as unresolved invalid observations; do not repair or drop them.

VUAG.L additionally has 45 zero-volume observations and 94 observations with volume below 1,000; 46 observations have volume <=1. These are not proof of executable market activity. They need exchange trade/volume corroboration. VUSA.L has no zero-volume rows in this archived sample. MSFT and AAPL show no OHLC range invariant violations or zero-volume rows in this basic check.

### Expected-session reconciliation

Using the installed `exchange_calendars 4.13.1` XLON calendar against the archived date indexes:
- VUSA.L: 2,525 expected sessions; 2,523 observed; missing **2025-10-24** and **2026-03-06**.
- VUAG.L: 1,913 expected sessions; 1,911 observed; missing **2025-10-24** and **2026-03-06**.
- MSFT: 2,512 XNAS expected and observed sessions; no missing dates in this interval.
- AAPL uses the same XNAS session set and has 2,512 observed sessions; no missing dates in this interval.

The two XLON dates are confirmed calendar sessions absent from both archived ETF files. Their reason (vendor omission, instrument-specific non-trading, suspension or other corporate action) remains unresolved; the exchange calendar alone does not prove a trade occurred in the instrument.

### Indicators and ledger

- The archived comparison reports zero numeric differences for its EMA/RSI/ATR/ADX overlaps, but the reference and independent calculations use the same stated formulas. This is reproducibility, not an independently chosen canonical implementation. Missing-value counts remain: RSI 1–3, ATR 13 and ADX 1 per instrument (depending on instrument). The artifact documents RSI zero-loss NaN but does not evidence all-gain/all-loss/flat/zero-denominator/gap fixtures or resolve production ATR SMA versus Wilder ATR. Indicator gate remains open.
- Ledger summary counts reconcile to the artifact ledger rows by instrument/segment. However, train plus OOS counts exceed full-period counts by one for VUSA.L (90+63 vs 152), VUAG.L (57+36 vs 92) and AAPL (85+45 vs 129); MSFT counts match (95+33=128). Boundary trade records show train final-close liquidation and OOS re-entry/next-open exit where the full run has one continuous trade spanning the boundary. This is an execution-date/segmentation policy mismatch that needs explicit reconciliation against `bot._simulate_backtest` and `bot.run_backtest`; do not call the ledger reconciled.
- The archived audit used 0.10% per-side costs only. It does not provide the required 0.25%/0.50% runs, documented spread/slippage or matching-cost buy-and-hold comparison. No OOS profitability conclusion is made.

## Independent market data and FX

A fresh public lookup found:
- [Market Data API documentation](https://www.marketdata.app/api/stocks/historical-stock-data-api/) documents no-auth AAPL examples, but requires an account for other tickers. The endpoint could not be retrieved in this run; it is not a complete four-instrument independent feed.
- [London Stock Exchange Data Shop](https://marketdata.londonstockexchange.com/historical-home) offers authoritative historical products, but full OHLC history is a paid/subscription route. No account, trial or purchase was made.
- [Alpha Vantage documentation](https://www.alphavantage.co/documentation/) confirms historical data APIs but require a user API key; no key requested or stored.
- [EODData LSE download](https://www.eoddata.com/download.aspx?e=LSE) requires registration and offers historical data for purchase; not used.

No independent complete daily OHLC was retrieved for any required instrument in this check. No timestamped USD/GBP observation aligned exactly to each US session close was obtained. GBP/GBp/GBX/GBXP scaling is not independently proven. All four datasets remain **DATA REJECTED**; no complete OOS/multi-cost/benchmark rerun was allowed.

## CI and engineering

PR #7 remains [open and draft](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7), head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`; no merge/deploy.

- Push S3 integration run [51599282749](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282749): completed success.
- Pull-request S3 integration run [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed success.
- PR workflow [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed success. Retrieved logs show revisioned store 26 tests; signed manifest/S3 tests 23 passed; dashboard/PaperBroker integration 9 passed plus 4 subtests; compile step passed.
- Revisioned-store matrix push [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649) and PR [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455) were re-queued after the macOS-only cancelled jobs were retried. Latest status at 09:29 UTC: Ubuntu completed success, Windows completed success, macOS queued in both runs. No macOS pass is claimed.
- Windows logs show revisioned-store 26 tests (2 skipped), signed manifest/S3 23 passed, dashboard integration 9 passed plus 4 subtests. Ubuntu's corresponding revisioned-store job passed; full log retrieval is still required for numeric counts.
- Main and V64 branch protection are both reported disabled; repository rulesets endpoint returned an empty list. No protection setting was changed. Dependabot/code-scanning alert endpoints were not available through the connected GitHub resource interface, so security-alert status is not verified.

The PR's AWS work remains design-only. Its draft explicitly says there is no configured bucket policy, versioning, encryption, IAM identity, Object Lock, lifecycle retention, signing service/KMS key, or real restore. No AWS credentials/account access were used.

## Final gate

| Instrument | Status | Blocking items |
|---|---|---|
| VUSA.L | DATA REJECTED | 36 adjusted-range exceptions; two missing XLON sessions; no independent history/corporate-action evidence |
| VUAG.L | DATA REJECTED | 161 adjusted-range exceptions; 45 zero-volume/94 below 1,000; two missing XLON sessions; no independent history |
| MSFT | DATA REJECTED | no independent full history; no exact US-close USD/GBP |
| AAPL | DATA REJECTED | no independent full history; no exact US-close USD/GBP |

**NO TRADE.** The real Streamlit paper-account export remains outstanding and the protected `paper_state.json` was not read or modified. No order or signal was generated. Preserve the approved risk configuration: 0.5% risk per trade, 1% daily loss lock, 20% maximum position fraction, 5% maximum drawdown. V24 remains rejected. This is one discrete monitor check, not continuous execution.
