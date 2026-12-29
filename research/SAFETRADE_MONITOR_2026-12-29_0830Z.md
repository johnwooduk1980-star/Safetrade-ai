# SAFETRADE discrete verification report — 2026-12-29 08:30 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** This was one discrete check. No orders or signals were submitted or enabled. No live/hosted Streamlit paper state, protected paper_state.json, Trading 212 account, broker, AWS account/resources, production configuration, deployment, or main-branch merge was accessed or changed. V24 remains rejected. Risk limits remain 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction, 5% maximum drawdown.

## V64 artifact 16079447798 — inspected directly

Downloaded artifact **16079447798** from workflow **47863153265** and inspected the ZIP contents and CSV rows locally.

- Workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265
- Workflow head: `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`
- Job: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/job/146782338935 — completed success.
- Artifact ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`
- The artifact audit.json states it was generated 2026-12-07 16:11:09 UTC, source Yahoo Finance via yfinance, daily interval, auto_adjust=True, actions=True. This is not an independent non-Yahoo source and the artifact does not preserve a raw provider response hash or an exact raw-download timestamp.

### Exact artifact file inventory

| File | Rows (header excluded) | SHA-256 |
|---|---:|---|
| AAPL-adjusted-ohlc.csv | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| MSFT-adjusted-ohlc.csv | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| VUAG_L-adjusted-ohlc.csv | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| VUSA_L-adjusted-ohlc.csv | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| audit.json | n/a | `298016135031bcb5ee1d63488339eef1d39937fec5cd844b7d5267623f150e5c` |
| equity-curves.csv | 18,804 | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |
| indicator-comparison.csv | 9,406 | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| trade-by-trade-ledger.csv | 1,005 | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |

### Reproduced OHLC range checks

Using the artifact CSVs and the condition Low <= min(Open, Close) <= max(Open, Close) <= High:

- **VUSA.L: 36** exceptions, first 2017-03-27, last 2021-04-16; zero zero-volume rows.
- **VUAG.L: 161** exceptions, first 2019-05-16, last 2023-06-27; **45 zero-volume rows**, from 2019-05-14 through 2019-10-23 (full dates are in the artifact CSV).
- These counts reproduce the original artifact inventory, not the later 37/162 claims in the 07:31 monitor note. The one-row-per-instrument discrepancy is therefore a version/inventory reconciliation issue; 36/161 is confirmed for this specific artifact only.
- No row was changed, interpolated or excluded in this inspection.
- The artifact CSV headers contain `source_date`, not `Date`; this report records the field name to avoid date-column ambiguity.
- The zero-volume VUAG observations and OHLC range violations remain unresolved. They cannot yet be attributed to vendor adjustment behaviour, corporate actions, stale/invalid data, or instrument trading conditions without independent source and instrument-level records.

## Audit limitations found in audit.json

- All four instruments are Yahoo Finance/yfinance auto-adjusted histories; not independent data.
- One chronological 70%/30% split is reported, not three separate chronological OOS periods.
- Only 0.10% per-side cost is in the recorded strategy configuration; 0.25% and 0.50% plus documented spread/slippage and matching-cost buy-and-hold are not complete.
- Indicator comparisons show zero maximum numerical difference on overlapping non-missing rows, but independent-series missing values are recorded: RSI 1–3, ATR 13, ADX 1 by instrument. This is not sufficient edge-case validation. Production ATR SMA vs Wilder ATR and RSI zero-loss NaN behaviour need explicit, independently tested fixtures.
- The reported ledger is a V7 execution-rule mirror. Exact parity against both `bot._simulate_backtest` and `bot.run_backtest` by instrument/segment, including fees, drawdown and execution dates, is not established.
- The audit contains a single OOS segment and cannot satisfy the requested three-period gates. Historical metrics are not profitability claims and are not eligible for trade readiness.

## Exchange-session reconciliation

The four previously flagged candidate dates remain unresolved: 2025-10-24, 2026-03-06, 2026-12-18 and 2026-12-21. Weekday status alone does not prove instrument-level trading. The artifact does not include a dated expected-session calendar reconciliation or sufficient venue/listing-level evidence. No missing-session conclusion or repair is asserted.

## Independent data-source review — 2026-12-29

- Official LSE historical product information confirms one-off historical data and ongoing subscription routes via the LSE Data Shop: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products . No paid access, account or subscription was used.
- EODData's LSE download page requires registration for its historical download flow and describes historical data as purchasable: https://www.eoddata.com/download.aspx?e=LSE . Not used as a free anonymous independent historical feed.
- Marilux's MSFT page advertises a free daily download, while minute history is priced and its page's latest update is 2026-12-11: https://www.marilux.dev/en/data/MSFT . No file was retrieved or hashed in this check; it does not establish an independent complete MSFT/AAPL full-history source or exact-close FX.
- No complete independent four-instrument historical dataset was retrieved. For USD instruments, exact timestamp-aligned USD/GBP observations at the eligible US close remain unavailable. Daily FX bars or hourly bar-start timestamps are not accepted as proof of same-time alignment.

## Current CI and PR #7

PR #7 remains open, draft and unmerged: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7

- Current observed PR head: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.
- The revisioned JSON state-store matrix run 51599282649 was re-run for failed/cancelled jobs. New attempt 23 is queued: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649
- Windows job 162359176256 is completed success (it reused the completed Windows job). macOS job 162359173889 is queued. No macOS pass is claimed.
- Previously completed Ubuntu and Windows logs in this matrix are successful; platform status remains Ubuntu pass, Windows pass, macOS queued pending actual completion and logs.
- V64 workflow 51534174718 on 2026-12-24 completed success at head `3e0ef3ba10217088a88f9bdef9377e4686edc098`; it is not a run of the current 2026-12-29 documentation commit `1471b363f67185ad562cbbcbd48381c5bdc4c30f`. No fresh V64 CI run is claimed for the current head.

## Other blockers

- GitHub main-branch protection endpoint returned 403 Resource not accessible by integration; protection state could not be re-verified in this check. No settings changed.
- Repository-wide Dependabot/code-scanning alert inventory is not verified.
- AWS remains design/research only; no AWS resources or controls are configured or verified.
- Hosted Streamlit paper-account export remains outstanding. Protected paper_state.json was not accessed. No current balance, holdings, trades or risk configuration are asserted.
- Synthetic stop-loss tests may be covered by prior CI evidence, but no new synthetic test run was performed in this check.

## Instrument status

| Instrument | Status | Blockers |
|---|---|---|
| VUSA.L | DATA REJECTED | 36 range exceptions in artifact; independent history and instrument calendar absent; currency scale/corporate actions unresolved |
| VUAG.L | DATA REJECTED | 161 range exceptions and 45 zero-volume rows in artifact; independent history and instrument calendar absent; currency scale/corporate actions unresolved |
| MSFT | DATA REJECTED | No complete independent history; exact-close USD/GBP FX absent |
| AAPL | DATA REJECTED | No complete independent history; exact-close USD/GBP FX absent |

**Final: NO-GO / NO TRADE.** Do not run the full strategy gate audit until every required instrument dataset, FX timestamp and ledger execution/fee reconciliation is accepted. No signal or order is authorised.
