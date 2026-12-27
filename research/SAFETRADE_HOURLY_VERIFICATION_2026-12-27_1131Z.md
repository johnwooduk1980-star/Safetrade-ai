# SAFETRADE hourly verification — 2026-12-27 11:31 UTC

## Decision

**NO-GO / NO TRADE.** This was a discrete monitor check. No order, broker call, live paper-account access, deployment, merge, or production change occurred. V24 remains rejected.

## Important correction: Vanguard instrument mapping

The prior 10:37 report overstated the VUAG symbol mismatch. Vanguard's official product directory confirms:

- VUSA GBP line: exchange ticker `VUSA`, Reuters `VUSA.L`, ISIN `IE00B3XXRP09`.
- VUAG GBP line: exchange ticker `VUAG`, Reuters `VAVUAG.L`, ISIN `IE00BFMXXD54`.
- VUAA is the USD-denominated London line for the same accumulating fund, not the GBP VUAG line.

Therefore `VUAG.L` is not automatically a wrong instrument merely because Reuters' identifier is `VAVUAG.L`. Vendor symbology conventions differ. The mapping must be verified using the provider's instrument master/ISIN and traded currency, not by comparing ticker strings alone. Both target lines are GBP quoted; the fund's USD base currency does not turn their London traded prices into USD. Do not apply an FX conversion to these GBP lines.

Official sources:
- https://www.vanguard.co.uk/professional/product/etf/equity/9503/ftse-global-all-cap-index-fund-gbp-acc (VUSA product identity and line metadata)
- https://www.vanguard.co.uk/professional/product/etf/equity/9694/vanguard-sp-500-ucits-etf-usd-accumulating (VUAG/VUAA line mapping)
- https://www.londonstockexchange.com/en/quote/etps/VUSA/vanguard-funds-plc (LSE VUSA listing, price GBP, MIC XLON; quote page showed last close 24 Dec 2026)

## V64 CI and audit evidence

Branch: `v64-reproducible-market-audit`
Current branch head at check: `247d98607ddc30d976a921c6976d984ae3336eb4`.
The latest audit-code workflow inspected was run [51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`, completed successfully on 24 Dec 2026. The subsequent 23 commits to current branch head are report/document additions only; GitHub compare shows no source-code changes in that range.

The job log confirms:
- 25 V64 tests passed; compileall succeeded.
- Exact timestamp FX fixtures, GBP/pence scaling, future/prior FX rejection, explicit exchange-calendar mapping, missing-observation policy, recursive indicator reference, RSI edge cases and SMA-vs-Wilder ATR distinction were tested.
- Production RSI intentionally yields NaN when average loss is zero; all-gains and flat-series fixtures preserve that behaviour.
- Production ATR is rolling SMA of true range; Wilder ATR is separately calculated and not substituted into the strategy.
- Exact timestamp FX selection requires one timezone-aware observation matching the asset timestamp; a daily FX series does not establish synchronized close evidence.

### Source provenance and exchange sessions

The latest audit log records normalized CSV SHA-256 values, acquisition timestamps and row counts, but the raw HTTP provider payload hashes are null because yfinance exposes parsed DataFrames rather than original response bytes. These normalized hashes are not raw-source hashes and do not establish an independent feed.

VUSA:
- 2,522 observed rows vs 2,526 expected sessions.
- 37 adjusted OHLC exceptions: 37 finite range inversions and 1 non-finite OHLC row; one row is also flagged as machine-precision rounding only.
- Missing in both adjusted and unadjusted series: 2025-10-24, 2026-03-06, 2026-12-18, 2026-12-21.
- No zero-volume or volume<=1 rows in the logged VUSA summary.

VUAG:
- 1,922 observed rows vs 1,926 expected sessions.
- 162 adjusted OHLC exceptions: 161 finite range inversions and 1 non-finite OHLC row.
- 45 zero-volume rows; 46 rows with volume<=1.
- The expected-session reconciliation records the same two previously disputed XLON dates (2025-10-24 and 2026-03-06); the recent two missing expected dates (2026-12-18 and 2026-12-21) also require explicit row-level adjudication in the complete per-instrument CSV output.

The older two-date list is therefore incomplete: the audit job's current calendar output contains four expected dates absent from the ETF observations. No interpolation, silent repair or removal was performed. Vendor/corporate-action causation is not established for each exception.

MSFT and AAPL: the audit produced normalized source observations, but the independent historical-source and exact-close USD/GBP requirements remain unmet. No eligible USD signal can be converted on the present evidence.

### Ledger reconciliation

The audit job reports 20 comparisons with trade-count, ending-equity and drawdown matches between the custom ledger and production output. It also reports 12 matching `run_backtest` trade-count comparisons. Fees are calculated independently from ledger fills because production net P&L includes fees but does not expose a separate fee breakdown.

Crucially, `bot._simulate_backtest` does not expose per-trade entry/exit dates or a fee breakdown. The audit explicitly records `production_trade_execution_dates_exposed=false` across the compared segments. Therefore this is useful partial reconciliation, not proof that every execution date and fee reconciles. Full execution-date reconciliation remains blocked until the production API or an independent instrumented reference exposes those fields without changing production behaviour.

The original OOS windows and strategy parameters remain unchanged. No profitability claim or final multi-cost/OOS/buy-and-hold conclusion is made.

## PR #7 and CI

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open and draft at head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

- S3 integration push `51599282749`: success.
- PR verification `51599289520`: success.
- Revisioned-store push `51599282649`: Ubuntu and Windows successful; macOS was cancelled.
- Revisioned-store pull request `51599289455`: Windows and Ubuntu successful; macOS was cancelled.

The cancelled macOS jobs were explicitly retried on 27 Dec 2026. GitHub accepted the reruns:
- PR job `161105379964`, currently queued.
- Push job `161105383797`, currently queued.

No macOS pass is claimed until completed successful logs are available.

## Public data and security blockers

- LSE Data Shop provides authoritative historical products, including one-off history purchases; no purchase, account or trial was initiated: https://marketdata.londonstockexchange.com/historical-home
- No lawful complete independent daily OHLC set for VUSA, VUAG, MSFT and AAPL was retrieved in this check.
- No synchronized intraday USD/GBP observations at every eligible US close were retrieved.
- GitHub branch protection is disabled on the V64 branch (`protected=false`). Main branch protection and dependency-alert status were not reverified in this check. No settings were changed.
- AWS remains design-only; no AWS resources or real restore are claimed.
- Streamlit Community Cloud paper-account export remains outstanding. Protected `paper_state.json` was not read or modified.

## Next steps

1. Inspect the completed macOS reruns and actual logs.
2. Resolve the four missing XLON expected dates and all 37/162 VUSA/VUAG adjusted OHLC exceptions row by row.
3. Obtain independent instrument-master-backed daily data and original-source hashes; verify adjustment basis and currency metadata.
4. Obtain timestamp-aligned USD/GBP close observations for MSFT/AAPL.
5. Extend independent ledger reconciliation to execution dates and fee breakdowns; preserve existing OOS periods.
6. Keep the full audit DATA REJECTED until all source, session, currency, FX and ledger exceptions are closed.

## Trade gate

**NO TRADE — all four watchlist instruments remain blocked.** The market-data, FX, full execution-ledger and approved read-only paper-account gates are not all satisfied. Approved risk settings remain unchanged: risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%. No order was submitted.
