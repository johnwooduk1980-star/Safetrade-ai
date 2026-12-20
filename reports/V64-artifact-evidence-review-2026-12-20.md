# V64 audit evidence review — 2026-12-20

## Disposition

**DATA REJECTED / NO-GO.** This is a forensic review of the existing V64 artifact, not a replacement audit and not evidence of trade readiness. No source observations were repaired, interpolated, or dropped. No strategy parameters were changed. No paper-account state was accessed.

- Workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265
- Artifact: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798
- Artifact SHA-256 (GitHub digest): `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`
- Artifact run head: `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`
- Audit generated: `2026-12-07T16:11:09.372865Z`
- Provider recorded by audit: Yahoo Finance via yfinance, `auto_adjust=True`, daily, `actions=True`.

## Source file inventory and SHA-256

The ZIP contains eight files. Hashes below are calculated from the downloaded ZIP contents during this review.

| File | Rows / bytes | SHA-256 |
|---|---:|---|
| AAPL-adjusted-ohlc.csv | 2,513 data rows / 256,624 bytes | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| MSFT-adjusted-ohlc.csv | 2,512 data rows / 254,568 bytes | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| VUAG_L-adjusted-ohlc.csv | 1,911 data rows / 181,304 bytes | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| VUSA_L-adjusted-ohlc.csv | 2,523 data rows / 248,902 bytes | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| audit.json | 13,726 bytes | `298016135031bcb5ee1d63488339eef1d39937fec5cd844b7d5267623f150e5c` |
| equity-curves.csv | 1,625,121 bytes | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |
| indicator-comparison.csv | 2,232,468 bytes | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| trade-by-trade-ledger.csv | 214,910 bytes | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |

The audit JSON reports source row counts one greater than the corresponding OHLC CSV data rows for **all four instruments** (VUSA 2,524 vs 2,523; VUAG 1,912 vs 1,911; MSFT 2,513 vs 2,512; AAPL 2,513 vs 2,512). This count discrepancy is unexplained and must be reconciled against the actual downloader response before the evidence is accepted. The CSV archive timestamps are 2026-12-07 16:11; the report does not record an independent retrieval timestamp or raw provider response hash.

## OHLC and volume exceptions

The independent range predicate used in this review was: `High >= max(Open, Close, Low)` and `Low <= min(Open, Close, High)`.

- **VUSA.L:** 36 of 2,523 rows violate the OHLC range predicate. No zero-volume rows were found; none of the 36 range exceptions had low volume (minimum volume among them: 65,402). Example dates include 2017-03-27, 2017-06-22, 2017-07-07, 2017-07-17, 2017-08-18, 2017-09-13, 2017-09-18, 2017-10-10, 2017-11-02 and 2018-01-24.
- **VUAG.L:** 161 of 1,911 rows violate the OHLC range predicate. 45 rows have zero volume; 56 rows have volume <=100. Some range exceptions have implausibly sparse volume (examples: 2019-05-16 volume 1; 2019-06-19 volume 10; 2019-06-20 volume 121; 2019-07-08 volume 24). This overlap requires row-level review, not automatic exclusion.
- These are observed data-quality failures in the supplied adjusted series. The available artifact cannot establish whether each came from vendor adjustment/field construction, corporate-action handling, stale/incorrect bars, or source errors. It contains no raw unadjusted companion series or corporate-action reconciliation. Therefore classification remains **unresolved**, not presumed corporate-action behaviour.

The audit currently says zero excluded invalid/incomplete rows despite the above predicate failures. That is inconsistent with the requested strict data gate. Preserve all original rows and publish an explicit exception ledger before any exclusion policy is considered.

## Exchange-session and currency evidence gaps

- No XLON/XNAS calendar version, expected-session count, missing-session list, duplicate-date report, or incomplete-bar list is present in the artifact.
- The user-identified XLON dates **2025-10-24** and **2026-03-06** remain unverified against an authoritative calendar in this review. They must remain explicit unresolved exceptions until each is reconciled.
- Currency metadata is not embedded in the CSVs or audit JSON. GBp/GBX/GBP scaling cannot be proven from this artifact. No silent pence conversion is permitted.
- The audit records adjusted OHLC but no source-level adjustment basis/revision ID beyond yfinance's `auto_adjust=True`; vendor revision history is unavailable.

## Indicator and ledger limitations

- EMA comparison reports zero numerical difference, but the report does not show independent implementation provenance or fixture coverage for all-gain/all-loss/flat/zero-denominator/gap cases.
- RSI has independent missing values (VUSA 3, VUAG 2, MSFT 1, AAPL 3); ATR has 13 per instrument; ADX has 1 per instrument. The JSON notes RSI zero-loss NaN, but does not include the requested explicit production ATR SMA versus Wilder ATR comparison or edge-case test results.
- The stated independent implementation uses the same stated formulas; zero differences alone do not establish an independent reference implementation.
- The artifact provides one custom ledger and reported trade counts, but no reconciliation output against both `bot._simulate_backtest` and `bot.run_backtest` for counts, ending equity, fees, drawdown and per-trade execution dates. The fee schedule is reported as 0.10% per side only; no 0.25% / 0.50% sensitivity, documented spread/slippage, or aligned buy-and-hold comparison is evidenced.

## Historical performance figures — informational only, not accepted

The existing audit reports OOS windows beginning 2023-12-12 (VUSA.L), 2024-09-04 (VUAG.L), and 2023-12-08 (MSFT/AAPL). Reported OOS trades: VUSA 63, VUAG 36, MSFT 33, AAPL 45. Reported OOS net P&L: -£90.09, -£114.33, +£38.86, -£12.29 respectively. These figures are reproduced only to identify the existing artifact's outputs; they are **not validated results** and must not be represented as profitability evidence. The 5% drawdown gate is exceeded in at least one full-history instrument (AAPL reports 5.16498%; VUSA 5.489848%).

## Required next corrections

1. Obtain lawful independent OHLC for all four instruments. HF Market Data advertises no-signup access for US equities and ETFs, but this review could not retrieve raw API payloads from the execution environment; no HF files or hashes are claimed. Its public description is at https://www.hfmarketdata.io/ and a documented AAPL daily sample is described at https://www.hfmarketdata.io/ (search result captured 2026-12-20).
2. London ETF history remains blocked on a genuinely independent full-history source. LSE historical products are offered through its Data Shop as one-off or subscription datasets (https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products); EODData describes registration and paid historical access (https://www.eoddata.com/download.aspx?e=LSE). Neither was downloaded. Do not buy, register, or start a trial.
3. Add exchange-calendar expected-session reconciliation and a dated, row-level missing-session report; investigate 2025-10-24 and 2026-03-06 explicitly.
4. Add explicit currency metadata and independent price-scale checks; require same-market-close timestamped USD/GBP observations for US bars.
5. Add independent indicator fixtures, document SMA ATR versus Wilder ATR and RSI zero-loss behaviour, and reconcile both production backtest entry points against the detailed ledger.
6. Add cost cases 0.10%, 0.25%, 0.50% per side plus explicit spread/slippage and matching buy-and-hold; retain the existing OOS boundaries.
7. Re-run and inspect completed CI logs on Ubuntu, Windows and macOS. No platform is marked passed in this review.

**Trade gate:** NO TRADE. Independent market data, XLON session reconciliation, currency/FX alignment, indicator edge cases, execution/fee ledger reconciliation and approved read-only paper-account export are not evidenced. The protected Streamlit `paper_state.json` was not read or modified. Approved risk settings remain unchanged: 0.5% per trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown. No orders were submitted.
