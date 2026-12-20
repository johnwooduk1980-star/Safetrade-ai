# SAFETRADE V64 evidence review — 2026-12-20

## Scope and disposition

This is a review of the existing V64 artifact, not a new backtest and not a claim that the market-data or strategy gates have passed. Research only. The artifact is from workflow run **47863153265**, branch `v64-reproducible-market-audit`, head commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`, artifact **16079447798**. GitHub reports the run completed successfully; that establishes workflow completion, not data validity.

**Disposition: DATA REJECTED for the four-instrument historical audit; overall NO-GO. No signal or order.**

## Artifact provenance and integrity

- Provider recorded in `audit.json`: Yahoo Finance via yfinance, daily interval, `auto_adjust=True`, actions enabled.
- Audit generated: `2026-12-07T16:11:09.372865Z`.
- Artifact uploaded: `2026-12-07T16:11:10Z`; artifact ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- The audit does **not** record a distinct provider download/retrieval timestamp, provider revision identifier, or independently sourced raw file. Generated time must not be represented as download time.
- SHA-256 values below are for the CSV members extracted from the ZIP (not the original provider download bytes).

| Artifact member | Rows in CSV | SHA-256 |
|---|---:|---|
| `VUSA_L-adjusted-ohlc.csv` | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| `VUAG_L-adjusted-ohlc.csv` | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| `MSFT-adjusted-ohlc.csv` | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| `AAPL-adjusted-ohlc.csv` | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| `audit.json` | — | `298016135031bcb5ee1d63488339eef1d39937fec5cd844b7d5267623f150e5c` |
| `indicator-comparison.csv` | 9,406 | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| `trade-by-trade-ledger.csv` | 1,005 | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |
| `equity-curves.csv` | 18,804 | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |

The JSON reports source-row counts one greater than the corresponding CSV row counts for all four instruments, while reporting zero excluded rows. That is an unresolved accounting inconsistency: the missing row/exclusion reason must be identified from the extraction pipeline, not inferred or silently accepted.

## London ETF row exceptions

A range exception here means at least one of: Low > High, Open outside [Low, High], or Close outside [Low, High]. These are mechanical checks, not a diagnosis of root cause.

| Instrument | Range exceptions | Zero volume | Volume <= 1 | Duplicate dates | Null fields |
|---|---:|---:|---:|---:|---:|
| VUSA.L | 36 | 0 | 0 | 0 | 0 |
| VUAG.L | 161 | 45 | 46 | 0 | 0 |

- **VUSA.L:** all 36 exceptions are close/open outside the recorded high-low interval; none were excluded. No zero/one-volume observations in this artifact.
- **VUAG.L:** 161 range exceptions; 45 zero-volume and 1 one-unit-volume observations. The first zero-volume observations are concentrated at launch in May 2019, with repeated unchanged OHLC values on multiple sessions. They are retained in the artifact, not excluded.
- These patterns could reflect vendor adjustment/rounding, stale or sparse trading, or bad OHLC construction. The current single-vendor adjusted file cannot distinguish those causes. No corporate-action attribution is made without an independent raw/unadjusted series and issuer action records.
- The 36 and 161 exception dates remain unresolved and must be retained as row-level exceptions. Do not normalize OHLC or drop rows.

## Expected-session exceptions

The supplied CSVs contain no row for either requested date:
- **2025-10-24 (Friday):** missing from VUSA.L and VUAG.L.
- **2026-03-06 (Friday):** missing from VUSA.L and VUAG.L.

Both are weekdays; neither date is among the standard England/Wales bank holidays listed by LSE. They are therefore candidate missing XLON sessions, pending a reproducible official XLON calendar extract and source-level check. Do not insert synthetic candles. A complete dated expected-session reconciliation for the entire history has not yet been produced. The CSVs end on 2026-12-04, so they also do not provide a fresh completed candle for 2026-12-18.

## Indicator evidence

The audit's own limitations state that the independent implementation deliberately uses the same stated formulas. It is therefore a numerical reproduction, not an independent reference-formula validation. The report does not provide the requested edge-case fixtures.

Required next checks:
- EMA: independently specify seed/warm-up convention and compare to a separately implemented reference.
- RSI: explicitly test all-gain, all-loss, and flat series; production zero-loss NaN behaviour is not a usable trading value and must be handled as a fail-closed case, not silently filled.
- ATR: production uses a rolling simple moving average of true range; Wilder ATR uses Wilder's recursive smoothing and is not equivalent. Document and test the difference; do not change parameters to improve results.
- ADX: independently test directional-movement ties, zero denominators, flat series, gaps, and warm-up alignment.

## Ledger and backtest evidence

The artifact contains 1,005 custom-ledger rows and equity curves, but it does not show a row-by-row reconciliation against both `bot._simulate_backtest` and `bot.run_backtest`. Trade counts, ending equity, fees, drawdown and execution dates are therefore not independently proven to reconcile.

The existing run uses one chronological 70/30 split and 0.10% per-side cost. It does not provide three chronological OOS windows, the 0.25% and 0.50% cost cases, documented spread/slippage, or a matching-cost buy-and-hold benchmark. Those requested tests must not be inferred from the current figures.

The recorded single OOS segment metrics (historical research output only; not validated performance claims) are:
- VUSA.L: 63 trades, net P&L -£90.09, ending equity £9,909.91, max drawdown -3.82%.
- VUAG.L: 36 trades, net P&L -£114.33, ending equity £9,885.67, max drawdown -3.71%.
- MSFT: 33 trades, net P&L +£38.86, ending equity £10,038.86, max drawdown -2.54%.
- AAPL: 45 trades, net P&L -£12.29, ending equity £9,987.71, max drawdown -2.44%.

These numbers are not accepted as evidence of profitability or trade readiness because the input data, FX alignment and ledger reconciliation gates remain open.

## Independent feed and FX blockers

The artifact uses Yahoo Finance only. No lawful independent full-history daily OHLC file for all four instruments is included. Public Vanguard product pages expose some historical VUAG prices, and public market pages expose limited historical rows, but this does not establish a complete independent OHLC history for both London ETFs. No verified full-history independent MSFT/AAPL feed or timestamped USD/GBP observation at each exact US session close is attached. Currency/scale provenance must be captured explicitly (GBP versus GBp/GBX/GBXP) before any conversion.

## Next engineering actions

1. Obtain two genuinely independent lawful historical sources where possible; preserve original bytes, provider metadata, retrieval time and hashes. A second transformation of Yahoo data is not independent.
2. Reconcile every exception and every expected XLON/XNAS session, including 2025-10-24 and 2026-03-06; publish a complete missing-session list and exclusion register.
3. Add independently coded indicator reference tests and edge-case fixtures, including production ATR SMA versus Wilder ATR and RSI zero-loss NaN handling.
4. Reconcile custom ledger versus both production backtest entry points by instrument and segment, including every execution date, fee, cash/equity transition and drawdown.
5. Only after data gates pass, run the unchanged strategy over the preserved period with three chronological OOS windows, all three per-side costs, explicit spread/slippage and exactly matched buy-and-hold benchmarks.

## Safety

No production paper-state file, Streamlit account, broker, credential, AWS resource or live configuration was accessed. No orders were submitted. PR #7 remains draft. Keep the approved risk settings unchanged: 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction and 5% max drawdown. V24 remains rejected.
