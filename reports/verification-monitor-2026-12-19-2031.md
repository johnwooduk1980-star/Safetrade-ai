# SAFETRADE verification monitor — 2026-12-19 20:31 UTC

## Decision

**DATA REJECTED / NO-GO / NO TRADE.** This was a discrete read-only review plus retrieval and hashing of the latest completed V64 audit artifact. No order, signal, broker action, deployment, merge, production-state read/write or AWS operation occurred. Protected `paper_state.json` was not accessed.

## V64 branch and CI

- Branch: `v64-reproducible-market-audit`.
- HEAD observed before this report: `b799dd69a6ca13ec25751202d615a54fc719d3a9` (report-only commit dated 2026-12-19 19:37:48 UTC).
- Latest completed V64 workflow found: [50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), commit `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`, completed success 2026-12-18 08:32:41 UTC. Its Ubuntu `reproducible-audit` job and all workflow steps completed successfully. The independent reference/FX regression reported 25 tests passed.
- The workflow run is **not on current HEAD**. A commit-run lookup for `b799dd69a6ca13ec25751202d615a54fc719d3a9` returned no runs. A fresh V64 CI result for current HEAD is therefore not evidenced. The workflow has `workflow_dispatch`, but the connected GitHub actions do not expose a dispatch operation; no code change was manufactured merely to force a run.
- Latest artifact inspected: [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473), 2,934,478 bytes. Downloaded archive SHA-256 recomputed locally: `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175` (matches the previously recorded digest). It contains 25 files, including adjusted/unadjusted source CSVs, row-level observations/exclusions, missing-session list, indicator comparisons, ledger and equity curves.

## Audit findings retained

All four instrument series in the artifact are Yahoo Finance via yfinance. Adjusted and unadjusted requests are two variants from the same vendor, not independent sources. Download window was 2026-12-18 08:33:10–08:33:18 UTC; this is stale for a 2026-12-19 completed-candle decision.

| Instrument | Adjusted rows | Unadjusted rows | Invalid adjusted OHLC rows | Other flags |
|---|---:|---:|---:|---|
| VUSA.L | 2,524 | 2,524 | 36 | 1 incomplete 18-Dec candle |
| VUAG.L | 1,920 | 1,920 | 161 | 45 zero-volume and 1 volume-one row; 1 incomplete 18-Dec candle |
| MSFT | 2,513 | 2,513 | not flagged in report | USD; FX alignment unresolved |
| AAPL | 2,513 | 2,513 | not flagged in report | USD; FX alignment unresolved |

All 36 VUSA.L and 161 VUAG.L range inversions also occur in the same-provider unadjusted variant. Thus the adjusted-price transformation is not established as the cause. Two VUSA rows have same-session dividend metadata, but the unadjusted OHLC is also invalid; this does not establish corporate-action causation. VUAG zero/low volume remains flagged pending venue confirmation. No values were interpolated or repaired.

The downloaded missing-session CSV records both XLON ETFs absent on:
- 2025-10-24
- 2026-03-06
- 2026-12-17

StockAnalysis/S&P Global Market Intelligence spot pages show completed 2026-12-17 bars for both ETFs, supporting a Yahoo/vendor omission on that date, but this is not a full-history downloadable bulk file or direct venue evidence. The two older missing sessions remain unresolved. The 2026-12-18 observations were incomplete at the 08:33 UTC retrieval and excluded without alteration.

Indicator regression: 25 tests passed on the last successful workflow. The report documents all-gains/all-losses/flat/zero-denominator/gap fixtures; production ATR remains rolling SMA while canonical Wilder ATR is separate; production RSI returns NaN when average loss is zero. These are formula/implementation tests, not source-data validation.

Ledger: 20 instrument/segment reconciliation rows report matches for trade count, fee-inclusive net P&L, equity curve, ending equity and drawdown against production-exposed outputs. Exact production per-trade execution dates and itemised fee components are not exposed, so date-by-date production execution and fee-component reconciliation remains incomplete. The full three chronological OOS windows, 0.10%/0.25%/0.50% per-side cost matrix, documented spread/slippage and matched-cost buy-and-hold comparisons have not been completed.

## HF Market Data — raw AAPL/MSFT acquisition

No raw AAPL/MSFT file was obtained, so there are no file hashes, row counts or retrieval timestamps to report.

