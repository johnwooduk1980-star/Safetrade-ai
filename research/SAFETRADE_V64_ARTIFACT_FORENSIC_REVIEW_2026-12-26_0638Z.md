# SAFETRADE V64 artifact forensic review — 2026-12-26 06:38Z

## Decision

**NO-GO / NO TRADE.** This is a forensic review of the existing V64 artifact, not a fresh independent market-data validation. The artifact is demonstrably Yahoo Finance via yfinance with `auto_adjust=True`; it cannot satisfy the independent-source requirement. No market-data API response could be retrieved during this run because external DNS resolution failed in the execution environment. No strategy, production, or account state was changed.

## Artifact identity and integrity

- Workflow run: `47863153265` — completed 2026-12-07 16:11Z, conclusion success; job `reproducible-audit` completed successfully.
- Source commit: `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`.
- Artifact: `16079447798`, `safetrade-v64-reproducible-audit`, 1,268,715 bytes, created 2026-12-07 16:11:10Z.
- ZIP SHA-256 verified locally: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- Audit generation timestamp recorded inside `audit.json`: `2026-12-07T16:11:09.372865+00:00`.
- Provider declaration: `Yahoo Finance via yfinance; auto_adjust=True; interval=1d; actions=True`.
- The artifact does not include raw HTTP response, provider request URL/headers, download timestamp, provider revision identifier, or source-side row-count evidence. The generated timestamp is not proof of retrieval time.

## Preserved file hashes and row counts

Counts below are CSV data rows (header excluded); hashes are SHA-256 of the exact extracted CSV bytes.

| File | Rows | SHA-256 |
|---|---:|---|
| AAPL-adjusted-ohlc.csv | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| MSFT-adjusted-ohlc.csv | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| VUAG_L-adjusted-ohlc.csv | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| VUSA_L-adjusted-ohlc.csv | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| equity-curves.csv | 18,804 | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |
| indicator-comparison.csv | 9,406 | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| trade-by-trade-ledger.csv | 1,005 | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |

The audit JSON reports source_rows one higher than each corresponding CSV count: VUSA 2,524 vs 2,523; VUAG 1,912 vs 1,911; MSFT/AAPL 2,513 vs 2,512. This is an unresolved provenance/counting discrepancy, not a validated exclusion. The JSON says zero invalid/incomplete exclusions, which conflicts with the row-level OHLC checks below.

## Reproduced row-level checks on the archived files

Checks applied: Low <= Open/Close <= High, Low <= High, all OHLC strictly positive; duplicate source dates; volume <= 1.

| Instrument | CSV rows | OHLC range violations | Volume <= 1 | Duplicate dates |
|---|---:|---:|---:|---:|
| VUSA.L | 2,523 | 36 | 0 | 0 |
| VUAG.L | 1,911 | 161 | 46 | 0 |
| MSFT | 2,512 | 0 | 0 | 0 |
| AAPL | 2,512 | 0 | 0 | 0 |

Examples confirm the range test is not merely a high/low label inversion: VUSA 2017-03-27 has Close 31.024954 above High 31.016156; VUAG 2019-05-16 has Close 39.810001 above High 39.430000. VUAG volume<=1 includes zero-volume rows 2019-05-14 and 2019-05-15 and the volume-one row 2019-05-16. All 36 VUSA and 161 VUAG rows remain unresolved and must not be silently repaired or dropped.

Because the source is Yahoo auto-adjusted OHLC, the anomaly pattern could involve vendor adjustment handling or vendor data defects; this artifact alone cannot distinguish those causes from invalid underlying observations. Corporate-action/dividend fields are present, but there is no independent corporate-action or raw-price comparison. **Classification remains unresolved.**

## Expected sessions and FX

The artifact contains date-only daily bars and no exchange-calendar reconciliation. It does not establish expected-session completeness or resolve the previously identified candidate missing XLON sessions 2025-10-24 and 2026-03-06. No row-level official exchange evidence was present in this artifact. The requested dated missing-session list remains outstanding.

MSFT and AAPL are treated in a GBP equity ledger, but no timestamped USD/GBP observations, exact US session-close alignment, quote-currency metadata, or conversion provenance are included. USD instrument performance/GBP ledger results are therefore not independently auditable.

## Indicator and ledger audit limitations

