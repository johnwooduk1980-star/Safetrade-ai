# SAFETRADE monitor — 2026-12-27 15:35 UTC

## Decision

**NO-GO / NO TRADE.** Discrete monitor check only. No orders, broker connection, production deployment, merge, production configuration change, or access to protected `paper_state.json`.

## New independent-source research

### US daily bars: Market History

The current public documentation states that no-key daily bars for US stocks are available for any selected date range within the last two years, one dated request per source address every 30 seconds. Its documented endpoint supports CSV/Parquet, and bars are stored raw (not split/dividend adjusted) with corporate actions separately available. This is potentially sufficient to obtain >250 completed sessions for MSFT and AAPL over a two-year window, but does not cover the entire ten-year V64 history.

Documentation:
- https://getmarkethistory.com/docs/guides/download-historical-price-data
- https://getmarkethistory.com/docs/guides/historical-stock-market-data
- https://getmarkethistory.com/docs/api/reference

Attempted direct public API retrieval for MSFT and AAPL from the available web interface; both endpoint opens returned inaccessible/internal-error responses. No source CSV was retrieved, no file hash is claimed, and no indicator/backtest was run on this source. Do not infer data from documentation.

### London ETFs

- Morningstar's public VUAG daily history search result currently shows GBP OHLCV for 18, 21, 22, 23 and 24 December 2026. 18 Dec: O 108.64 / H 110.72 / L 108.56 / C 110.68 / volume 320,460; 21 Dec: O 111.28 / H 111.74 / L 110.90 / C 111.28 / volume 476,596. This independently corroborates that VUAG traded on two dates missing from the Yahoo-derived source file.
- The same Morningstar 24 Dec VUAG row is not identical to LSE's 24 Dec quote/trade recap. This remains a source/venue coverage reconciliation item; neither source is silently preferred.
- LSE's historical data products include unnormalised time-and-sales, best prices and end-of-day summaries, with one-off historical downloads or subscriptions. No purchase or account creation was made. Public product documentation does not itself supply the required historical files.
- Morningstar VUSA daily page is discoverable, but the available search result only supplies a limited recent window; no complete ten-year VUSA file was retrieved.

Links:
- https://www.morningstar.com/etfs/xlon/vuag/historical-data
- https://www.morningstar.com/etfs/xlon/vusa/historical-data
- https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products

### FX

Dukascopy's public documentation confirms that tick downloads include bid/ask with Unix-millisecond UTC timestamps, and 1-minute/daily candle endpoints exist. This is a technically suitable candidate for exact-close alignment only after actual tick data is downloaded and sampled at the required XNAS close. No ticks were retrieved in this run; synchronized FX remains unverified.

https://www.dukascopy-node.app/download-free-forex-tick-data

## Reconciliation of supplied prior exception CSV

The attached file `v64-row-exceptions-2026-12-27.csv` was re-read directly in this run.

- SHA-256: `2fabcd41bb325c283002a3548d81ba3a64e46ba95482cb8e0a2c8c4b06e61358`
- 291 rows, 11 columns; no non-finite OHLC values in this CSV; no duplicate (ticker, source_date, exception_type) keys.
- VUSA.L: 36 OHLC_RANGE rows.
- VUAG.L: 161 OHLC_RANGE, 45 ZERO_VOLUME, 49 LOW_VOLUME_LT_1000 rows.

This resolves the apparent 291-versus-199 count mismatch from the earlier narrative: 291 is the older mixed exception register (OHLC plus volume flags), while the newer V64 artifact's 199-row `all-excluded-rows.csv` is an OHLC-invalid-only file (37 VUSA + 162 VUAG, including one non-finite OHLC observation per instrument). These are different artifact versions and scopes, not interchangeable totals. Preserve both files and their respective hashes; do not overwrite the old register.

## Calendar and current completed-candle checks

- Nasdaq's official 15 Dec 2026 holiday alert confirms US equities close early at 1 p.m. ET on 24 Dec 2026 and are closed 25 Dec 2026. The next scheduled regular session is 28 Dec 2026.
- Sunday 27 Dec is not a regular XNAS or XLON session. No new completed daily candle exists today.
- The previously disputed XLON dates 24 Oct 2025 and 6 Mar 2026 remain unresolved for both VUSA.L and VUAG.L. No primary venue trade files or complete independent row-level evidence were obtained for these dates.
- Currency remains GBP for the London ETF quote series; do not apply pence scaling. MSFT/AAPL remain USD and require exact-close timestamped USD/GBP FX.

## CI and connected GitHub checks

### V64 audit
- Workflow 51534174718: completed success.
- Commit tested: `3e0ef3ba10217088a88f9bdef9377e4686edc098`.
- Job `reproducible-audit`: all 17 reported job steps completed successfully, including reference/FX regressions, compile, corrected audit and artifact upload.
- Artifact 17746058043; SHA-256 `f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`.

### PR #7
- Pull-request commit: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.
- S3 integration PR workflow 51599289469: success; all reported steps successful.
- PR verification workflow 51599289520: success; persistence/backup job completed all reported steps.
- Revisioned JSON store PR workflow 51599289455: overall failure because macOS job 161105379964 was cancelled; Ubuntu and Windows jobs passed with all listed test and compile steps successful.
- Revisioned JSON store push workflow 51599282649: Ubuntu and Windows passed. macOS job 161175149399 was cancelled. A targeted rerun was accepted by GitHub; replacement macOS job 161198211489 was observed queued at the time of this report. No macOS pass is claimed.
- GitHub Actions run/job logs are not downloadable through this connector response (job steps/statuses are visible). Do not claim raw log inspection where logs_url is null.

Links:
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649
- https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7

The V64 branch search confirms `v64-reproducible-market-audit` exists. Fetching its 14:35 report confirms its earlier recorded commit is documentation-only. A push-workflow lookup for the previously stated V64 head `becd42bcc9e85c0df63e6fa1ff410d46740b1ff5` returned no associated runs. No fresh branch-head SHA or V64 push CI pass is asserted from that lookup.

Main branch protection and GitHub code-scanning status remain unverified through the current connected permissions. No repository settings changed.

## Remaining blockers

1. Full independent ten-year OHLCV for all four instruments.
2. All 36 VUSA and 161 VUAG historical range rows individually classified, plus each non-finite row and volume anomaly.
3. Independent evidence for XLON 24 Oct 2025 and 6 Mar 2026.
4. Exact-close synchronized FX observations for MSFT/AAPL.
5. Direct production per-trade execution-date and fee trace.
6. Three chronological OOS folds, 0.10/0.25/0.50% per-side costs, documented spread/slippage and matched-cost buy-and-hold.
7. Completed macOS CI job with successful logs.
8. Approved read-only Streamlit paper-account export remains outstanding.

## Safety and trade decision

All four instruments remain **DATA REJECTED for trade-readiness**. **NO TRADE / NO-GO.** The current account export remains outstanding; protected `paper_state.json` was not read or modified. Preserve risk settings: 0.5% risk per trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown. AWS remains design-only; no credentials or resources accessed. V24 remains rejected. No profitability claim, signal activation, order, merge or deployment.
