# SAFETRADE discrete verification report — 2026-12-29 12:37 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** One discrete check only. No orders, signal enablement, broker access, Streamlit export, protected paper_state.json access, AWS access, deployment, production changes, or merges.

## V64 original artifact re-retrieved and inspected

- Workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265
- Artifact ID: 16079447798
- Downloaded again through the connected GitHub integration at 2026-12-29 12:37 UTC.
- ZIP SHA-256 independently recomputed: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53` (matches the previously recorded hash).
- Eight archive files; archive member timestamps 2026-12-07 16:11.
- audit.json generated_utc: 2026-12-07T16:11:09.372865Z.
- Source declared: Yahoo Finance via yfinance, auto_adjust=True, interval=1d, actions=True.
- The original report does not record a distinct source download timestamp. Archive timestamps are not treated as proof of download time.

### Actual CSV rows and hashes

| File | Actual CSV rows | SHA-256 |
|---|---:|---|
| VUSA_L-adjusted-ohlc.csv | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| VUAG_L-adjusted-ohlc.csv | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| MSFT-adjusted-ohlc.csv | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| AAPL-adjusted-ohlc.csv | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |

Date coverage: VUSA.L and MSFT/AAPL 2016-12-07 through 2026-12-04; VUAG.L 2019-05-14 through 2026-12-04.

**New provenance discrepancy:** audit.json records source_rows 2,524 / 1,912 / 2,513 / 2,513 respectively, one more than the actual corresponding CSV row counts. It reports zero excluded incomplete/invalid rows. This mismatch is unresolved and must be corrected in the audit generator/provenance, without inventing or dropping a row.

### Recomputed row-level exceptions

Using the invariant high >= max(open, low, close) and low <= min(open, high, close):

- VUSA.L: 36 OHLC-range-invalid rows.
- VUAG.L: 161 OHLC-range-invalid rows.
- VUAG.L: 45 zero-volume rows and 11 rows with volume 1–99; some overlap with OHLC exceptions.
- No VUSA.L zero-volume or sub-100-volume rows in this artifact.

A row-level CSV register was generated from the original, unmodified source rows. It includes instrument/date, all OHLCV fields, dividend/split fields and explicit exception flags. It contains 244 unique flagged rows (OHLC, zero-volume or low-volume categories); it does not repair or exclude any row.

Register SHA-256: `ab5cef702e7ac12933bcd240c28eadfa93f2fcbc2e8d63111079eb3669f80ef0`.

Local research file: `/mnt/data/SAFETRADE_V64_row_exceptions_2026-12-29.csv`.

### Missing sessions and interpretation

The audit investigation still identifies 2025-10-24 and 2026-03-06 as expected XLON sessions absent from the ETF series. Instrument-specific corporate-action/suspension evidence has not been obtained. No attribution to corporate action or vendor adjustment is asserted. These are unresolved missing observations.

The 36/161 OHLC range failures are invalid candle geometry in the adjusted file. Because adjustment factors may be applied inconsistently to OHLC components, vendor adjustment behaviour remains a hypothesis only; source-level raw data and corporate-action factors are needed to classify each row. The 45 zero-volume VUAG.L rows and 11 low-volume rows require exchange-level volume confirmation; zero volume is not silently treated as a holiday or valid traded session.

## Indicator and backtest status

The artifact's own comparison reports exact equality for its recorded EMA/RSI/ATR/ADX calculations on compared rows, but this is not an independent canonical implementation validation. Edge-case fixtures (all gains/losses, flat, zero denominator, gaps), Wilder ATR versus production rolling-SMA ATR, and RSI zero-loss NaN semantics remain to be independently tested.

The audit's reported full/train/OOS metrics remain provisional outputs from Yahoo-adjusted data. No new backtest, 3-fold OOS, multi-cost, buy-and-hold or trade-ledger parity run was performed. Production execution dates and fee reconciliation remain unresolved. No profitability claim is made.

## Fresh public data-source lookup

- Market History documentation says free no-key daily US stock data covers only the latest two years; longer historical ranges and other data require an API key/account: https://getmarkethistory.com/docs/guides/download-historical-price-data
- Dukascopy Node documentation describes tick-level bid/ask records with millisecond UTC timestamps, suitable in principle for exact-close FX analysis: https://www.dukascopy-node.app/downloading-tick-data and https://www.dukascopy-node.app/output-formats
- The Dukascopy candidate has not been downloaded, hashed or matched to XNAS closes in this check.
- LSE official historical datasets are one-off purchases or subscriptions through the Data Shop: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products

No complete independent OHLC data or synchronized FX file was retrieved. All four instruments remain DATA REJECTED for the complete verification gate.

## CI and PR #7

PR #7 is still open, draft, unmerged. Head: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

- S3 integration push run 51599282749: success.
- S3 integration pull_request run 51599289469: success.
- SAFETRADE PR pull_request run 51599289520: success.
- Revisioned store/backup-auth pull_request run 51599289455: startup_failure; zero job records returned.
- Revisioned store/backup-auth push run 51599282649: latest attempt has Ubuntu and Windows successful; macOS job is now queued after an explicit retry.

The completed Ubuntu and Windows job logs are dated 2026-12-24, not 2026-12-29. Both show 26 revisioned-store tests, 23 combined signed-manifest/S3 tests, and 9 dashboard/PaperBroker tests plus 4 subtests; Windows skips two POSIX-specific directory-fsync tests. The PR integration logs from 2026-12-24 show 64 full-suite tests plus 4 subtests and a successful OSV audit. No fresh 2026-12-29 completion is claimed. macOS is queued, not passed.

The cancelled macOS job 162461732382 was explicitly retried; new job ID 162494456635 is queued.

## Repository/security and safety

- Repository metadata reports main and V64 branch as unprotected; no settings changed.
- Detailed main protection endpoint was previously HTTP 403.
- Dependabot/code-scanning alert inventories remain unverified.
- PR #7's own description confirms AWS bucket policy, versioning, encryption, IAM, lifecycle retention, schedule and real restore are not configured. AWS remains design-only.
- Streamlit Community Cloud paper-account export remains outstanding. Protected live `paper_state.json` was not accessed.
- Approved risk limits remain 0.5% per trade, 1% daily loss, 20% maximum position and 5% maximum drawdown. V24 remains rejected.

**Final: NO-GO / NO TRADE** for VUSA.L, VUAG.L, MSFT and AAPL.