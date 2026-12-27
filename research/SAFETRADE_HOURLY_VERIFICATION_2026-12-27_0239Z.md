# SAFETRADE hourly verification — 2026-12-27 02:39 UTC

## Decision

**NO-GO / NO TRADE.** This was one discrete verification check. No signal was generated and no order was submitted. The protected Streamlit Community Cloud `paper_state.json` was not read, exported, reset, written or modified. No production deployment, configuration change, merge or AWS operation occurred.

## V64 archived artifact reinspection

- Research branch: `v64-reproducible-market-audit`, head observed: `92ec856cc8f079e7eb201360174e8b0b484db788`; branch protection disabled.
- Historical run: [workflow 47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265), commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`, completed success 2026-12-07 16:11:14 UTC. One Ubuntu job completed successfully.
- Artifact 16079447798, `safetrade-v64-reproducible-audit`, 1,268,715 bytes. GitHub artifact digest and independently computed ZIP SHA-256 match: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- ZIP member hashes (hashes of archived CSV/JSON files, not raw vendor response bytes):
  - VUSA_L-adjusted-ohlc.csv: 2,523 rows; SHA-256 `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342`.
  - VUAG_L-adjusted-ohlc.csv: 1,911 rows; SHA-256 `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3`.
  - MSFT-adjusted-ohlc.csv: 2,512 rows; SHA-256 `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615`.
  - AAPL-adjusted-ohlc.csv: 2,512 rows; SHA-256 `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47`.
  - audit.json: SHA-256 `298016135031bcb5ee1d63488339eef1d39937fec5cd844b7d5267623f150e5c`.
  - indicator-comparison.csv: 9,406 rows; SHA-256 `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a`.
  - trade-by-trade-ledger.csv: 1,005 rows; SHA-256 `df9ed0e893e59266f474515f6e53b4b990a2d80ef087a6135c8c8fb4954f069`.
  - equity-curves.csv: 18,804 rows; SHA-256 `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209`.

### Findings retained as unresolved

- Provider is Yahoo Finance via yfinance, daily, `auto_adjust=True`, actions requested. The artifact lacks original HTTP response bytes, raw-response hashes, vendor revision IDs and original download-completion timestamps. The ZIP/member hashes above do not fill that provenance gap.
- CSV row counts are one below each `audit.json.source_rows` count. The one-row discrepancy per instrument is unexplained.
- Recomputed finite adjusted-range inversions in this archived snapshot: VUSA.L 36; VUAG.L 161. No rows were silently changed or dropped. The summary nevertheless reports zero excluded invalid rows, so it does not evidence rejection/exclusion of these records.
- VUSA.L: zero zero-volume rows; low-volume minimum 7,646. VUAG.L: 45 zero-volume rows and one volume=1 row; the low/zero observations require trade-tape corroboration. The archive alone cannot classify them as vendor placeholders, corporate-action effects or invalid exchange records.
- No duplicate session dates were found in these CSVs. Candidate missing XLON sessions 2025-10-24 and 2026-03-06 remain unresolved; no authoritative instrument-level session/trade-tape evidence was retrieved in this check.
- The artifact's indicator comparisons have zero numeric differences for shared values, but the reference and production use the same stated formulas. The archived summary reports RSI/ATR/ADX missing-value differences and does not prove independent canonical formula/edge-case coverage. Later branch tests cover all-gain/all-loss/flat, gap true range, SMA-vs-Wilder ATR and currency timestamp fixtures, but this run did not execute those tests or inspect their current logs.
- The archived trade ledger does not establish three-way per-instrument/per-segment reconciliation of custom ledger, `bot._simulate_backtest` and `bot.run_backtest` including exact production execution dates and separately attributable fees. No parity claim is made.
- Archived results are not suitable for profitability claims: one per-side 0.10% cost only; no complete multi-cost/spread/slippage and matching buy-and-hold audit; source history is not independently verified.

## Independent-source lookup this check

- [Market History US equity data guide](https://getmarkethistory.com/docs/guides/historical-stock-market-data) describes consolidated-tape US daily bars as raw/as-traded, with corporate actions available separately. It states that no-key daily history reaches only two years, while full-history access uses an account/key and monthly allowance or paid bars. This is a candidate for a recent MSFT/AAPL cross-check only; it cannot satisfy the frozen full-history audit without credentials or paid access.
- [Market History FX minute-data guide](https://getmarkethistory.com/docs/guides/forex-1-minute-data) documents timestamped one-minute bid bars and states that minute history is retrieved with an API key. The free no-key sample is only the newest 100 daily bars, which is insufficient for exact historical US-close FX alignment. No key/account was requested or created; no FX bars were retrieved.
- Attempts to open the provider's public daily CSV endpoints through the available retrieval route returned inaccessible errors. No raw source payload, retrieval timestamp, row count or source hash is claimed.
- [LSE historical data catalogue](https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products) and [LSE Data Shop](https://marketdata.londonstockexchange.com/historical-home) describe one-off and subscription historical data. No account or paid data was obtained. Free total-market-volume data is not a substitute for full OHLC.
- Consequently all four instruments remain **DATA REJECTED** for the requested complete independent audit. VUSA.L/VUAG.L also lack independent row-level OHLC/corporate-action/volume attribution and full authoritative expected-session reconciliation. MSFT/AAPL lack a complete full-history independent source and synchronized exact-close FX.

## CI, PR and repository controls

- [PR #7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open, draft, unmerged; head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`, 74 commits. No PR code was changed in this check.
- [PR persistence workflow 51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520) completed successfully; its PR persistence job passed the isolated revisioned store, backup, signed-manifest/restore, dashboard/PaperBroker and compile steps.
- [S3 integration workflow 51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469) completed successfully.
- [Revisioned JSON store matrix 51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455) is overall failed: Ubuntu and Windows completed successfully; macOS was cancelled. Platform status: Ubuntu PASS for this run; Windows PASS for this run; macOS NOT PASSED (cancelled). No test count is inferred from the job summary.
- Main, V64 and PR feature branch metadata all currently report `protected=false`. No settings were changed. Direct branch-protection endpoint access returned 403 for the connected integration. Dependabot/code-scanning alert endpoints were inaccessible to the connected integration; no clean-alert claim is made.
- No new V64 workflow was returned for the observed V64 branch head `92ec856cc8f079e7eb201360174e8b0b484db788`. The successful 2026-12-07 V64 run is historical only.

## PaperBroker, stop-loss, AWS and account boundaries

- No live paper account export is available through an approved read-only route. Current paper-account balance/positions/trades remain unknown; no assumption is made about the protected £50 account.
- Approved research risk settings remain unchanged: risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%.
- PR #7 and AWS backup remain design/test-only. No AWS account, credentials, bucket, KMS key, IAM policy, versioning, Object Lock or real restore was verified.
- Synthetic daily-bar stop-loss diagnostics and isolated PaperBroker recovery tests were not rerun in this check; no new test count is claimed.

## Gate decision

**NO TRADE / NO-GO.** Independent full-history OHLC, unresolved ETF anomalies/sessions, exact-time FX, full indicator validation, exact execution-date/fee ledger reconciliation, current approved read-only paper-account state and completed macOS matrix evidence remain blockers. Do not enable signals or submit any order. V24 remains rejected and untouched.
