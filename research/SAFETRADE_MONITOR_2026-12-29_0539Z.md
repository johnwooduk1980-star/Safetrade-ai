# SAFETRADE discrete verification report — 2026-12-29 05:39 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** This is one discrete verification pass. No autonomous execution is claimed. No order, signal, broker, Trading 212 account, hosted Streamlit paper state, live `paper_state.json`, AWS account/resource, production setting, deployment, merge, or credential was accessed or changed. V24 remains rejected. Approved risk settings remain 0.5% per trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown.

## V64 evidence rechecked

- Research branch: `v64-reproducible-market-audit`.
- Code commit: `3e0ef3ba10217088a88f9bdef9377e4686edc098`.
- Workflow [51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718): completed success on 2026-12-24.
- Job [159267378918](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718/job/159267378918): all setup, dependency, reference/FX regression, compile, audit-generation and artifact-upload steps completed successfully.
- Artifact [17746058043](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718/artifacts/17746058043), 2,942,290 bytes, SHA-256 `f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`.
- The workflow ran 25 V64 tests. This is audit reproducibility evidence, not data acceptance.

The job log independently confirms the indicator reference comparisons: 2,499 rows each for ATR and ADX, max absolute difference 0.0 and mean absolute difference 0.0; the artifact report contains the corresponding EMA/RSI comparison. Fixtures confirm all-gains RSI remains NaN (zero average loss), all-loss RSI becomes 0 after the first valid change, flat RSI remains NaN, zero true range yields ATR 0 and ADX NaN, overnight gap is included in true range, and production ATR SMA is kept distinct from Wilder ATR. FX conversion requires an exact timezone-aware timestamp match.

The production API limitation remains explicit: `bot._simulate_backtest` does not expose per-trade entry/exit dates or a separate fee breakdown. Fee totals are calculated from ledger fills and unchanged configuration, but production per-trade date/fee parity cannot be certified until a production execution trace exists. Frozen OOS starts remain VUSA.L 2023-12-12, VUAG.L 2024-09-04, MSFT/AAPL 2023-12-08. Three chronological OOS periods, the 0.25%/0.50% cost scenarios, spread/slippage model and matched-cost buy-and-hold comparison remain incomplete.

## Current market-data exceptions

The latest Yahoo-based audit still reports:
- VUSA.L: 37 invalid OHLC range rows; zero zero-volume rows.
- VUAG.L: 162 invalid OHLC range rows; 45 zero-volume rows.
- Both ETF series have four missing expected dates: 2025-10-24, 2026-03-06, 2026-12-18 and 2026-12-21.

The same OHLC inversions appear in adjusted and unadjusted Yahoo representations. They are not proven to be caused by the adjustment transform; without a separate venue source and corporate-action evidence they remain unresolved vendor/source exceptions. No row was repaired, interpolated or silently discarded. The four missing dates have not been individually classified against official instrument-level exchange records. MSFT and AAPL do not show missing sessions in the latest audit's recorded range, but this does not validate the FX conversion requirement.

The prior run's hashes are normalized CSV hashes, not raw HTTP-response hashes. The Yahoo provider's raw payload hash fields were null. Do not describe those normalized files as independent feeds.

## New independent-provider lookup

Fresh public documentation was checked on 2026-12-29:

