# SAFETRADE V64 verification report — 2026-12-18

## Disposition

**Overall: NO-GO / NO TRADE.** This is a reproducibility and data-quality report, not a profitability claim. No order, broker connection, deployment, merge, production configuration change, or production paper-state access occurred.

## Verified run and artifact

- Research branch: `v64-reproducible-market-audit`
- Tested code commit: `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`
- Workflow run: [50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856)
- Job: `reproducible-audit`; completed successfully.
- Indicator/FX/reference suite: **25 tests passed**; compile and audit steps succeeded.
- Artifact: [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473)
- Artifact ZIP SHA-256: `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`
- Audit generated: `2026-12-18T08:33:21.085761Z`
- Source provider: Yahoo Finance via yfinance; daily adjusted and unadjusted requests with actions enabled. Adjusted and unadjusted downloads are two transformations from one provider, not independent sources.

## Source provenance

Data-row counts exclude CSV headers. Source CSV hashes are from this exact artifact.

| Instrument | Rows | Adjusted SHA-256 | Unadjusted SHA-256 |
|---|---:|---|---|
| VUSA.L | 2,524 | `5473d2df926c5ceafee900d529819981ba9e05a5fe15858bd8d21fc1e753fa39` | `5b017abe8ff67a3a881eabb93b7dfbe55410685950757a3365bfaebded5adaa5` |
| VUAG.L | 1,920 | `9dc9a055398fc50a53a891f63ba121e2f0654ed6a36f8fad5399e6bc405a0bec` | `7551f683eba3c29d3d005e728f0a249ca96a6f7f3b75357a96a22f6814eb4d8d` |
| MSFT | 2,513 | `c3cc95806d46526414d5f3aa6c0721bb4841f6b23d37f1c94fd45555f72e42a2` | `4dc6222d00be834810fbd9e3c419ce1bdadacc9cb7ebdb5e474628c29da3ee13` |
| AAPL | 2,513 | `9881a51bf6e9d3a7a52a141a3e7c39a7731fcc22869a7e6eeb0f2ec5ae617ae3` | `d671b4333dcca60a3b2078de0714794dc107231f957b101615377955510a36a6` |

Download windows (UTC):
- VUSA.L: 08:33:10.510992–08:33:11.031657
- VUAG.L: 08:33:13.378042–08:33:13.663940
- MSFT: 08:33:15.267134–08:33:15.751212
- AAPL: 08:33:18.141728–08:33:18.469710

The artifact retains adjusted/unadjusted source files, per-row observations, exclusions, missing-session CSV, indicator comparisons, equity curves, trade ledger and production reconciliation.

## UK ETF data-quality findings

- VUSA.L: **36 finite material OHLC range inversions**. No zero/low-volume rows.
- VUAG.L: **161 finite material OHLC range inversions**; **45 zero-volume rows** and **46 rows with volume <= 1** (the 46 comprises the 45 zero-volume rows plus one volume-one row).
- Every finite range inversion is also invalid in the same-provider unadjusted download. The evidence therefore does not establish dividend/split adjustment as the cause. These remain source/vendor OHLC invalid pending venue confirmation.
- Two VUSA rows coincide with a corporate-action field, but the unadjusted rows are also invalid; action causation is not established.
- Zero/low volume is flagged, not automatically excluded. The exact dated row-level exceptions and action flags are in the artifact CSVs.
- The source report distinguishes finite range inversions from non-finite values. It also records the current in-progress 18 December bar as incomplete and excludes it from strategy calculations without altering it.

### Missing expected XLON sessions

Both VUSA.L and VUAG.L have no eligible completed bar on:
- 24 October 2025
- 6 March 2026
- 17 December 2026

A separate S&P Global Market Intelligence-disclosed source (StockAnalysis) publishes completed 17 December 2026 OHLCV for both VUSA and VUAG. That supports classifying 17 December as a Yahoo/vendor omission rather than an exchange closure. It is a web-page spot check, not a hashed bulk export or complete historical feed:
- VUSA: https://stockanalysis.com/quote/lon/VUSA/history/
- VUAG: https://stockanalysis.com/quote/lon/VUAG/history/

The two older XLON omissions remain unresolved without direct independent venue history. No missing prices were interpolated or inserted.

## Exchange calendar mapping

- VUSA.L and VUAG.L request XLON and resolve to XLON.
- MSFT and AAPL now explicitly request XNAS.
- The installed `exchange_calendars` implementation resolves XNAS to its XNYS alias. The artifact records both requested and resolved identifiers; the library currently returns the same session schedule for those aliases. This is transparent alias handling, not evidence that an independent Nasdaq venue feed was retrieved.
- The Nasdaq-listed US tickers remain subject to XNAS expected-session validation; no missing sessions were reported by the aliased calendar in this run.

