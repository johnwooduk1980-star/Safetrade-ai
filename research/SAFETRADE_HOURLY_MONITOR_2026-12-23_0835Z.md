# SAFETRADE hourly verification — 2026-12-23 08:35 UTC

## Disposition

**DATA REJECTED / NO-GO / NO TRADE.** This is a discrete research check. No order, signal, deployment, merge, AWS operation, Trading 212 access, Streamlit Community Cloud access, or read/write of protected production paper_state.json occurred.

## Fresh public market-data findings

### GetMarketHistory

Current documentation and Explore pages were rechecked on 2026-12-23:

- US consolidated-tape stocks dataset covers AAPL and MSFT, with raw daily bars; splits and dividends are separate corporate actions. Regular US session is 09:30–16:00 New York.
- The no-key daily route supports the latest 100 bars for all datasets, and a dated range within the latest two years for stocks/us, with a one-request-per-address/30-second limit.
- Dataset coverage page says stocks/us latest data is 2026-12-21; the free US daily sample is suitable only for recent diagnostic checks, not a complete frozen multi-year replacement.
- Daily bars use UTC bar-open timestamps; they are not an exact-close FX observation.
- The FX datasets expose 1s/1m/1h history, but no actual USD/GBP series was downloaded or timestamp-reconciled in this run.

Sources:
- https://getmarkethistory.com/docs/guides/download-historical-price-data
- https://getmarkethistory.com/docs/guides/historical-stock-market-data
- https://getmarkethistory.com/docs/bars
- https://getmarkethistory.com/docs/datasets-live
- https://getmarkethistory.com/data/stocks/us

An actual API retrieval through the available browser route failed as inaccessible. No raw CSV/Parquet was obtained; no file hash, row count or download timestamp is claimed. Do not describe this provider as a completed independent data feed.

### London ETF provenance and currency

Fresh Vanguard product pages identify the GBP London listing for VUAG as exchange ticker VUAG, Bloomberg VUAG LN, Reuters VAVUAG.L, ISIN IE00BFMXXD54 and SEDOL BH3JG59. They separately identify the USD London listing as VUAA.L. This is useful instrument identity evidence and warns against confusing fund base currency with the traded listing currency.

Vanguard's published table shows GBP and USD price columns for the same fund; examples include 17 Dec 2026 US$139.4843 and £108.7000. This is not daily OHLC and cannot be substituted for traded OHLC. Currency scale metadata for the historic source rows remains outstanding.

Sources:
- https://www.vanguard.co.uk/professional/product/etf/equity/9694/sp-500-ucits-etf-usd-accumulating
- https://www.londonstockexchange.com/en/resources/markets-products/business-days

A fresh search did not obtain an independent full-history VUSA.L/VUAG.L exchange OHLC file. Yahoo remains the sole source in the current V64 manifest; adjusted and unadjusted pulls from Yahoo are not independent providers.

### FX

A public free source, Candl Replay, advertises UTC-start 1-minute FX candles including GBP/USD since 2016. Because the timestamp is the candle start, it does not by itself prove an executable observation at the exact US session-close instant. No raw FX file was retrieved and no aligned close conversion is accepted.

Source: https://candlreplay.com/free-forex-data/

## Current repository and pull-request state

Repository: https://github.com/johnwooduk1980-star/Safetrade-ai

### PR #7

PR #7 remains open and draft at previously verified head 6c9046111b04f31a73f001e560f01effb2c40e00:
https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7

The GitHub integration returned:
- Run 47923539068 (PR persistence/backup): completed success. Listed revisioned-store, persistence/fail-closed, S3 adapter, signed manifest/restore, dashboard reconciliation and compile steps succeeded.
- Run 47923539230 (S3 integration): completed success. pip-audit, compile and pytest steps succeeded.
- Run 47923529127 (push S3 integration): failed at pip-audit; compile and pytest were skipped.
- Run 47923529121 (push revisioned store): previously recorded failed overall; macOS cancelled.
- Run 47923539109 (revisioned store): Ubuntu job 158361006455 success; Windows job 158360913862 success; macOS job 158360910696 completed cancelled. macOS is not passed or queued.

The failure at pip-audit in push and success in PR context remain inconsistent. The Pillow 13.0.0 / CVE-2026-137940 report has not been independently resolved. No bypass, suppression, dependency upgrade or security clearance is claimed.

### New draft work discovered

- PR #19, “Expose dated, fee-level paper and backtest execution ledger”, opened 2026-12-22 19:57 UTC. Draft and unmerged. It proposes recording historical session dates, unique trade IDs, entry/exit dates, fill prices, quantities, gross values, entry/exit fees and net P&L, and exposing train/test/full ledgers from run_backtest. Its body explicitly records that its initial CI stopped at pip-audit on Pillow 13.0.0 / CVE-2026-137940; compile and pytest were skipped. Fresh cross-platform CI is outstanding. This is directly relevant to the unresolved production ledger evidence, but is not yet verified.
  https://github.com/johnwooduk1980-star/Safetrade-ai/pull/19
- PR #18, “Correct Wilder indicators and add independent out-of-sample validation”, remains draft. It proposes Wilder RMA and new edge-case tests, but its own body says it has not yet been executed by Actions. It also relies on Yahoo/Stooq reconciliation; provider independence, symbol mapping and corporate-action basis still require proof.
  https://github.com/johnwooduk1980-star/Safetrade-ai/pull/18
- PR #17 proposes opt-in Trading 212 demo order helpers. It is draft/unmerged; do not enable its write switch or submit an order. This monitor does not authorize order placement.
  https://github.com/johnwooduk1980-star/Safetrade-ai/pull/17

### V64

The latest code-bearing audit evidence remains workflow 50257749856 on commit 912ae47f9558d5a0e1319753a4f8d1a0336e82a5, Ubuntu job 155008480301, artifact 17209360473, SHA-256 64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175. The later report commits are documentation-only. No new V64 code test was run for this report.

The prior report's findings remain open: 36 VUSA.L and 161 VUAG.L OHLC range inversions, VUAG.L 45 zero-volume and one one-unit-volume observation, unresolved missing expected XLON instrument observations, and production execution-date/fee proof. Both 24 Oct 2025 and 6 Mar 2026 remain expected XLON sessions, but instrument-specific reason for missing bars is not established.

## Workstream status

| Workstream | Status |
|---|---|
| V64 market-data audit | Blocked by independent raw data and row-level exceptions |
| EMA/RSI/ATR/ADX | Existing 25 reference/FX fixtures recorded; further accepted production/reference parity not established by this run |
| Custom ledger vs production | PR #19 proposes required fields; not yet CI-verified |
| PaperBroker accounting/recovery | Existing PR #7 CI passes; additional full regression and live account evidence remain separate |
| State-store CI | Ubuntu passed; Windows passed; macOS cancelled |
| Synthetic stop-loss diagnostics | No new test run claimed |
| PR #7 | Draft; no merge/deploy |
| AWS | Design only; no AWS resources configured or verified |
| Branch protection/security settings | No settings changed; full settings recheck unavailable |
| Streamlit paper-account export | Outstanding; protected state untouched |

## Demo-trade gate

**NO TRADE.** No instrument is READY FOR USER REVIEW.

Outstanding gates include complete independently sourced and reconciled OHLC, exact-close FX for USD signals, verified currency scaling, production execution-date/fee ledger, current approved read-only paper-account state and balance, and a fresh completed-candle signal. Do not infer any of these from public page snippets.

Approved risk configuration remains 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction and 5% maximum drawdown. V24 remains rejected. No profitability claim is made.
