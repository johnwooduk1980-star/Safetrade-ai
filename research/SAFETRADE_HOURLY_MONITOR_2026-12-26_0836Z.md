# SAFETRADE monitor — 2026-12-26 08:36Z

## Decision

**NO-GO / NO TRADE.** All four watchlist instruments remain DATA REJECTED for trade readiness. This run downloaded and inspected the original V64 artifact ZIP. No new independent market-data rows or FX observations were retrieved. No performance or profitability conclusion is valid.

## Original V64 artifact retrieved and independently inspected

- Workflow: [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265)
- Artifact ID: `16079447798`, `safetrade-v64-reproducible-audit`
- Artifact created: `2026-12-07T16:11:10Z`; artifact source audit generated: `2026-12-07T16:11:09.372865Z`.
- Downloaded in this run; SHA-256 verified against GitHub artifact digest: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- ZIP contains eight files: four adjusted OHLC CSVs, audit.json, equity-curves.csv, indicator-comparison.csv and trade-by-trade-ledger.csv.
- Source explicitly identifies Yahoo Finance via yfinance, `auto_adjust=True`, daily interval and `actions=True`. This is not an independent source.

### Reproduced CSV quality counts

| File/instrument | CSV rows | Impossible OHLC range rows | Volume <= 1 | Duplicate dates |
|---|---:|---:|---:|---:|
| VUSA.L | 2,523 | 36 | 0 | 0 |
| VUAG.L | 1,911 | 161 | 46 | 0 |
| MSFT | 2,512 | 0 | 0 | 0 |
| AAPL | 2,512 | 0 | 0 | 0 |

Range rule: high must be at least the maximum of open, close and low; low must be no greater than the minimum of open, close and high.

VUSA.L examples include 2017-03-27, 2017-06-22, 2017-07-07, 2017-10-10, 2018-01-24 and 2021-04-16. VUAG.L examples include 2019-05-16 (volume 1), 2019-06-19, 2019-06-20, 2019-07-08 and 2019-07-31. VUAG.L zero-volume observations begin at listing-era dates including 2019-05-14 and 2019-05-15; repeated flat OHLC/zero-volume rows persist through the early history. No observation has been repaired or removed.

### Audit JSON defects

- JSON declares `excluded_incomplete_or_invalid_rows: 0` for every instrument despite the 197 reproduced OHLC range violations and 46 VUAG.L volume <= 1 rows.
- JSON `source_rows` is one higher than actual CSV data rows for each instrument: VUSA 2,524 vs 2,523; VUAG 1,912 vs 1,911; MSFT and AAPL 2,513 vs 2,512.
- These discrepancies are not reconciled in the generated report.
- Dates and low-volume rows are preserved in the original artifact CSVs. No official source, corporate-action comparison or independent vendor record was available to classify the observations as a vendor adjustment artefact, corporate-action effect or invalid market data. **Classification remains unresolved; the entire affected ETF datasets remain rejected.**
- Candidate XLON sessions 2025-10-24 and 2026-03-06 remain unverified against an authoritative exchange calendar. No dated official missing-session reconciliation has been completed.

### Indicator and ledger evidence limitations

The audit JSON reports exact numerical matches for EMA, RSI, ATR and ADX on overlapping rows, but its own limitations say the independent implementation uses the same stated formulas and does not establish canonical correctness. It records missing independent RSI values (3 VUSA, 2 VUAG, 1 MSFT, 3 AAPL), 13 missing ATR values per instrument and one missing ADX value per instrument. No independently designed all-gain/all-loss/flat/zero-denominator/gap fixtures are evidenced. Production ATR uses an SMA of true range; a Wilder-smoothed ATR is a different recurrence and must not be conflated. RSI zero-loss behaviour remains NaN in this audit. Neither edge-case behaviour nor production-versus-reference parity is certified.

The artifact contains a custom ledger and equity curves, but does not establish full reconciliation against both `bot._simulate_backtest` and `bot.run_backtest` for each instrument and segment, including every execution date, fee, ending equity and drawdown. No OOS, three-period, multi-cost or matched buy-and-hold audit was rerun because the source-data gates failed.

