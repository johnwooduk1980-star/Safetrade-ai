# SAFETRADE discrete verification report — 2026-12-29 09:34 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** This was one discrete check. No signal was enabled and no order was submitted. No live Streamlit state, protected `paper_state.json`, Trading 212 account, broker, AWS account/resources, production configuration, deployment, or main-branch merge was accessed or changed. V24 remains rejected. Approved risk limits remain 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction, and 5% maximum drawdown.

## Fresh source research — 09:34 UTC

### US equities

1. **Market History** documents a public, no-key daily OHLCV endpoint for US stocks. Its free dated range is limited to the latest two years, with one request per address every 30 seconds. This is a useful recent independent cross-check, but not a complete replacement for the frozen multi-year audit. Documentation: https://getmarkethistory.com/docs/guides/download-historical-price-data and https://getmarkethistory.com/docs/quickstart .
2. An actual attempt to retrieve AAPL CSV from the documented endpoint was made from the research runtime. The runtime failed DNS resolution (`Temporary failure in name resolution`); no file was received, so no row count, retrieval timestamp for a successful download, or SHA-256 hash is claimed. The web retrieval endpoint also did not expose the CSV bytes.
3. **Marilux**'s historical download page says daily files are free for up to five tickers, with split/dividend adjustments and a configurable unadjusted option. It describes the daily bar convention as first regular-session trade for open and the closing-auction price for close. However, its Terms last updated 2026-12-24 restrict results from free CSV files to the user's own internal research and prohibit commercial use of results from free CSV files. Since SAFETRADE is being developed as a commercial product, this free-data route is not accepted for product-facing research or signals. No account, trial, subscription, or purchase was made and no Marilux CSV was downloaded. Sources: https://marilux.dev/en/data and https://marilux.dev/en/terms .
4. Market History and Marilux remain candidate sources only until actual raw files are retrieved, preserved, hashed, and reconciled. Two transformations from one vendor will not be counted as independent feeds.

### USD/GBP FX

1. Market History's FX history includes GBPUSD tick-derived one-second bid bars, but full-range 1s/1m access requires a key and paid bars; the no-key route provides only the newest 100 daily bars. Its FX bars are bid-side quotes, not a two-sided bid/ask stream. This does not meet the required historical execution-conversion evidence on its own. Sources: https://getmarkethistory.com/data/fx/history and https://getmarkethistory.com/docs/limits .
2. A promising alternative is Dukascopy historical GBPUSD tick data via the open-source `dukascopy-node` downloader. Its published format carries millisecond UTC timestamps and both ask and bid prices on each tick; documented GBPUSD tick history begins 2003-05-04. This could support exact US-close alignment and correct bid/ask inversion, subject to direct-source retrieval, data-licence review, and row-level timestamp checks. No tick file was downloaded or hashed in this check. Sources: https://www.dukascopy-node.app/download-free-forex-tick-data and https://www.dukascopy-node.app/instrument/gbpusd .
3. A tick source would need to be sampled at the exact eligible XNAS close (or under a predeclared maximum staleness rule) and preserve the appropriate quote side. Daily FX closes, hourly bar-start timestamps, or a single bid-only series are not accepted as same-time executable conversion evidence.

### London ETFs

Official LSE historical products provide one-off historical downloads and daily updates, but no free anonymous complete historical OHLC download was identified in this lookup. No LSE purchase or subscription was made. VUSA.L and VUAG.L remain blocked on independent raw and adjusted history, corporate-action metadata, currency-scale confirmation, and venue/listing-specific session reconciliation. Official page: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products .

## CI — revisioned JSON state-store matrix

Workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649

Latest job listing after an explicit retry of the cancelled macOS job:
- Ubuntu job `162393572792`: completed success.
- Windows job `162393571324`: completed success.
- macOS job `162393568627`: queued; **not passed**.

