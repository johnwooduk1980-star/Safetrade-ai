# SAFETRADE Legacy Test Generation Audit — 3 December 2026

Scope: read-only review of the main-branch V7–V13 research and engine audit scripts/workflows. This is a source-code review, not a claim that every workflow or artifact has been independently rerun.

| Generation | What it checks | Initial evidence / limitations | Classification |
|---|---|---|---|
| V7 | Five-year profitability screen on DEFAULT_WATCHLIST; train/test returns, profit factor, minimum 20 test trades, max drawdown threshold | Script does not itself declare a common GBP conversion layer, exposure-matched benchmark, multi-fold walk-forward test, or FX costs. Depends on bot.py backtest assumptions. | Screening only; not a robust strategy validation |
| V8 | Seven fixed parameter candidates; development selection and final 30% holdout | A holdout is explicitly described, but the final holdout is not sufficient by itself to cure candidate-selection bias, regime concentration, execution assumptions, or lack of independent currency/cost/benchmark controls. | Diagnostic/selection research; holdout evidence requires full leakage audit |
| V9 | Fixed V7 rules; three chronological folds; 0.10%, 0.25%, 0.50% costs; buy-and-hold comparison | Better pre-registration and cost sensitivity. Uses the legacy bot simulator; the source does not establish the V45 actual-unit drift ledger or common GBP/FX treatment. | Useful robustness screen; not execution-grade |
| V10 | Read-only production engine audit | Tests selected engine behaviors such as GBp-to-GBP conversion, broker buy/sell accounting, and risk controls. It is not an investment strategy performance test. | Engine unit audit only |
| V11 | Accounting regression tests | Adds currency, missing-price blocking, fee-aware sizing and ledger checks. Still not a full historical strategy simulator validation. | Accounting regression only |
| V12 | Risk-sizing parity | Checks shared fee-aware quantity sizing is used by paper broker and backtest code. Not an out-of-sample profitability test. | Sizing consistency only |
| V13 | Three fixed strategy families over DEFAULT_WATCHLIST; next-open signal execution; three folds and cost scenarios | Uses a single-instrument simulator and price history. The source does not establish the V45 multi-asset GBP cash/units ledger, FX costs or exposure-matched benchmark. | Exploratory family screen; not comparable to V45 |

## Cross-generation conclusions

1. A green GitHub Actions workflow means the script completed; it does not mean the strategy passed investment-quality validation.
2. V7–V9 and V13 results must not be compared directly with V45 unless the same causal execution, currency conversion, actual-units accounting, fees, and benchmark are applied.
3. V10–V12 are valuable software controls but do not establish profitability.
4. Legacy scripts depend on the production bot module for some backtest behavior. Their historical results are therefore conditional on the exact bot.py version and simulator implementation used at the time.
5. V45 is currently the strongest accounting model in this research line, but its market data and FX limitations remain material. V46 exact-value synthetic ledger tests have passed; that is an engineering check, not proof of market-data or strategy validity.

## Next audit work

- Trace bot.py historical simulator line-by-line for signal timestamp, entry/exit open, stops, position sizing, partial fills, slippage, fees, corporate actions and cash reconciliation.
- Inspect complete V8 holdout selection flow and V13 family-fold boundaries for leakage.
- Recover and inspect historical artifacts for V7–V13 and V39–V42 before publishing numeric comparisons.
- Keep V24 rejected; do not retune it or start its forward test.
- Preserve production state and the £50 paper balance.
