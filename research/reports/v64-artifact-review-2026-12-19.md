# V64 artifact review — 2026-12-19

## Scope and provenance

Reviewed GitHub Actions run [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265), branch `v64-reproducible-market-audit`, head `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`. The run completed successfully on 2026-12-07 16:11 UTC; job `reproducible-audit` completed all 13 listed steps successfully. Artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) is present, unexpired, 1,268,715 bytes, GitHub artifact digest `sha256:8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.

The audit JSON states source = Yahoo Finance via yfinance, daily interval, `auto_adjust=True`, actions enabled. Generated timestamp is 2026-12-07T16:11:09.372865Z. **A distinct source-download timestamp, provider revision ID, request parameters/response headers and source-side file hashes were not recorded.** The CSV hashes below are hashes of the extracted artifact files, not proof of source-provider file identity.

## Artifact file manifest

| File | Rows | SHA-256 |
|---|---:|---|
| AAPL-adjusted-ohlc.csv | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| MSFT-adjusted-ohlc.csv | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| VUSA_L-adjusted-ohlc.csv | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| VUAG_L-adjusted-ohlc.csv | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| audit.json | 1 JSON document | `298016135031bcb5ee1d63488339eef1d39937fec5cd844b7d5267623f150e5c` |
| indicator-comparison.csv | 9,406 | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| trade-by-trade-ledger.csv | 1,005 | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |
| equity-curves.csv | 18,804 | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |

## XLON calendar reconciliation

Using the XLON exchange calendar over each file's inclusive date range, both ETFs have exactly two missing expected sessions and no observed non-session dates or duplicate dates:

- 2025-10-24 — expected XLON session, no row in either ETF file.
- 2026-03-06 — expected XLON session, no row in either ETF file.

VUSA.L: 2,525 expected sessions, 2,523 observed. VUAG.L: 1,913 expected sessions, 1,911 observed. No interpolation or synthetic rows have been added. These omissions remain unresolved.

## Adjusted OHLC and volume exceptions

OHLC relationship rule: `Low <= min(Open, Close) <= max(Open, Close) <= High`.

- **VUSA.L:** 36 rows violate the OHLC relationship (25 close above high, 11 close below low); 0 zero-volume rows; 0 rows with volume <=100; 0 duplicate dates.
- **VUAG.L:** 161 rows violate the OHLC relationship (61 close above high, 99 close below low, 1 open below low); 45 zero-volume rows; 56 rows with volume <=100; 94 rows with volume <=1,000; 0 duplicate dates.
- Both datasets have no missing/non-finite OHLC values in the exception scan. No row was excluded from the source CSV by this review.

### VUSA.L exception dates (36)

2017-03-27, 2017-06-22, 2017-07-07, 2017-07-17, 2017-08-18, 2017-09-13, 2017-09-18, 2017-10-10, 2017-11-02, 2018-01-24, 2018-01-26, 2018-02-21, 2018-03-05, 2018-03-09, 2018-06-04, 2018-07-09, 2018-07-23, 2018-07-25, 2018-08-02, 2018-09-18, 2018-09-27, 2018-10-16, 2018-11-12, 2019-01-18, 2019-02-04, 2019-03-04, 2019-06-10, 2019-06-11, 2019-07-26, 2019-08-09, 2019-08-27, 2019-09-30, 2019-11-14, 2020-01-31, 2020-02-18, 2021-04-16.

### VUAG.L exception dates (161)

2019-05-16, 2019-06-19, 2019-06-20, 2019-06-24, 2019-07-08, 2019-07-09, 2019-07-11, 2019-07-12, 2019-07-18, 2019-07-19, 2019-07-22, 2019-07-24, 2019-07-25, 2019-07-31, 2019-08-01, 2019-08-05, 2019-08-09, 2019-08-12, 2019-08-14, 2019-08-20, 2019-08-22, 2019-08-23, 2019-08-27, 2019-08-28, 2019-08-29, 2019-08-30, 2019-09-03, 2019-09-09, 2019-09-12, 2019-09-13, 2019-09-18, 2019-09-23, 2019-09-24, 2019-09-27, 2019-09-30, 2019-10-02, 2019-10-03, 2019-10-04, 2019-10-07, 2019-10-08, 2019-10-10, 2019-10-11, 2019-10-15, 2019-10-17, 2019-10-18, 2019-10-22, 2019-10-24, 2019-10-25, 2019-10-30, 2019-10-31, 2019-11-14, 2019-11-18, 2019-11-19, 2019-11-20, 2019-11-27, 2019-11-29, 2019-12-02, 2019-12-03, 2019-12-05, 2019-12-11, 2019-12-12, 2019-12-13, 2019-12-16, 2019-12-18, 2019-12-19, 2019-12-24, 2019-12-31, 2020-01-08, 2020-01-10, 2020-01-16, 2020-01-24, 2020-01-31, 2020-02-20, 2020-03-03, 2020-03-20, 2020-04-17, 2020-04-21, 2020-05-05, 2020-05-21, 2020-06-04, 2020-06-05, 2020-06-15, 2020-06-29, 2020-07-09, 2020-07-13, 2020-07-17, 2020-07-20, 2020-07-22, 2020-07-23, 2020-07-24, 2020-07-27, 2020-07-29, 2020-08-03, 2020-08-04, 2020-08-10, 2020-08-12, 2020-08-20, 2020-08-21, 2020-08-24, 2020-09-03, 2020-09-15, 2020-09-21, 2020-09-23, 2020-09-29, 2020-10-27, 2020-11-24, 2020-11-30, 2020-12-08, 2020-12-18, 2021-01-06, 2021-01-12, 2021-01-13, 2021-01-27, 2021-01-28, 2021-01-29, 2021-02-01, 2021-02-03, 2021-02-05, 2021-02-24, 2021-02-25, 2021-03-09, 2021-03-16, 2021-03-19, 2021-03-26, 2021-04-15, 2021-04-16, 2021-04-20, 2021-04-23, 2021-05-07, 2021-05-14, 2021-05-17, 2021-05-20, 2021-05-28, 2021-06-07, 2021-06-08, 2021-07-07, 2021-07-09, 2021-07-23, 2021-07-27, 2021-08-11, 2021-10-29, 2021-12-07, 2022-02-21, 2022-02-23, 2022-04-19, 2022-06-28, 2022-07-19, 2022-07-26, 2022-07-28, 2022-08-24, 2022-10-18, 2022-11-03, 2022-11-10, 2023-01-20, 2023-02-02, 2023-02-03, 2023-02-08, 2023-02-15, 2023-02-23, 2023-05-31, 2023-06-27.

**Classification:** the artifact's source mode is dividend-and-split-adjusted OHLC, but a common adjustment factor applied to all OHLC fields should preserve the OHLC ordering. These violations therefore cannot be accepted as harmless adjustment alone. Without the corresponding unadjusted source rows, adjustment factors and corporate-action records, the precise cause (vendor field inconsistency vs. action processing vs. source error) is not proven. Mark all 197 ETF OHLC exceptions unresolved / DATA REJECTED; do not repair or remove them. VUAG's zero/very-low volume and repeated flat OHLC observations require trade/auction or vendor provenance; they are not automatically valid merely because OHLC fields are finite.

## Indicator and ledger review

The production code uses EMA with `ewm(span, adjust=False)`; RSI uses Wilder-style recursive EWM gain/loss but replaces zero average loss with NaN (so all-gain and flat-series edge cases are NaN rather than 100/50); ATR is a 14-row simple moving average of true range; ADX uses recursively smoothed DM/TR and DX. The artifact's indicator comparison reports zero numerical difference where both series are populated, but also reports missing independent values: RSI 1–3 rows per instrument, ATR 13 rows per instrument, ADX 1 row per instrument. The audit text itself acknowledges matching formulas rather than an independently selected canonical implementation. Thus this is a reproducibility check, not yet an independent formula/edge-case validation. Explicitly compare production ATR-SMA against Wilder ATR; add fixtures for all gains, all losses, flat prices, zero denominators and gaps before accepting the indicator gate.

The ledger contains 1,005 rows, but the report does not expose per-instrument/per-segment reconciliations of execution dates, fees and ending equity against both `bot._simulate_backtest` and `bot.run_backtest`. The reported aggregate/full and train/OOS statistics are not sufficient proof of this three-way reconciliation. No profitability conclusion is drawn.

## Instrument result snapshot from the artifact (historical, unverified data)

| Instrument | Full trades | Full ending equity | Full max drawdown | OOS start | OOS trades | OOS net P&L |
|---|---:|---:|---:|---|---:|---:|
| VUSA.L | 152 | £9,541.13 | -5.49% | 2023-12-12 | 63 | -£90.09 |
| VUAG.L | 92 | £9,762.35 | -4.21% | 2024-09-04 | 36 | -£114.33 |
| MSFT | 128 | £10,685.04 | -3.71% | 2023-12-08 | 33 | +£38.86 |
| AAPL | 129 | £10,146.75 | -5.16% | 2023-12-08 | 45 | -£12.29 |

These are not accepted results: the underlying vendor history, FX timestamp alignment, and ledger reconciliation remain open. The artifact used one 70/30 split, not three chronological OOS folds, and only 0.10% per-side cost is documented in its config.

## Independent provider investigation and retrieval status

HF Market Data (`hfmarketdata.io`) publicly documents stock/ETF daily bars and three distinct adjustment modes: unadjusted, split-adjusted and split-plus-dividend-adjusted. Its public example endpoint is keyless. A third-party technical data-source profile reports US stock coverage back to 2000 and describes the adjusted series' rebasing behaviour; it also reports the data archive was current only through 2026-08-07 in its 2026-08-12 probe. This is a promising independent source for AAPL/MSFT, but not evidence of a current 2026-12-19 download. A direct download attempt from this execution environment failed at DNS resolution for `www.hfmarketdata.io`; **no HF Market Data raw files were retrieved, no source file hashes can be asserted, and the adjustment basis of any local AAPL/MSFT dataset is not established.** Do not substitute the indexed example payload for a raw file.

For London ETFs, Morningstar's public XLON historical pages show only a one-month date range in the indexed page; FT's VUSA page says only one year's worth can be viewed at a time. QuantShare describes an LSE downloader but does not provide the underlying provider's raw downloadable feed as a freely accessible, independently verifiable file. No lawful free full-history VUSA.L/VUAG.L source has been confirmed in this run.

## Gate decision

**OVERALL: NO-GO. DATA REJECTED for the four-instrument audit pending resolution. NO TRADE.**

Blockers:
1. 36 VUSA.L and 161 VUAG.L adjusted OHLC relationship violations unresolved.
2. XLON expected sessions 2025-10-24 and 2026-03-06 absent from both ETF datasets.
3. 45 VUAG.L zero-volume rows and 56 rows with volume <=100 require source-level adjudication.
4. Missing source download timestamp, raw-source hashes and provider revision provenance in the V64 artifact.
5. No retrieved HF Market Data raw AAPL/MSFT files; direct request blocked by DNS resolution in this runtime. Its default sample is split-and-dividend adjusted, but an explicit adjustment-mode raw response was not obtained.
6. No verified independent free full-history XLON ETF file feed.
7. No exact US-close USD/GBP observation set aligned to the same eligible timestamps.
8. No complete three-way custom-ledger / `_simulate_backtest` / `run_backtest` reconciliation with per-trade dates and fee checks.
9. No three-fold OOS / 0.10%, 0.25%, 0.50% per-side cost / matched buy-and-hold audit.

No production account files, hosted Streamlit state, credentials, broker connectivity, AWS resources, deployment settings or live trading state were accessed. No order was submitted.