Important evidence qualification: the fetched Ubuntu and Windows job logs contain runner timestamps from 2026-12-24 and check out commit `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`. They show 26 revisioned-store tests passed on Ubuntu; Windows ran 26 tests with 2 POSIX-only skips; both logs show 23 signed-manifest/S3 tests and 9 dashboard/PaperBroker integration tests with 4 subtests passed. The returned log timestamps do not prove these tests ran against the current 2026-12-29 V64 research branch head. Treat them as completed evidence for the logged commit, not fresh verification of today's research changes. Mac job remains queued.

The retry was accepted through GitHub Actions. No branch protection or repository settings were changed.

## PRs and security

- PR #7 remains open and draft: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7 . No merge/deploy. Its description confirms S3 remains opt-in and that AWS bucket policy, versioning, encryption, IAM, lifecycle retention, automated schedule, and real restore are not configured.
- PR #19 remains open and draft as a stacked fee-level ledger change: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/19 . The PR body records 69 Ubuntu tests and 4 subtests on 2026-12-23; Windows/macOS completion is not established here.
- GitHub connector does not expose repository branch-protection or code-scanning/Dependabot alert inventory endpoints in this run. Main-branch protection and dependency alert status therefore remain **unverified**; no settings changed.
- AWS remains design/research only. No credentials or AWS account access were used.
- Hosted Streamlit paper-account export remains outstanding. Protected `paper_state.json` was not accessed.

## Research status

| Instrument | Status | Remaining blockers |
|---|---|---|
| VUSA.L | DATA REJECTED | 36 artifact OHLC range exceptions; independent LSE data; corporate actions; GBP/GBp scale; expected sessions |
| VUAG.L | DATA REJECTED | 161 artifact OHLC range exceptions; 45 zero-volume observations; independent LSE data; corporate actions; currency scale; expected sessions |
| MSFT | DATA REJECTED | No independent CSV retrieved/hashed; only a two-year no-key candidate identified; exact-close two-sided FX unresolved |
| AAPL | DATA REJECTED | No independent CSV retrieved/hashed; only a two-year no-key candidate identified; exact-close two-sided FX unresolved |

The V64 artifact remains Yahoo/yfinance auto-adjusted data. Its confirmed counts for that artifact remain VUSA.L 36 OHLC range exceptions and VUAG.L 161 exceptions plus 45 zero-volume rows. No anomaly was repaired, interpolated, or dropped. Missing candidate sessions 2025-10-24, 2026-03-06, 2026-12-18 and 2026-12-21 remain unresolved at instrument level.

No full indicator/backtest/OOS/cost/buy-and-hold audit was rerun because the data and FX acceptance gates remain closed. The custom ledger is still not proven exactly equal to both `bot._simulate_backtest` and `bot.run_backtest` by instrument and segment. Independent EMA/RSI/ATR/ADX edge-case fixtures remain incomplete. Synthetic stop-loss diagnostics were not rerun in this check.

**Final: NO-GO / NO TRADE.** Do not enable signals or consider demo readiness until independent market history, exact-close FX, indicator fixtures, trade-ledger parity, PaperBroker regressions, and approved read-only paper-account state are all evidenced.


## Additional PR #7 CI inspection — 09:34 UTC

GitHub's pull-request workflow listing for PR #7 head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa` returned:
- S3 backup integration workflow `51599289469`: completed success. Its fetched job log reports OSV `No known vulnerabilities found`, 2 targeted Pillow CVE tests passed, and full test suite 64 passed with 4 subtests passed.
- SAFETRADE PR workflow `51599289520`: completed success. Its fetched log reports 26 revisioned-store tests, 2 persistence tests, 14 S3 adapter tests, and 9 dashboard/PaperBroker tests passed (the integration job also reports 9 tests).
- Revisioned-store/backup-auth workflow `51599289455`: startup_failure with no job rows returned. A retry of failed jobs was accepted; no retry result is yet available.

Evidence qualification: the fetched logs for the successful PR workflows also contain runner timestamps on 2026-12-24 and check out the PR head above. They are useful completed evidence for that commit, but they do not establish that tests ran against the V64 research branch's current documentation commit on 2026-12-29. The startup-failure retry remains pending.

The V64 branch report file was verified after creation. Report blob SHA: `49ead176da8322460c2f661a71e8e751f21b0f43`.
