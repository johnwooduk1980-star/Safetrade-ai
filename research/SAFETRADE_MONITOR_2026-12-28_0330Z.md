# SAFETRADE monitor — 2026-12-28 03:30 UTC

## Decision

**NO-GO / NO TRADE.** This is one discrete monitor check. No order, broker connection, deployment, merge, production configuration change, or access to the protected Streamlit `paper_state.json` occurred.

## Repository and audit provenance

- Repository: `johnwooduk1980-star/Safetrade-ai`.
- V64 research branch: `v64-reproducible-market-audit`, observed head `518521a68b06bb6b29a47e982c5a3d6d59b34ff1` (documentation-only monitor report, 2026-12-27 15:36 UTC).
- The referenced V64 workflow `47863153265` tested older head `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`; job `146782338935` completed successfully. This is not a current-head CI pass.
- Artifact `16079447798`, `safetrade-v64-reproducible-audit`, downloaded and inspected. GitHub digest and recomputed ZIP SHA-256 both equal `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- Artifact contains only Yahoo Finance/yfinance daily `auto_adjust=True` exports, indicator comparison, equity curves and custom trade ledger. It contains no raw provider-response files, vendor revision ID, original download response hash, download-time provenance beyond generated timestamp, or expected-session calendar reconciliation.

## Artifact file inventory and SHA-256

| File | Rows (excluding header) | SHA-256 |
|---|---:|---|
| VUSA_L-adjusted-ohlc.csv | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| VUAG_L-adjusted-ohlc.csv | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| MSFT-adjusted-ohlc.csv | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| AAPL-adjusted-ohlc.csv | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| indicator-comparison.csv | 9,406 | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| trade-by-trade-ledger.csv | 1,005 | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |
| equity-curves.csv | 18,804 | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |

The archived CSV row counts are one lower than the `audit.json` `source_rows` for each instrument. The artifact does not identify the missing source row. No reconstruction or silent row removal was attempted.

## Direct row checks

Recomputed from the downloaded artifact CSVs:

- VUSA.L: 36 rows fail the basic OHLC range invariant. No volume-zero or volume-below-1,000 rows.
- VUAG.L: 161 rows fail the same OHLC range invariant; 45 volume-zero rows; 46 rows with volume <= 1; 94 rows with volume < 1,000.
- MSFT and AAPL: zero basic OHLC range-invariant failures.
- Candidate XLON dates 2025-10-24 and 2026-03-06 are absent from both ETF files. This confirms absence from this vendor extract only; it does not prove those dates were exchange sessions or that the venue had no trades.
- These rows remain **unclassified**: adjusted-field/vendor transformation, corporate-action handling and invalid source data cannot be distinguished without raw trade/quote evidence and corporate-action records. All 36/161 exceptions and the VUAG volume anomalies remain preserved and unresolved.

## New independent-source findings

### London ETF history

- Morningstar's current VUAG XLON historical page lists 24 Dec 2026 OHLC 112.20 / 112.38 / 112.14 / 112.22, volume 171,514. This is independent recent-date corroboration, not a full history file. Its table does not unambiguously declare whether prices are GBP or GBp. A separate Morningstar VUAG report labels the close in GBX (11,258.47), so do not combine these displays or scale them until field-level currency metadata is established.
- A current Morningstar VUSA search result resolves to XFRa, not XLON. It is not accepted as an independent XLON VUSA observation.
- The LSE official historical catalogue documents source historical products, one-off downloads and subscriptions; no account, trial or purchase was made. Its free T+1 total-market-volume product is volume corroboration, not OHLC history.

References:
- https://www.morningstar.com/etfs/xlon/vuag/historical-data
- https://lt.morningstar.com/1c6qh1t6k9/etfreport/default.aspx?BaseCurrencyId=GBP&CurrencyId=GBP&SecurityToken=0P0001HZW3%5D22%5D0%5DETEXG%24XLON&id=0P0001HZW3
- https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products

### US daily bars and FX

- Market History documents no-key daily OHLCV requests for US tickers over any range within the last two years, with raw unadjusted bars and separate corporate-action adjustment options. This is a promising independent source for a two-year MSFT/AAPL sample, not the full existing ten-year V64 span.
- Direct API retrieval was attempted from the current web/container path but returned inaccessible/internal errors. No MSFT/AAPL CSV was obtained, so no raw hash or independent candle comparison is claimed.
- Dukascopy documentation confirms tick data carries Unix-millisecond UTC timestamps and bid/ask. No USD/GBP ticks were retrieved or aligned to the exact XNAS close; FX remains unverified.

References:
- https://getmarkethistory.com/docs/guides/historical-stock-market-data
- https://getmarkethistory.com/docs/guides/download-historical-price-data
- https://www.dukascopy-node.app/download-free-forex-tick-data

## Indicator and ledger gates

- The artifact's EMA comparisons match numerically, but reference and independent calculations reuse the same stated formulas. This does not independently validate canonical behaviour or edge cases.
- RSI zero-loss NaN observations and ATR 13-row warm-up gaps are present in the comparison output. All-gain, all-loss, flat-series, zero-denominator and gap fixtures are not evidenced as independently run here.
- Production ATR SMA versus Wilder ATR remains unresolved.
- The 1,005-row custom ledger is not reconciled three ways against `bot._simulate_backtest` and `bot.run_backtest` for each instrument/segment, including exact execution dates, fees, ending equity and drawdown.
- No complete OOS / three-fold / multi-cost (0.10%, 0.25%, 0.50%) / spread-slippage / matched-cost buy-and-hold audit was run because the source, calendar, currency and ledger gates remain open.

## CI, PR #7 and security status

- PR #7 remains open and draft, not merged. Current head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`; 74 commits, 24 files. No PR code changes were made.
- PR verification run `51599289520`: completed success. Its job logs include 26 revisioned-store tests, 2 signed-manifest/backup tests, 14 backup tests, 9 dashboard integration tests and 9 legacy checks (separate commands; do not sum as unique tests without accounting for overlap).
- S3 integration run `51599289469`: completed success. Raw job log confirms OSV `pip-audit` reported no known vulnerabilities, 2 Pillow advisory tests passed, and 64 tests plus 4 subtests passed.
- Revisioned JSON store matrix PR run `51599289455`: Ubuntu and Windows jobs completed successfully; macOS job `161452519001` was cancelled. Raw Ubuntu and Windows logs were retrieved. Each ran 26 store tests (Windows skipped 2 POSIX-only cases), 23 signed-manifest/backup tests, and 9 dashboard tests plus 4 subtests. macOS has no completed successful log and is **not passed**.
- Push matrix run `51599282649` also ended failure; current branch run listing shows no later successful macOS completion. A cancelled macOS job log fetch returned 404 (no log object).
- Main branch and V64 branch API metadata both report `protected=false`; do not change settings. Code-scanning and Dependabot alert endpoints were not available through the connected GitHub read path, so alert state remains unverified.

Links:
- https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649

## Operational boundaries and remaining blockers

- No approved read-only Streamlit Community Cloud export is available. The protected live `paper_state.json` was not read, reset, written or modified; account balance/positions/trades are unknown in this run.
- Preserve approved limits: risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%.
- AWS remains design/research only. No AWS credentials, account access, resource configuration or real restore evidence.
- V24 remains rejected; no tuning/rescue.
- Daily-bar stop-loss work remains synthetic/research-only; no live or broker state.
- Overall blockers: independent full OHLCV for all four instruments; row-level classification for VUSA/VUAG exceptions; XLON calendar/trade evidence for candidate dates; unambiguous GBP/GBp metadata; synchronized same-close FX; independent indicator edge fixtures; three-way trade-ledger parity; completed macOS matrix; approved read-only paper-account state; and current dependency/security alert visibility.

**Instrument status:** VUSA.L DATA REJECTED; VUAG.L DATA REJECTED; MSFT DATA REJECTED; AAPL DATA REJECTED. **Overall NO-GO / NO TRADE.** No readiness alert and no order.
