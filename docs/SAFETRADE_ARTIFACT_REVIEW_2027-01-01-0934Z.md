# SAFETRADE artifact review — 2027-01-01 09:34 UTC

## Scope and safety
Discrete verification check. Research-only. No broker connection, hosted Streamlit account, protected production `paper_state.json`, AWS account, credentials, orders, deployment, or merge were accessed. No market-data rows were repaired, interpolated, or removed. Approved risk settings remain 0.5% risk/trade, 1% daily loss limit, 20% maximum position fraction, and 5% maximum drawdown. V24 remains rejected.

## Original V64 workflow and artifact
- Workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265
- Job: `146782338935`, `reproducible-audit`, completed success; all listed steps completed successfully.
- Artifact: `16079447798`, `safetrade-v64-reproducible-audit`, 1,268,715 bytes, created 2026-12-07 16:11:10 UTC, expires 2027-03-07.
- Downloaded ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- Audit generation timestamp in `audit.json`: 2026-12-07T16:11:09.372865Z. A separate source download timestamp is not recorded.
- Crucial provenance finding: `audit.json` explicitly identifies the source as Yahoo Finance via yfinance, `auto_adjust=True`, daily interval, actions enabled. This is not an independent provider and cannot satisfy the independent-data gate.

## Artifact file integrity
SHA-256 values calculated from the downloaded artifact members:
- `audit.json`: `298016135031bcb5ee1d63488339eef1d39937fec5cd844b7d5267623f150e5c`
- `VUSA_L-adjusted-ohlc.csv`: `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342`
- `VUAG_L-adjusted-ohlc.csv`: `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3`
- `MSFT-adjusted-ohlc.csv`: `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615`
- `AAPL-adjusted-ohlc.csv`: `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47`
- `indicator-comparison.csv`: `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a`
- `trade-by-trade-ledger.csv`: `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069`
- `equity-curves.csv`: `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209`

## Data and audit defects found
The OHLC CSV member row counts are VUSA.L 2,523; VUAG.L 1,911; MSFT 2,512; AAPL 2,512. The JSON metadata reports source_rows 2,524; 1,912; 2,513; 2,513 respectively, but valid_completed_bars one lower in each case. It also reports zero excluded invalid/incomplete rows for all four. The one-row difference and exclusion accounting are therefore unexplained and internally inconsistent.

- VUSA.L: 36 finite OHLC range inversions; one additional non-finite observation is reported by the archived exception inventory. No zero-volume rows. CSV member contains 2,523 rows.
- VUAG.L: 161 finite OHLC range inversions; one additional non-finite observation is reported by the archived exception inventory; 45 zero-volume rows and 46 rows with volume <= 1. CSV member contains 1,911 rows.
- MSFT and AAPL: no OHLC range inversion was found in a direct scan of the archived CSV members. This does not validate provenance, corporate actions, expected sessions, or currency conversion.
- The artifact does not include an exchange-calendar expected-session reconciliation or a dated missing-session register. Previously disputed XLON dates 2025-10-24 and 2026-03-06 remain unresolved.
- The data is adjusted OHLC. No independent corporate-action / adjustment-basis reconciliation is included. The VUSA/VUAG anomalies cannot be classified as vendor adjustment behaviour, corporate-action treatment, or invalid data from this artifact alone.

## Indicator review
The artifact compares EMA, RSI, ATR and ADX values and reports zero numerical difference for populated rows. Its own limitations state the independent implementation deliberately uses the same stated formulas; this demonstrates numerical reproducibility, not independent validation against canonical/reference formulas.

Missing independent values recorded in `audit.json`:
- VUSA.L: RSI 3, ATR 13, ADX 1.
- VUAG.L: RSI 2, ATR 13, ADX 1.
- MSFT: RSI 1, ATR 13, ADX 1.
- AAPL: RSI 3, ATR 13, ADX 1.

No all-gains, all-losses, flat-series, zero-denominator, or gap fixtures are included in the artifact. The requested production ATR SMA versus Wilder ATR difference is not documented there. RSI zero-loss NaN is acknowledged as a limitation, but no separate accepted policy/fixture evidence is supplied. Indicator gate remains unresolved.

## Backtest and ledger review
The artifact includes 1,005 trade-ledger rows with entry/exit dates, prices, quantities, itemised entry/exit fees, gross and net P&L. It does not include a reproducible comparison of the custom ledger against both `bot._simulate_backtest` and `bot.run_backtest`, nor a per-instrument/per-segment fee-total comparison and execution-date equality assertion.

The archived single chronological split and OOS results are descriptive only. The audit uses one per-side cost of 0.10%, not the required 0.10%, 0.25%, and 0.50% grid with documented spread/slippage. It does not provide three chronological OOS periods or matching-cost buy-and-hold benchmarks. No profitability or readiness claim is made.

## Current branch and CI status
- V64 branch current head recorded in the latest branch report: `79ead69d89b61e9f14d6ba9ec0dbc94c6eb61e7b`.
- No push workflow was returned for that head in this check. No fresh CI pass is claimed.
- The original successful artifact run tested a different historical commit and its success does not resolve the defects listed above.
- PR #7 remains open and draft at head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`. Push runs 51599282749 and 51599282649 completed successfully. PR runs 51599289469 and 51599289520 completed successfully. PR run 51599289455 remains startup_failure with zero jobs, so no job logs exist. No merge/deploy.
- Three-platform state-store evidence on workflow 51599282649: macOS job 162920767420 passed; Windows 162920769763 passed; Ubuntu 162920770795 passed. This is historical evidence for PR #7's head, not a fresh V64 run.
- Branch protection was previously reported disabled; no settings changed. AWS remains design-only.

## Independent data and FX discovery this check
- LSE Data Shop / official historical data is the authoritative route for exchange data, but its historical products require client purchase/subscription or permissioned access: https://marketdata.londonstockexchange.com/historical-home and https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products.
- EODData LSE history requires free registration and paid historical access for up to 30 years: https://www.eoddata.com/download.aspx?e=LSE. Not used because account creation / payment is disallowed.
- Candl Replay documents public free GBP/USD OHLC candles with UTC candle-start timestamps and up to one year per file; older history is a paid Pro feature. This may support a future FX research candidate but does not itself prove an exact executable US session-close quote or supply the four equity datasets: https://candlreplay.com/free-forex-data/.
- No raw independent equity dataset or FX file was downloaded in this check. No new market-data file hashes are claimed.

## Decision
OVERALL NO-GO — NO TRADE. All four instruments remain DATA REJECTED for the full independent-history gate. Outstanding blockers: complete independent raw OHLC, row-level ETF anomaly and session reconciliation, verified currency/adjustment metadata, exact timestamp-aligned USD/GBP observations, independent indicator fixtures, three-period OOS/cost/benchmark audit, and full production execution/fee/ledger reconciliation. An approved read-only hosted paper-account export also remains outstanding. The protected production paper account remains untouched.
