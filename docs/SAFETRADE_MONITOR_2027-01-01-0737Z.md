# SAFETRADE hourly verification — 2027-01-01 07:37 UTC

## Disposition

**DATA REJECTED / NO-GO / NO TRADE.** This is one discrete verification check. No demo or live order, broker session, production paper-state access, AWS account access, deployment, production configuration change, or main-branch change occurred.

## V64 branch and audit evidence

- Branch: `v64-reproducible-market-audit`
- Current branch head: `765097600f3d9c110ab41fe9ee67b7d8e609df7a` (2027-01-01 05:32:53 UTC; documentation-only commit).
- No push or pull_request workflow run was returned for this current head.
- Current audit runner source blob: `9dc4890450ca780294eb19eb494413ec4d36724c`; it still identifies Yahoo Finance via yfinance as its source. It is therefore not an independent-provider audit.
- Reference indicator source blob: `ba004cb81fa167a8f4af7dde175ab5ed845e12e7`.
- Regression test source blob: `e0b5768af2c1c4cb8ef89c153a4fff3aa1859d96`; contains 25 test functions. These are source-level tests, not a fresh CI pass for the current branch head.
- Original workflow 47863153265 / artifact 16079447798 is historical evidence only. The artifact digest is `sha256:8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.

The runner records normalized CSV SHA-256 values, but its source manifest explicitly says the original Yahoo HTTP payload bytes are unavailable from this acquisition path. Normalized-export hashes do not substitute for raw provider-byte hashes.

## Outstanding ETF observations

Previously recorded source-audit counts remain unresolved; no row was repaired, interpolated, or silently dropped:

| Instrument | Finite OHLC range inversions | Non-finite OHLC rows | Zero volume | Volume <= 1 |
|---|---:|---:|---:|---:|
| VUSA.L | 36 | 1 | 0 | 0 |
| VUAG.L | 161 | 1 | 45 | 46 |

The 197 finite OHLC range inversions require row-level comparison of raw and adjusted bars and corporate-action metadata. No defensible source/vendor-versus-corporate-action classification has yet been established. The additional non-finite rows remain separately unresolved.

The following dates remain missing from the ETF observations and are expected XLON sessions:
- 2025-10-24 — LSE session shown open by public market-calendar reference.
- 2026-03-06 — LSE session shown open by public market-calendar reference.

Calendar references:
- https://marketcalendars.com/markets/lse/2025-10-24
- https://marketcalendars.com/markets/lse/2026-03-06
- https://www.londonstockexchange.com/en/resources/markets-products/business-days

## Independent data and FX availability

- MSFT and AAPL: Market History documents unauthenticated daily US bars for the most recent two years only. This could provide a limited comparison window, not the required complete V64 full-history record. A raw CSV retrieval was attempted from its documented public endpoint in this environment but the endpoint could not be fetched; no file bytes, row count, or SHA-256 are claimed.
  - https://getmarkethistory.com/docs/guides/download-historical-price-data
  - https://getmarkethistory.com/docs/guides/historical-stock-market-data
- VUSA.L and VUAG.L: no accepted free, no-account full-history OHLC source was retrieved. LSE's official historical product route offers one-off history or subscriptions via its Data Shop; no purchase or account was made. EODData registration is free, but its long historical data is described as purchasable; no account was created.
  - https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products
  - https://www.eoddata.com/Register.aspx
- Stooq: secondary public reports claim free historical downloads end on 2027-01-01, but an authoritative Stooq notice was not verified. Treat Stooq as unavailable/unverified until an actual lawful download and terms check succeed.
  - https://dev.to/quantsetmaintainer/stooq-is-shutting-down-jan-1-2027-moving-pandasdatareader-csv-market-data-scripts-409h
  - https://quantset.dev/docs/switch/stooq
- USD/GBP: daily FX is not an exact XNAS close observation. Intraday sources found require subscription/API-key access; no synchronized, timestamp-exact FX file was retrieved. USD-to-GBP results remain rejected.

No independent four-instrument raw dataset, raw source hashes, complete row counts, or verified adjustment/currency manifest is available. VUSA.L, VUAG.L, MSFT and AAPL are all **DATA REJECTED** for the full audit.

## Indicators, backtest and ledger

The 25 reference test functions cover recursive indicators and fixtures including all gains, all losses, flat series, gaps, zero-range behaviour and overnight true range. The source notes production ATR is a rolling SMA, while Wilder ATR is separately calculated; production RSI returns NaN when average loss is zero. No parameter tuning was performed.

No fresh workflow was run for the current V64 head, so no current-head indicator pass is claimed. Exact per-trade production execution-date and itemised fee reconciliation remains incomplete. The full frozen-OOS, three chronological windows, 0.10% / 0.25% / 0.50% per-side cost, spread/slippage and matching buy-and-hold audit was not rerun because the data and ledger gates remain unresolved. No profitability conclusion is made.

## PaperBroker, state-store CI and PR #7

PR #7 remains open and draft on `safetrade-s3-backup-recovery`, head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`; no merge or deployment.

- Push run 51599282649: completed success. Ubuntu, Windows and macOS jobs all completed successfully. Each job log records 26 revisioned-state tests, 23 signed-manifest/S3 tests, and 9 dashboard/PaperBroker integration tests plus 4 subtests.
- Push run 51599282749: completed success; OSV audit reported no known vulnerabilities; full suite 64 passed plus 4 subtests.
- Pull-request run 51599289469: completed success; OSV audit reported no known vulnerabilities; full suite 64 passed plus 4 subtests.
- Pull-request run 51599289520: completed success; PR #7 persistence/backup job passed, including the integration test group (9 passed plus 4 subtests).
- Pull-request run 51599289455: **startup_failure**, attempt 50, last updated 2026-12-31 19:39:53 UTC. Its job list is empty; there are no job logs to inspect. This remains a CI blocker. A retry was requested at 2027-01-01 07:39:27 UTC; GitHub returned to startup_failure at 07:39:29 UTC (attempt 50), still with no jobs or job logs.

PR #19 remains draft on `research/execution-ledger-20261222`, head `7a4308234685cc1735278caa768ab8dfe414c8fd`; GitHub reports mergeable=false. Its latest identified security workflow run 51501103177 concluded failure because the macOS job was cancelled; Ubuntu and Windows jobs succeeded. It does not close the full production-ledger reconciliation gap.

## Security, AWS and account boundaries

- AWS remains design-only. No bucket, encryption, versioning, object-lock, IAM or restore configuration is claimed as verified.
- Repository rulesets endpoint returned an empty list. Main branch protection read returned 403 (integration permission denied); feature-branch protection could not be independently confirmed. No repository settings were changed.
- Dependabot and code-scanning alert endpoints were not available through the connected GitHub integration; alert inventory is not certified.
- Hosted Streamlit paper-account export remains outstanding. Protected production `paper_state.json` was not read or written.
- Preserve approved settings: risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%.
- V24 remains rejected and untouched.

## Decision

**Overall NO-GO / NO TRADE.** The independent data, expected-session, FX, indicator CI, production-ledger and hosted paper-account gates are not all satisfied. No signal is enabled and no order is submitted.
