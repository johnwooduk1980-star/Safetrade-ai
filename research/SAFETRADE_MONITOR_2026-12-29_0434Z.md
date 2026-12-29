# SAFETRADE discrete verification report — 2026-12-29 04:34 UTC

## Scope and safety

One discrete verification pass. No continuous execution is claimed. Research/paper-only. No live or hosted `paper_state.json`, Streamlit Community Cloud export, Trading 212 account, credentials, broker, AWS account/resources, production configuration, order, deployment or merge was accessed or changed. Approved risk limits remain: 0.5% risk per trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown. V24 remains rejected.

## V64: latest completed evidence inspected

- Branch: `v64-reproducible-market-audit`.
- Current branch head before this report: `2aa94672ccc96f5300b91d69fa748329ab3fa7a1` (documentation/monitor commit).
- Latest V64 code workflow found: [run 51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), completed success on 2026-12-24; audited code commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`; job [159267378918](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718/job/159267378918).
- Artifact: [17746058043](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718/artifacts/17746058043), ZIP SHA-256 `f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`, 2,942,290 bytes.
- Workflow ran **25 V64 tests**, all passed; compile step and audit generation completed. The run is reproducibility/diagnostic evidence, not acceptance of the data.

### Updated source provenance and hashes

Provider is still Yahoo Finance via yfinance, so adjusted and unadjusted requests are two transformations from one provider, not independent feeds. Provider download completion timestamps and normalized CSV hashes from the run log:

| Instrument | Currency returned | Source rows | Expected sessions | Observed | Missing dates | Adjusted normalized CSV SHA-256 | Unadjusted normalized CSV SHA-256 |
|---|---|---:|---:|---:|---|---|---|
| VUSA.L | GBP | 2,522 | 2,526 | 2,522 | 2025-10-24; 2026-03-06; 2026-12-18; 2026-12-21 | `1dd641954cf638658a7e403e2ab7a47207739101041ba12dd3258e63f0720451` | `ac293d91768ebfa5be8f6916848ff01316e097a825c5d3195e53d3518f8e22e5` |
| VUAG.L | GBP | 1,922 | 1,926 | 1,922 | 2025-10-24; 2026-03-06; 2026-12-18; 2026-12-21 | `7060bef97ded4cc0948dd3f679fedd49b74c3e53e94ed39c1d97538b2932fc51` | `914e37c96767291f68571228faf993d838a8a5228846f3eb31b3b5c65a2b8590` |
| MSFT | USD | 2,512 | 2,512 | 2,512 | none in the recorded range | `a734e9b658fb7775c79984796afdd4670d1fedf38a03eb56203a2eb24a1a21c6` | `b72c60a3c3abbbc2d7c2e2e05e4cf1319585f9b216556f7dbdca0b3733e5dd4a` |
| AAPL | USD | 2,512 | 2,512 | 2,512 | none in the recorded range | `936de7da90f8bf9e0e0545543f25a9d0567e47840c510105bc6115519b54ec74` | `75c935054f74973cdfb84e8a5731871de9319d728104349403ca21ec2c1bee3c` |

Download-completion timestamps UTC (unadjusted / adjusted):
- VUSA.L: 2026-12-24 07:16:28.366522 / 07:16:28.531137.
- VUAG.L: 2026-12-24 07:16:32.583679 / 07:16:32.687226.
- MSFT: 2026-12-24 07:16:35.563329 / 07:16:35.735758.
- AAPL: 2026-12-24 07:16:39.900001 / 07:16:40.041970.

Important limitation: the audit log explicitly reports both raw provider payload SHA-256 fields as null because yfinance exposes parsed DataFrames rather than original HTTP response bytes. The listed hashes are normalized CSV hashes, not raw source-response hashes. No vendor revision ID is present.

### Updated London exceptions

- VUSA.L: **37** invalid OHLC range rows in both adjusted and unadjusted source representations; zero zero-volume rows.
- VUAG.L: **162** invalid OHLC range rows in both adjusted and unadjusted representations; **45** zero-volume rows.
- The prior report had 36 / 161 range anomalies. The latest 24-Dec audit therefore changes both counts by +1. The row-level exception files in artifact 17746058043 are the authoritative detail for this run; do not continue using the older counts as current.
- Because the same inversions occur in both Yahoo adjusted and unadjusted series, the adjustment transform alone is not established as the cause. They remain source/vendor OHLC exceptions pending an independent venue feed and corporate-action evidence. No rows were repaired, interpolated or silently discarded.
- Both ETF datasets miss the four dates listed above in both adjusted and unadjusted source files. The two historical dates explicitly requested, 2025-10-24 and 2026-03-06, remain absent. The later 2026-12-18 and 2026-12-21 omissions are additional vendor snapshot gaps. No official instrument-specific exchange evidence has been attached to classify the cause.
- The 24-Dec audit's source/expected-session reconciliation is materially more complete than the original artifact, but does not resolve the missing sessions or OHLC exceptions.

### Indicators and ledger

- The 25-test log confirms fixtures for exact timestamp FX, GBP/pence conversion, future/prior-session FX rejection, venue mapping, missing-observation masks, EWM gap carry, Wilder ATR gap seed rules, all-gains RSI NaN, all-loss RSI=0, flat RSI NaN/ATR=0, zero denominators, OHLC precision/inversions, overnight gap true range, and SMA ATR versus Wilder ATR.
- Production ATR remains a simple rolling mean of true range; Wilder ATR is separately calculated and differs. Production RSI preserves NaN when average loss is zero. No strategy parameter tuning was performed.
- The latest audit log reports 20 instrument/segment reconciliation rows and matches custom-ledger counts, fee-inclusive trade P&L/equity and drawdown against `bot._simulate_backtest`; dynamic `bot.run_backtest` split counts/equity/drawdown are separately compared.
- **Execution-date gate remains open:** production backtest APIs do not expose per-trade entry/exit dates or separate fee breakdown. The ledger's dates and fee arithmetic cannot be directly certified against a production execution trace. Do not mark trade-date/fee parity complete.
- Frozen OOS start dates remain unchanged (VUSA.L 2023-12-12; VUAG.L 2024-09-04; MSFT/AAPL 2023-12-08). This is still one frozen OOS segment, not the requested three chronological OOS periods. The requested 0.25%/0.50% costs, documented spread/slippage and matched-cost buy-and-hold benchmark have not been run.

## Independent data source discovery — new public documentation checked

- [Market History US stock coverage](https://getmarkethistory.com/data/stocks/us/) documents US consolidated-tape daily bars, stored raw/as-traded, with split/dividend actions separately available. [Its no-key download documentation](https://getmarkethistory.com/docs/guides/download-historical-price-data) states that dated daily ranges for US stocks are free without an account only for the latest two years; longer-range/bulk access requires a key/paid bars. This is a viable independent **partial-period** candidate for MSFT/AAPL, not a complete substitute for the frozen full-history window. No raw API payload was successfully retrieved in this check; therefore no new file hash, row count or observation is claimed.
- [LSE historical products](https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products) are offered through the Data Shop as ongoing subscriptions or one-off historical datasets. The LSE's [business-day calendar](https://www.londonstockexchange.com/en/resources/markets-products/business-days) says trading generally operates each weekday subject to its published holidays. The separate Total Market Volume report is described as having no charge, but is not full OHLC. No purchase, account creation or download was attempted.
- No independent complete VUSA.L/VUAG.L history, exact-close USD/GBP timestamps, or new provider files were obtained. Daily FX bars and hourly bar-start stamps remain insufficient proof of exact XNAS close alignment.

## CI, PR #7 and security posture

- PR #7 remains [OPEN / DRAFT / UNMERGED](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7), head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.
- PR persistence job [159483759036](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520/job/159483759036): 26 revisioned-store tests, 2 state-persistence tests, 14 S3-backup tests, 9 signed-manifest tests, 9 dashboard/PaperBroker integration tests plus 4 subtests; compileall completed. The dashboard tests cover duplicate-candle idempotency, gap/intraday stop fills, prior-close exit precedence, invalid OHLC rejection, same-session entry/stop, risk-lock and cash/fee/ledger reconciliation.
- S3 workflow [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): **64 passed, 4 subtests passed**; Pillow regression 2 passed; OSV dependency audit reported “No known vulnerabilities found”. This is not a Dependabot/code-scanning inventory.
- Revisioned-store workflow [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649) is overall **failure** because macOS was cancelled. Ubuntu job 162146342048 completed with 26 state-store tests, 23 signed-manifest/S3 tests, 9 integration tests + 4 subtests; Windows job 162146276801 completed with 26 state-store tests (2 POSIX-only skips), 23 signed-manifest/S3 tests, 9 integration tests + 4 subtests. The macOS job is not passed. PR-event matrix run [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455) ended in startup_failure with no jobs exposed.
- GitHub branch metadata reports `main` and `v64-reproducible-market-audit` as `protected=false`. No repository settings were changed. The branch-protection detail endpoint returned 403 due integration permissions. Dependabot and code-scanning alert inventories remain inaccessible/unverified.
- AWS backup remains design-only. PR #7 itself states that bucket policy, versioning, encryption, IAM, retention, scheduling and real restore are not configured; no AWS resources are claimed configured or verified.

## Decision

**OVERALL NO-GO / NO TRADE.** All four instruments remain DATA REJECTED for the requested decision audit. Independent complete feeds, disputed ETF rows and missing sessions, exact-close USD/GBP FX, production execution-date/fee trace, three OOS folds, cost matrix, benchmark comparison and approved read-only Streamlit paper-account export remain blockers. No fresh completed-candle signal can be certified. No order is proposed or submitted.

Next safe work: acquire lawful independent OHLC and timestamped FX evidence without credentials/subscriptions; then reconcile row-by-row and only afterward rerun the unchanged research audit. Continue only with isolated fixtures and synthetic stop-loss diagnostics.