## Independent-source spot checks

StockAnalysis identifies S&P Global Market Intelligence as the historical-price source and exposes current daily OHLCV for the four instruments. The available public pages show only a limited rolling history, not a full independently downloadable ten-year dataset. The pages provide useful spot checks, not the independent four-instrument historical file required for acceptance:
- VUSA: https://stockanalysis.com/quote/lon/VUSA/history/
- VUAG: https://stockanalysis.com/quote/lon/VUAG/history/
- MSFT: https://stockanalysis.com/stocks/msft/history/
- AAPL: https://stockanalysis.com/stocks/aapl/history/

Nasdaq advertises up to ten years of daily historical prices, but a complete downloadable OHLCV series was not retrieved in this run: https://www.nasdaq.com/market-activity/quotes/historical

## Indicators and edge cases

The 25-test suite passed. The independent reference implementation avoids pandas `ewm` and tests EMA/RSI/ATR/ADX numeric outputs and NaN masks, all gains, all losses, flat series, zero denominators, missing observations, overnight price gaps, and invalid OHLC.

Semantics remain explicit:
- Production ATR is a rolling SMA of true range; canonical Wilder ATR is separately calculated and is not substituted.
- Production RSI returns NaN when average loss is zero; all-gain and flat cases therefore remain NaN.
- Recursive EMA/RSI/ADX reference state carries across missing values according to the tested policy; rolling SMA ATR requires a fresh complete window after a gap.
- Passing implementation tests does not validate Yahoo source-price integrity.

## Frozen out-of-sample outputs (native quote units)

These are unvalidated Yahoo-derived research outputs at the existing 0.10% per-side cost only; they are not established performance.

| Instrument | Frozen OOS start | Trades | Net P&L | Ending equity | Max drawdown | Fees |
|---|---|---:|---:|---:|---:|---:|
| VUSA.L (GBP) | 2023-12-12 | 63 | -90.09 | 9,909.91 | -3.820% | 217.59 |
| VUAG.L (GBP) | 2024-09-04 | 36 | -114.33 | 9,885.67 | -3.708% | 135.87 |
| MSFT (USD) | 2023-12-08 | 32 | +67.45 | 10,067.45 | -2.540% | 87.61 |
| AAPL (USD) | 2023-12-08 | 45 | -12.29 | 9,987.71 | -2.441% | 103.89 |

The production reconciliation matches trade counts, fee-inclusive net trade P&L, equity curves, ending equity and drawdown within floating-point tolerance. However, `bot._simulate_backtest` does not expose per-trade execution dates or a fee breakdown, so direct independent production execution-date and fee-component reconciliation is not certified.

The full required three-fold OOS, 0.25% and 0.50% per-side cost runs, documented spread/slippage, and exactly matched buy-and-hold benchmarks were not run because source-data acceptance gates remain unresolved.

## FX and currency

MSFT and AAPL are USD. The production path requires exactly one timezone-aware FX observation at the eligible asset timestamp. The daily FX candles in the current audit do not prove same-time US close alignment. USD-to-GBP results remain blocked. GBP/GBp/GBX/GBXP scaling has not been independently validated for the four complete historical source series.

## Instrument disposition

- VUSA.L: **DATA REJECTED** — 36 invalid finite OHLC rows; missing XLON sessions; no full independent OHLC history.
- VUAG.L: **DATA REJECTED** — 161 invalid finite OHLC rows; 45 zero-volume and one volume-one observations; missing XLON sessions; no full independent OHLC history.
- MSFT: **DATA REJECTED for trading** — no complete independent daily dataset and no exact-close USD/GBP series.
- AAPL: **DATA REJECTED for trading** — no complete independent daily dataset and no exact-close USD/GBP series.

## Remaining blockers and safety

1. Obtain a lawful, complete independent historical OHLCV dataset for each instrument; no subscriptions, accounts, trials or credentials were obtained.
2. Reconcile every VUSA/VUAG exception against the independent feed and direct XLON sessions, including 24 October 2025 and 6 March 2026.
3. Obtain exact timestamped USD/GBP observations for each eligible US close.
4. Verify GBP/pence metadata and scale independently.
5. Expose production execution dates and fee components, then reconcile the full ledger.
6. Only after all data gates pass, run the three chronological OOS segments, 0.10%/0.25%/0.50% per-side costs plus spread/slippage, and matching-date/cost buy-and-hold comparisons.

No signal is authorised. No paper-account state or protected `paper_state.json` was accessed. Approved risk settings remain 0.5% per trade, 1% daily loss lock, 20% maximum position fraction and 5% maximum drawdown. V24 remains rejected.
