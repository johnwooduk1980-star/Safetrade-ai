# SAFETRADE discrete verification report — 2026-12-28 06:36 UTC

## Scope and safety
One discrete scheduled check only. Research/paper-only. No production state, protected live `paper_state.json`, Streamlit Cloud export, Trading 212 account, broker credentials, AWS account/resources, order, deployment or merge was accessed or changed. Risk settings remain 0.5% per trade, 1% daily loss limit, 20% maximum position fraction and 5% maximum drawdown.

## V64 branch and source evidence
- Branch: `v64-reproducible-market-audit`
- Exact current head observed from GitHub branch API: `2ff5d1c1cf8a4096751c4bc607d4cb4c09cf5fb4`
- Previous report commit: `2ff5d1c1cf8a4096751c4bc607d4cb4c09cf5fb4` (the 05:38Z report; no code correction in this check).
- Original workflow/artifact: `47863153265` / `16079447798`.

### New source provenance finding
The public Pubmarks datasets repository advertises AAPL and MSFT daily OHLCV CSV histories, but inspection of its own fetcher at `scripts/python/yf/lib/ohlcv_fetch.py` shows it imports `yfinance` and calls `yf.download`. This is Yahoo Finance-derived and therefore **not independent** for this audit. It is explicitly rejected as a second source, even though its CSV is publicly downloadable. No data was imported.

Market History documentation describes a no-key US daily-bars preview (latest 100) and a dated US daily range up to two years. Direct API URL retrieval through the available web retrieval channel failed for both AAPL and MSFT. No source file, download timestamp, row count or SHA-256 hash is claimed. Its daily OHLC availability does not provide proof of exact-close FX alignment.

The LSE instrument page identifies relevant daily/total-market-volume views and states GBX trades are displayed in GBP for value-traded presentation. That display convention is not sufficient to infer raw historical OHLC currency units. No complete LSE OHLC data was retrieved. LSE Total Market Volume is a potential free volume evidence source, not a replacement for full OHLC history.

FX sources inspected:
- Data in Harmony describes historical minute and tick FX, but offers it as a commercial service.
- FXMacroData intraday reference-rate endpoint requires an active subscription and API key.
- XE historical data is rate-frequency/package dependent.
No freely accessible timestamped USD/GBP observations at exact XNAS session-close timestamps were retrieved. FX remains blocked; do not substitute daily or hourly-start bars.

### Outstanding ETF exceptions
Previously identified exceptions remain unclassified:
- VUSA.L: 36 adjusted OHLC range anomalies.
- VUAG.L: 161 adjusted OHLC range anomalies and 45 zero-volume observations.
- Candidate missing XLON sessions: 2025-10-24 and 2026-03-06.
No row-level source comparison, corporate-action attribution or official calendar proof was completed. No observations were repaired or silently dropped.

## CI and PR #7
PR #7 remains open, draft, unmerged, at head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

- PR workflow run `51599289520`: completed success; job `159483759036`; 9 dashboard/PaperBroker integration tests passed and 4 subtests passed; compileall completed.
- S3 workflow run `51599289469`: completed success; job `159483758485`; 64 tests passed plus 4 subtests; Pillow regression 2 passed; OSV reported no known vulnerabilities.
- Revisioned-store push run `51599282649`: Ubuntu job `161525458214` completed success; Windows job `161525458877` completed success; macOS job `161525456626` was cancelled.
- A retry of the macOS job was accepted. Latest jobs query shows new macOS job `161549620832` queued; Ubuntu `161549622081` and Windows `161549623429` are completed successful. macOS is not passed.
- Revisioned-store PR workflow run `51599289455` remains `startup_failure` with no jobs exposed. This PR-event check remains blocked/unverified.

Actual Ubuntu log: 26 revisioned-state tests passed; 23 signed-manifest/S3 tests passed; 9 dashboard/PaperBroker tests and 4 subtests passed.
Actual Windows log: 26 revisioned-state tests ran with 2 POSIX-only tests skipped; 23 signed-manifest/S3 tests passed; 9 dashboard/PaperBroker tests and 4 subtests passed.
These are isolated CI fixtures; no protected production state was accessed.

## Repository security
GitHub branch API reports both `main` and `v64-reproducible-market-audit` as unprotected. No settings were changed. OSV in the successful S3 workflow reported no known vulnerabilities; Dependabot and GitHub code-scanning alert inventory remains unverified.

## Still not evidenced
- Independent complete OHLCV files for all four instruments, with download timestamps, row counts and SHA-256 hashes.
- All 36 VUSA.L and 161 VUAG.L row-level exception explanations; the 45 zero-volume VUAG.L rows; official XLON session reconciliation.
- Verified GBP/GBp/GBX/GBXP source metadata and scale.
- Exact-close timestamped USD/GBP FX.
- Independent EMA/RSI/ATR/ADX fixtures and explicit production ATR-SMA versus Wilder / RSI zero-loss-NaN reconciliation.
- Custom ledger versus `bot._simulate_backtest` and `bot.run_backtest` across each instrument and the preserved three OOS segments.
- Three-segment multi-cost and buy-and-hold comparisons.
- Approved read-only Streamlit Community Cloud paper-account export.
- Successful macOS retry and PR-event matrix logs.

## Decision
**NO-GO / NO TRADE.** All four instruments remain DATA REJECTED for the requested full audit. No profitability claim, signal or order is authorised. Continue only with isolated research and synthetic stop-loss diagnostics. AWS remains design-only; no resources or controls are claimed configured or verified.