## Fresh public-source research and access

- [Market History quickstart](https://getmarkethistory.com/docs/quickstart) says the no-account path provides the latest 100 daily bars, and US stocks can be queried back two years; broader pulls require an account/key. This cannot satisfy the full historical four-instrument requirement. API endpoints could not be retrieved through the available web fetch in this run.
- [London Strategic Edge API docs](https://londonstrategicedge.com/docs/api) describe a free Global Markets key for up to ten years. The key requires account provisioning; no account or key was requested or created.
- Stooq is not treated as a verified keyless feed: current search evidence reports API-key requirements introduced around April 2026. Direct CSV endpoints were inaccessible during this run.
- [LSE historical products](https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products) continue to offer historical OHLC/trade data via one-off purchase or subscription; no purchase/account was made.
- Exact-time USD/GBP intraday evidence aligned to US session close remains unavailable. Daily FX values or hourly bar-start timestamps are not accepted as exact-close proof.
- No source-data download timestamp, raw payload hash or row count can be claimed for new market data because no new feed was retrieved.

## CI, PR #7 and controls

PR #7 remains open/draft at head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`. No merge or deployment.

- [PR #7 workflow 51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed success. Actual Ubuntu log: revisioned store 26 tests; signed-manifest/S3 tests 23 passed; dashboard/PaperBroker integration 9 passed; compile step passed.
- [S3 integration 51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed success; 64 tests plus 4 subtests; Pillow regression 2 passed; OSV scan reported no known vulnerabilities for that dependency snapshot.
- [Revisioned store 51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455): Ubuntu success (26 state-store tests; 23 signed/S3 tests; 9 dashboard/PaperBroker tests); Windows success (26 state-store tests, 2 skipped; 23 signed/S3 tests; 9 dashboard/PaperBroker tests); macOS was cancelled.
- The cancelled macOS job was explicitly re-run: job ID `160533704343` returned success from the rerun request and is currently **queued**. It is not a pass until completed logs are inspected.
- The earlier push-triggered revisioned-store run `51599282649` is recorded as failed overall; macOS was cancelled. S3 push run `51599282749` succeeded.
- Main, V64 and PR #7 branches report `protected:false`; no settings changed. The connected GitHub API cannot read the Dependabot alerts endpoint with this integration, so a fresh Dependabot listing is unavailable. The OSV scan above is the only fresh dependency evidence.
- PR #7's description confirms AWS bucket policy, versioning, encryption, IAM, Object Lock, lifecycle, public-access block and real restore are not configured or verified. All tests use mocked S3 and temporary keys/directories. No AWS account or credentials were accessed.
- PR #7 diff includes strategy/configuration and risk-related changes in its branch; this is not authorization to merge or change the protected production strategy. Keep PR draft and do not merge.

## Safety boundaries

No live or demo order, broker connectivity, production deployment/configuration change, main merge, AWS resource change, or access to protected Streamlit Community Cloud `paper_state.json` occurred. The approved read-only paper-account export remains outstanding. Preserve 0.5% risk per trade, 1% daily loss limit, 20% max position fraction and 5% max drawdown. V24 remains rejected. All stop-loss diagnostics remain synthetic-only.

## Next gates

1. Obtain lawful independent full-history daily OHLC for all four instruments without accounts, trials, keys or purchases.
2. Resolve each disputed ETF row and low-volume observation against independent raw trades/prices, corporate actions and authoritative XLON sessions; preserve all source rows.
3. Obtain synchronized exact-US-close USD/GBP data and verify instrument quote currency/GBP-pence scaling.
4. Correct V64 provenance, exclusion counts, calendar reconciliation and independent indicator fixtures.
5. Reconcile ledger against both production backtest functions by instrument and segment before any full performance audit.
6. Inspect the rerun macOS job's completed logs when available.
7. Keep all trade gates closed until the approved read-only paper-account export and every independent validation gate are satisfied.

**Overall: NO-GO / NO TRADE. No profitability claims.**