1. [Market History US stock coverage](https://getmarkethistory.com/data/stocks/us/) documents US consolidated-tape daily data and corporate-action adjustment modes. [The no-key download guide](https://getmarkethistory.com/docs/guides/download-historical-price-data) permits dated daily downloads for US stocks without an account over the latest two years, with one dated request per address every 30 seconds. This could cover a recent validation window for MSFT/AAPL, but not the full frozen history.
2. The Market History [bars documentation](https://getmarkethistory.com/docs/bars) defines raw, split-adjusted and split-plus-dividend-adjusted modes and says daily timestamps follow the dataset trading day. Corporate-action adjustment rewrites OHLCV on request; raw bars should be retained for reproducibility.
3. Its [FX history documentation](https://getmarkethistory.com/docs/guides/forex-1-minute-data/) describes bid quote data and 1-second/1-minute history, but full intraday historical queries use a key. The no-key sample is only the newest 100 daily bars. The major-pair list includes GBPUSD rather than a confirmed USDGBP instrument. A daily FX candle or bar-open timestamp cannot establish an exact US session-close conversion; inverting a bid-only GBPUSD quote is not equivalent to a timestamped USDGBP bid/ask conversion. Exact-close FX therefore remains blocked without a lawful, timestamped source.
4. The [London Stock Exchange historical data products](https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products) are distributed through the Data Shop as subscription or one-off history. The no-charge Total Market Volume report is not a substitute for complete OHLCV. No account was created, no purchase made, and no data licence bypassed.

An actual attempt to open the Market History dated MSFT/AAPL CSV endpoints through the available web retrieval path failed (endpoint inaccessible); no provider payload was obtained. Consequently **no new raw file, download timestamp, row count or SHA-256 is claimed**. Market History remains a viable partial-period US candidate, not a completed data acquisition.

## CI and PR #7: actual logs rechecked

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open and draft. Its PR head is `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`; no merge/deploy.

- PR workflow [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520), job [159483759036](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520/job/159483759036): log confirms 26 revisioned-store tests, 2 state-persistence tests, 14 S3 backup tests, 9 signed-manifest tests and 9 dashboard/PaperBroker tests; compileall completed.
- S3 workflow [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469), job [159483758485](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469/job/159483758485): all steps completed successfully, including OSV audit, Pillow regression, compile and full test suite. Prior report records 64 passed plus 4 subtests in the full suite and 2 Pillow regressions; OSV said no known vulnerabilities.
- Revisioned-store matrix [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): Ubuntu job [162146342048](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649/job/162146342048) completed success; Windows job [162146276801](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649/job/162146276801) completed success with 26 tests and 2 POSIX-only skips; macOS job [162146274368](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649/job/162146274368) was cancelled and its log endpoint returned 404. Matrix is not green.
- PR-event matrix [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455) ended in startup_failure with no jobs exposed.

The isolated dashboard tests include duplicate-candle idempotency, overnight gap fill at open, intraday stop fill, prior-close strategy-exit precedence, invalid OHLC rejection before mutation, same-session entry/stop reconciliation, cash/fee/history reconciliation and risk-lock blocking. AWS configuration remains design-only: bucket policy, versioning, encryption, IAM, retention, scheduled backup and a real restore are not configured or verified. Main and research branch protection were previously reported disabled; no settings were changed. Dependabot/code-scanning alert inventories remain unverified.

## Instrument status and gate

| Instrument | Independent complete OHLC | FX/currency gate | Decision |
|---|---|---|---|
| VUSA.L | No; London source unavailable and 37 OHLC exceptions unresolved | GBP scale and exchange reconciliation still require source confirmation | DATA REJECTED |
| VUAG.L | No; London source unavailable, 162 OHLC exceptions and 45 zero-volume rows unresolved | GBP scale and exchange reconciliation still require source confirmation | DATA REJECTED |
| MSFT | Only Yahoo full history; Market History free endpoint not successfully retrieved | Exact-close USD/GBP not obtained | DATA REJECTED |
| AAPL | Only Yahoo full history; Market History free endpoint not successfully retrieved | Exact-close USD/GBP not obtained | DATA REJECTED |

The approved Streamlit Community Cloud paper-account export remains outstanding and requires explicit approval through a read-only route. The protected `paper_state.json` was not read or changed. No current account balance, positions, trades or live signal are asserted.

**Final result: NO-GO / NO TRADE.** Independent complete OHLC, disputed ETF rows and missing sessions, exact-close FX, direct production execution-date/fee trace, three OOS folds, cost/benchmark audit and approved paper-account export remain blockers. No demo order is proposed or submitted.
