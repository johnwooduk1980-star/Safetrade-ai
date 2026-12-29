# SAFETRADE discrete verification report — 2026-12-29 07:31 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** This is one discrete check. No orders, signal generation, broker, Trading 212, hosted Streamlit paper state, protected live paper_state.json, AWS account/resources, production settings, deployment, merge, or credentials were accessed or changed. V24 remains rejected. Approved risk limits remain 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction, 5% maximum drawdown.

## Independent data research — 2026-12-29

### US daily bars
Market History documentation states:
- Free no-key daily US-stock CSV downloads are available for up to the latest two years.
- Example dated AAPL request is documented.
- One dated request per address every 30 seconds; older history and other timeframes require an account/key.
- Data API docs describe OHLCV and CSV/JSON formats.

Sources:
- https://getmarkethistory.com/docs/guides/download-historical-price-data
- https://getmarkethistory.com/docs/quickstart

Attempted direct retrieval of AAPL daily CSV for 2026-01-01 through 2026-12-28 using the documented endpoint. Web retrieval returned an inaccessible/internal error. No CSV was obtained, no row count or SHA-256 is claimed. This candidate could potentially provide a recent independent MSFT/AAPL cross-check but cannot alone cover the full frozen research history. No account or paid data was used.

### London ETF OHLC
- Official LSE historical and analytics data products are available through LSE Data Shop; the page describes one-off history and subscription products: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products
- LSE business-day calendar: https://www.londonstockexchange.com/en/resources/markets-products/business-days
- The LSE says its trading services generally operate each weekday, subject to published public/bank holidays and operational changes. The current calendar page lists 2026/27 closures and half-days, but does not certify the trading status or listing-specific trading record for each disputed historical ETF row.
- LSE official data shop access is not an open, anonymous historical OHLCV feed. No registration, purchase or subscription was made.

### FX
The Market History docs mention FX datasets, but the documented no-key dated free-download provision is expressly limited to US stock and crypto daily bars. It does not establish a freely downloadable exact-close 2026 USD/GBP bid/ask tick series. Daily FX candles or hourly candle-start timestamps are not accepted as same-close FX observations. USD conversion remains blocked.

## Calendar review — candidate dates only

The following dates previously flagged by the audit are weekdays and should be reconciled against instrument-level trading records; the public LSE calendar's general weekday rule alone does not prove that each ETF should have a bar:

- 2025-10-24
- 2026-03-06
- 2026-12-18
- 2026-12-21

No listing suspension, corporate action, instrument-specific halt or vendor omission has been established for any of these dates. Do not mark them conclusively missing until instrument-level calendar/trade evidence is matched. No bars have been interpolated, repaired or dropped.

## Existing V64 exceptions — unresolved

Latest available audit inventory:
- VUSA.L: 37 invalid OHLC range observations.
- VUAG.L: 162 invalid OHLC range observations.
- VUAG.L: 45 zero-volume observations.

The historical inventory of 36/161 remains discrepant by one row per instrument. No row-level diff has been completed, so neither count is final. Source provider adjusted/unadjusted behavior and corporate-action explanations remain unproven. Raw provider response hashes and exact retrieval timestamps remain unavailable. Prior normalized CSV hashes are not raw-source provenance and do not qualify as independent data.

## GitHub / PR #7

PR #7 remains open, draft, unmerged:
https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7

Observed head: a71b1075aaccad6b39153c539b4cac4cbb25b1aa.

Actual job logs inspected:
- PR workflow 51599289520, job 159483759036: success. Log explicitly reports revisioned JSON store 26 tests OK; persistence 2 passed; S3 adapter 14 passed; signed manifest 9 passed; dashboard/PaperBroker 9 tests OK; compileall completed.
- S3 integration workflow 51599289469, job 159483758485: success. Previously inspected log reports OSV no known vulnerabilities for the audited requirements, 2 Pillow regression tests passed, full suite 64 passed plus 4 subtests. This does not prove repository-wide Dependabot or code-scanning alerts are clear.
- Matrix workflow 51599282649: Ubuntu job 162146342048 completed success; Windows job 162146276801 completed success (23 passed + 2 POSIX-only skips in the state-store suite, and 9 signed-manifest tests plus 4 subtests); macOS job 162146274368 was cancelled.
- A rerun of cancelled macOS job 162146274368 was accepted by GitHub at this check. Acceptance is not completion; macOS remains unverified until a new attempt completes and logs are inspected.
- PR-event matrix workflow 51599289455 ended startup_failure without jobs.

Relevant workflow links:
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649
- https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455

Synthetic test coverage in the dashboard suite includes duplicate-candle idempotency, gap-through-stop at open, intraday stop fill, prior-close strategy exit precedence, invalid OHLC rejection before mutation, same-session entry/stop, cash/fee/history reconciliation and risk-lock blocking.

## Other blockers

- Indicator fixtures and prior V64 ATR/ADX comparisons do not establish independent market-data provenance.
- Production backtest does not yet expose enough trade-level execution dates and fee details for full custom-ledger parity.
- Three chronological OOS periods, all 0.10%/0.25%/0.50% per-side cost scenarios with spread/slippage, and matching-date/matching-cost buy-and-hold comparisons remain incomplete.
- GitHub branch protection/ruleset configuration and full Dependabot/code-scanning inventories are not verified in this check; no repository settings changed.
- AWS remains design-only: no bucket policy, versioning, encryption, IAM, Object Lock, retention, signing service/KMS or real restore is configured or verified.
- Hosted Streamlit read-only paper-account export remains outstanding. Protected paper_state.json was not read or modified; no balance, holdings or ledger are asserted.

## Instrument decisions

| Instrument | Data status | Main blockers |
|---|---|---|
| VUSA.L | DATA REJECTED | Independent complete OHLC unavailable; 37/36 exception-count drift; four candidate missing sessions; currency scale and corporate actions unresolved |
| VUAG.L | DATA REJECTED | Independent complete OHLC unavailable; 162/161 exception-count drift; 45 zero-volume rows; four candidate missing sessions; currency scale and corporate actions unresolved |
| MSFT | DATA REJECTED | No complete independent full-history retrieval; exact-close USD/GBP FX unavailable |
| AAPL | DATA REJECTED | No complete independent full-history retrieval; exact-close USD/GBP FX unavailable |

**Final: NO-GO / NO TRADE.** No OOS profitability claims, no trade-ready alert, no demo order proposed or submitted.