The public HF Market Data repository README now explicitly says the hosted `hfmarketdata.io` application was removed from its cluster on 2026-09-04 and the former URL is out of service; repository source is available only on request. The README describes separate stock/ETF adjustment datasets `UNADJUSTED`, `adj_split` and `adj_splitdiv`, so the intended adjustment basis can be identified at the dataset-label level, but no actual raw file or per-file metadata can be verified. The README also says original vendor archives are deleted during conversion to Parquet. Do not treat an old indexed API example as a functioning endpoint or as a downloaded file.
- Evidence: https://git.spboucher.ai/hfmarketdata (README; last checked 2026-12-19).
- The indexed public site page still displays an example response, but it predates the shutdown notice and does not establish present availability.

No account, trial, subscription, API key or password was obtained or requested.

## Independent London ETF source

No genuinely independent free full-history VUSA.L/VUAG.L daily OHLCV source was secured.

- StockAnalysis identifies S&P Global Market Intelligence and supplies useful limited rolling-history spot checks, including the 17-Dec-2026 observations, but no complete historical bulk OHLCV export was obtained: https://stockanalysis.com/quote/lon/VUSA/history/ and https://stockanalysis.com/quote/lon/VUAG/history/.
- EODData advertises LSE daily downloads but requires registration; its long-history offering is purchased/subscription data. No account was created: https://www.eoddata.com/download.aspx?e=LSE.
- LSE/LSEG official historical products provide venue-quality data but are commercial/purchase products, not a free full-history feed: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products.
- Vanguard's public historical fund series is not the traded daily OHLCV tape required to resolve high/low/volume anomalies.
- QuantShare's community downloader is a third-party script and does not itself establish an independent full-history source or provenance for the underlying vendor data; its described repair step changes zero OHLC values, so it is not acceptable as an untouched raw evidence feed.

## Remaining hard blockers

1. No lawful, retrievable raw AAPL/MSFT file from HF Market Data; old service is shut down. Its adjustment dataset labels are documented, but no actual file-level adjustment basis can be checked.
2. No independent full-history VUSA.L/VUAG.L OHLCV feed.
3. VUSA.L 36 and VUAG.L 161 disputed OHLC rows remain unreconciled against venue records; zero/low volume observations remain unresolved.
4. XLON sessions 2025-10-24 and 2026-03-06 remain unresolved; 2026-12-17 is supported as a Yahoo omission by an independent limited spot check, not full historical reconciliation.
5. Exact eligible-close USD/GBP observations for MSFT/AAPL are unavailable; daily FX bars are insufficient.
6. GBP/GBp/GBX/GBXP scale still requires complete-series metadata and independent price-scale verification.
7. Production execution dates and itemised fee components are not independently exposed.
8. Fresh V64 CI on current branch HEAD is not evidenced.
9. Current completed-candle history for 2026-12-19 was not independently retrieved; no fresh signal review is permitted.

## Other controls

- Main branch metadata reports `protected=false`; the feature branch was also previously observed unprotected. No settings were changed. The GitHub integration cannot read the branch-protection endpoint requiring admin access (403).
- PR #7 remains open/draft on `safetrade-s3-backup-recovery`, head `6c9046111b04f31a73f001e560f01effb2c40e00`. Its last available push/PR checks are historical 2026-12-07 successes, not fresh current-head evidence. No merge/deploy.
- Dependency audit's last recorded scan found no known vulnerabilities, but current Dependabot/code-scanning alert state remains unreadable through the available connection.
- Revisioned JSON state-store CI platform-by-platform fresh Ubuntu/Windows/macOS job evidence was not obtained in this check; no platform is newly marked passed.
- PaperBroker tests, transaction-recovery diagnostics and synthetic stop-loss tests were not rerun in this check; no new test counts are claimed.
- AWS remains design/research only; no resources, keys, permissions or restore were configured or verified.
- Streamlit Community Cloud export remains outstanding. Protected production `paper_state.json` was not read or changed. Approved risk settings remain 0.5% risk/trade, 1% daily loss limit, 20% max position fraction and 5% max drawdown. V24 remains rejected.

**Overall result: NO-GO / NO TRADE.** None of VUSA.L, VUAG.L, MSFT or AAPL is READY FOR USER REVIEW. No demo order may be submitted.
