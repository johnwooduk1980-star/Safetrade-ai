# SAFETRADE monitor — 2026-12-27 10:37 UTC

## Decision

**NO-GO / NO TRADE.** This is a discrete monitor check. No orders, broker calls, live account reads/writes, deployment, merge, production changes, or changes to strategy parameters were performed.

## New public-source findings

### ETF identity and currency metadata

Vanguard's official fund directory identifies:
- VUSA: ISIN IE00B3XXRP09; London listing ticker VUSA; Reuters identifier VUSA.L; GBP-listed trading line; fund base currency USD.
- VUAG: ISIN IE00BFMXXD54; London listing ticker VUAG; Reuters identifier VAVUAG.L; GBP-listed trading line; fund base currency USD.

This highlights a material symbol-mapping issue: the historical dataset label `VUAG.L` must not be assumed to be interchangeable with Vanguard's published Reuters identifier `VAVUAG.L` without instrument-master evidence. The LSE GBP listing currency is distinct from the fund's USD base currency. Price scaling must be established from the traded line metadata; do not convert these GBP-quoted prices as if they were USD or GBp.

Official references:
- https://www.vanguard.co.uk/uk-fund-directory/product/etf/equity/9503/sp-500-ucits-etf-usd-distributing
- https://www.vanguard.co.uk/uk-fund-directory/product/etf/equity/9694/sp-500-ucits-etf-usd-accumulating

### Independent daily data and FX access

A fresh public search found Stooq daily CSV examples for US tickers and documented daily data conventions, but direct retrieval of AAPL.US, MSFT.US, VUSA.UK and VUAG.UK CSV endpoints failed in this run. No Stooq rows were obtained, hashed, or treated as evidence. Secondary documentation notes Stooq's close may be adjusted and its data are not an official exchange feed; corporate-action basis would require verification before acceptance.

LSE Data Shop continues to offer official historical market data as one-off purchases or subscriptions. No purchase, registration, or trial was made. No lawful, complete free public OHLC source was obtained for both London ETF lines.

For USD/GBP, a fresh search found timestamped intraday-history providers, but available exact-time history requires a paid/subscriber API or account access. Daily FX closes and hourly candle start times do not meet the exact US-session-close requirement. No FX series was downloaded.

References:
- https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products
- https://marketdata.londonstockexchange.com/historical-home
- https://www.datainharmony.com/financial-data/forex-rates/
- https://fxmacrodata.com/documentation/fx-fixing-timeline
- https://www2.wealth-lab.com/wl5wiki/StooqProvider.ashx

## GitHub and CI recheck

### Research branch

Branch `v64-reproducible-market-audit` remains present. The prior report at `research/SAFETRADE_MONITOR_2026-12-27_0929Z.md` records branch head `2d0726106e90b84812a25a28b8458838133e2e14`. No market data or audit code was changed in this check.

### PR #7

PR #7 remains open and draft: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7

Latest observed head from the prior CI record: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

- S3 integration push run 51599282749: completed success; its single test job and all listed steps succeeded.
- PR verification run 51599289520: completed success; the PR persistence/backup job and all listed steps succeeded.
- Revisioned JSON store push run 51599282649: overall **failure** because macOS job was cancelled; Ubuntu and Windows jobs completed successfully.
- Revisioned JSON store pull-request run 51599289455: overall **failure** because macOS job was cancelled; Ubuntu and Windows jobs completed successfully.

The macOS jobs were not queued at the time of this check: both runs show completed/cancelled. Do not report macOS as passed. A new retry was not triggered because no evidence of an available retry action or authorization to change workflow configuration was established.

PR #19, a stacked draft concerning dated execution/fee ledgers, is open. Its description records remaining platform validation and does not itself prove production ledger reconciliation. PR #18's indicator/out-of-sample changes remain draft and its own description says CI has not yet been executed; Stooq mapping and corporate-action differences remain to be verified.

### Security posture

No changes to branch protection or repository rulesets. Prior recorded state remains: branch protection disabled and no rulesets returned. Dependency/security-alert status is not confirmed by this run's connector evidence.

## Data and audit status

The earlier V64 artifact findings remain unchanged:
- VUSA.L: 36 adjusted OHLC range exceptions; two expected XLON sessions absent.
- VUAG.L: 161 adjusted OHLC range exceptions; 45 zero-volume and 94 below-1,000-volume rows; two expected XLON sessions absent.
- MSFT and AAPL: no independent complete OHLC feed or exact-close USD/GBP series accepted.
- Original Yahoo/yfinance archive lacks raw provider response hashes and original provider download timestamp.
- Ledger segment-boundary differences remain unresolved against both production backtest functions.
- Indicator edge-case validation remains incomplete.

All four datasets remain **DATA REJECTED**. The complete three-fold OOS, multi-cost, slippage/spread, and matched buy-and-hold audit was not rerun because the required inputs remain unresolved.

## Explicit blockers

1. Independent complete daily OHLC, provider identity, corporate-action basis and hashes for all four instruments.
2. Authoritative instrument-master confirmation for the VUAG ticker mapping.
3. Row-by-row adjudication of 197 ETF OHLC exceptions and instrument-level explanation for missing XLON observations on 2025-10-24 and 2026-03-06.
4. Timestamp-aligned USD/GBP rates at each eligible US close.
5. Independent EMA/RSI/ATR/ADX edge-case fixtures and production formula comparison.
6. Trade execution-date, fee, drawdown and equity reconciliation between custom ledger, `bot._simulate_backtest` and `bot.run_backtest`.
7. Completed macOS CI job logs.
8. Approved read-only Streamlit paper-account export; protected `paper_state.json` remains untouched.
9. Actual AWS configuration and restore evidence remain unavailable; AWS review is design-only.

## Trade gate

**NO TRADE.** No fresh verified signal can be established. Preserve approved risk settings: risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%. No signal generation or order submission. V24 remains rejected.
