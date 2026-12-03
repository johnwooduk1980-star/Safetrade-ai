# SAFETRADE Legacy Test Generation Audit — 3 December 2026

**Scope:** source-code review of V7–V13 scripts on the V46 research branch. This is not a fresh execution of every generation or a profitability claim.

| Generation | What the source implements | Material limits | Classification |
|---|---|---|---|
| V7 | Five-year default-watchlist screen using `run_backtest`; positive train/test return, train PF >1, test PF >1.20, >=20 OOS trades, max DD <=5%. | No benchmark-relative gate or explicit GBP multi-asset/FX portfolio ledger in this script; inherits legacy `bot.py` simulator assumptions. | Historical screen only. |
| V8 | Seven candidates ranked on development validation by return less a drawdown penalty; final 30% evaluated for selected candidate and V7 baseline. | Holdout discipline is better than repeated tuning on the test segment, but seven-way selection can overfit development data. No V45 GBP cash/units ledger or FX cost layer. | Parameter diagnostic, not durable-edge evidence. |
| V9 | Fixed V7 parameters; three chronological forward folds; 0.10%, 0.25%, 0.50% assumed cost per side; simple buy-and-hold comparison. | Each fold starts a fresh 10,000-unit account; no cross-fold compounding. Cost assumptions are not observed fills. Benchmark does not match exposure/risk. No explicit GBP multi-asset ledger or FX conversion costs. | Useful cost-stress screen, not execution-grade. |
| V10 | Diagnostic checks for GBp conversion, buy/sell accounting, missing-price fallback, fee risk, isolated state round-trip and backtest/state separation. | Not a profitability test. The missing-price finding is hard-coded to FAIL after the equity call rather than derived from an assertion; treat it as a diagnostic/reporting design flaw, not independent proof. | Engine audit only. |
| V11 | Explicit regressions for GBp/GBP conversion, missing-price valuation raising, fee-aware quantity and round-trip ledger, isolated state round-trip. | Does not test historical strategy performance, multi-asset drift, FX execution timing or profitability. | Accounting regression only. |
| V12 | Checks common fee-aware sizing formula, PaperBroker helper use, and source-level presence in historical simulator. | Three checks establish sizing parity only, not full execution/accounting or profitability. | Sizing consistency only. |
| V13 | Three fixed long-only families; three chronological folds; 0.10%, 0.25%, 0.50% costs; close signals acted on next open; simple buy-and-hold comparator. | Only three folds; fully invested returns are not comparable to risk-sized V7. No dividends, tax, FX costs, variable spreads, slippage or partial fills. Final open position is liquidated at final close. | Exploratory family screen. |

## Cross-generation findings

1. V7–V9 use the legacy single-instrument bot simulator; V13 has its own single-instrument simulator. They are not equivalent to V45's GBP cash-and-units portfolio ledger with actual holdings drift and GBP trading/FX costs.
2. V9 and V13 benchmarks are simple buy-and-hold returns, not consistently matched for risk, exposure or cash reserve. Relative return is not risk-adjusted alpha.
3. Daily OHLC bars and proportional cost assumptions cannot reproduce timestamp-matched FX, actual spreads, market impact, partial fills or intraday stop ordering.
4. Three folds and a small instrument set are exploratory evidence, not strong statistical confirmation.
5. V8 has an explicit 70/30 development/holdout design, but a single held-back segment does not erase selection risk from screening seven candidates.
6. A green workflow means code completed and its assertions passed; it does not mean a strategy passed a profitability gate.

## Current disposition

The V44 timing-corrected and V45 drift-aware results supersede contaminated V43 performance claims for V24. V45 showed V24 below its 80%-invested equal-weight benchmark in all five folds at every tested cost level. V24 remains rejected: do not tune it or start forward validation to rescue it.

V46 workflow `47150922309` completed successfully. Its six independent synthetic ledger tests passed: benchmark entry costs funded from cash, close signal not applied to a prior open interval, exact open-to-open return and drift rebalance, fees increase costs, final liquidation clears units, and invalid price data is rejected. This is engineering evidence for those test cases only, not market-data or profitability evidence.

## Safety boundaries

Research-only. No live broker connection, real orders, production deployment, main-branch merge, production settings change, or access/write to production `paper_state.json`. Preserve the £50 production paper balance.