- The artifact's numerical indicator comparison reports zero maximum difference on overlapping rows for EMA, RSI, ATR and ADX, but it also reports independent missing values (RSI 1–3, ATR 13, ADX 1 depending on instrument). The audit explicitly says the independent implementation uses the same stated formulas; this is reproducibility, not independent canonical validation.
- No known edge-case fixture results are included for all-gain, all-loss, flat, zero-denominator, or gap inputs. RSI zero-loss NaN is acknowledged; production ATR SMA versus Wilder ATR is not explicitly compared in this bundle.
- The trade ledger has 1,004 data rows, but this artifact does not present a per-instrument/per-segment reconciliation against both `bot._simulate_backtest` and `bot.run_backtest` for trade counts, ending equity, fees, drawdown and exact execution dates. No such parity is established here.
- The audit uses one chronological 70/30 split, not the required three chronological OOS periods. It uses 0.10% per-side cost only, not the 0.10%, 0.25%, 0.50% cost grid with documented spread/slippage and matched buy-and-hold comparisons.

Reported OOS results in this unvalidated Yahoo-derived run: VUSA.L -£90.09 (63 trades), VUAG.L -£114.33 (36), MSFT +£38.86 (33), AAPL -£12.29 (45). These figures are not performance claims and must not be used for trade readiness; their source, FX and audit gates fail.

## Fresh public-source search and retrieval attempt (2026-12-26)

- Market History documentation states that US-stock daily bars are available without a key for up to two years, with one dated request per address every 30 seconds. It does not provide VUSA/VUAG coverage in the no-key path. Documentation: https://getmarkethistory.com/docs/quickstart and https://getmarkethistory.com/docs/guides/download-historical-price-data
- FinancialData documentation advertises more than 20 years of daily history and 300 records per request for US/international stocks, but this run did not establish a no-key lawful download path or retrieve any rows: https://www.financialdata.net/documentation
- Alpha Vantage documents 25+ years but requires a user API key; not used because no account/key may be created or requested: https://www.alphavantage.co/documentation/
- LSE states its source historical products are obtained through one-off historical purchase or subscription; the free Total Market Volume report is a volume corroboration product, not a complete OHLC series: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products
- Direct retrieval attempts to the FinancialData and Market History API endpoints failed in this execution environment with DNS resolution error `[Errno -3] Temporary failure in name resolution`. No payload, timestamp, row count, or data hash was produced.

## CI / repository status checked

- V64 workflow run 47863153265: 1 job, completed success (historical workflow only; it does not remedy the data-quality failures above).
- Current V64 branch head at review: `82dcaa6099b75a5a0d88b06eab465636c9445854`; this report-only branch already contains the earlier provider-search note. No push workflow run was returned for that head.
- PR #7 remains open and draft; head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`. The latest checked PR checks: S3 integration tests success; SAFETRADE PR workflow success; revisioned JSON state-store workflow: Ubuntu success, Windows success, macOS cancelled (not passed). No successful macOS log evidence was available in this check.
- Main and V64 research branch metadata both report branch protection disabled. No settings were changed. (A separate direct protection endpoint returned 403 due integration permissions; branch metadata itself reports `protected:false`.)
- No AWS account, credentials, bucket, policy, or restore operation was accessed. PR #7 remains design/test code only.

## Required next steps

1. Restore DNS/network access and retrieve permitted independent US daily data for MSFT/AAPL; preserve provider responses and hashes. Resolve full-history coverage gap beyond Market History's free two-year window.
2. Obtain independent lawful LSE/VUSA/VUAG historical OHLC; otherwise mark those datasets DATA REJECTED. Obtain exchange calendar evidence and investigate each disputed row and missing session individually.
3. Obtain timestamped FX aligned to the exact eligible US session close and establish currency metadata/GBP-pence scale.
4. Correct audit provenance/counts and explicitly record every exception; validate indicator edge fixtures including ATR SMA vs Wilder and RSI zero-loss NaN.
5. Reconcile each trade against both production backtest functions, then run three OOS periods and the full cost/benchmark grid only after data gates pass.
6. Complete a fresh successful macOS state-store CI run and inspect logs.

No code, strategy, production settings, account state, or AWS resources were changed. Protected Streamlit paper state was not accessed. Approved risk settings remain untouched; V24 remains rejected.
