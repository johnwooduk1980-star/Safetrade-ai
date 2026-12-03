# SAFETRADE Research Test Standard — V45

Status: mandatory research controls; this is not approval for live trading.

## Test hierarchy

1. **Code integrity:** deterministic synthetic tests for signal timing, position sizing, holdings drift, fee arithmetic, FX cost application, cash/units reconciliation, final liquidation, and benchmark construction.
2. **Data integrity:** record source, retrieval timestamp, timezone, currency, corporate-action adjustment mode, duplicate/missing sessions, stale observations, and FX age. Reject unexplained gaps and non-positive values. Never fill future data backwards.
3. **Execution integrity:** close-derived signals execute no earlier than the next eligible open. Model actual units and cash, mark positions to market, calculate drifted weights, trade only the difference to target, and charge costs on actual traded notional. Report FX as an approximation unless timestamp-matched.
4. **Accounting integrity:** independently reconcile equity = cash + marked holdings each session; fees and FX charges must reconcile to transaction-level records; final liquidation must leave zero units.
5. **Benchmark integrity:** same universe, dates, reporting currency, initial capital, entry/exit convention, and cost model. Report both exposure-matched buy-and-hold and cash benchmark. Do not claim volatility-matched unless explicitly constructed.
6. **Out-of-sample integrity:** chronological walk-forward folds; no random shuffling; indicators warmed only with information available before each fold; no tuning on evaluation folds. Preserve a final untouched holdout.
7. **Robustness:** multiple cost levels including 0.25% and 0.50% per side plus FX costs; per-asset, leave-one-out, subperiod, bull/bear/high-volatility, and parameter-neighbourhood diagnostics. Neighbourhood checks are diagnostic only and must not be used to select a best parameter after seeing holdout results.
8. **Bias checks:** disclose survivorship, instrument inception/history limits, adjusted-price limitations, dividends/distributions, delistings, fund/index proxy differences, and data vendor revisions. A ten-instrument basket is not a broad market sample.
9. **Statistical caution:** show number of trades, independent signal events, turnover, exposure, confidence intervals or bootstrap uncertainty where meaningful. Do not rely on Sharpe alone or annualise short samples as if stable.
10. **Prospective validation:** only after all gates pass; fixed 8–12 week observation, immutable code/config hash, append-only records, no selective restarts, no parameter changes, separate £50 shadow ledger, no production-state access.

## Mandatory rejection gates

Reject or mark inconclusive if:
- signal timing is not demonstrably causal;
- any unexplained accounting discrepancy exists;
- missing/stale data or FX is silently substituted;
- costs are not applied to actual traded notional;
- benchmark cost treatment differs materially;
- performance depends on one asset or one narrow period without a clear qualification;
- primary-cost results fail to beat the benchmark consistently;
- realistic stress costs erase the claimed edge;
- the untouched holdout or prospective sample is insufficient.

## Current V45 scope and limits

V45 introduces actual units, cash, mark-to-market drift, turnover calculated from actual trades, explicit entry/exit costs, and a benchmark whose entry costs are funded from cash. Synthetic unit tests are included. The historical run remains exploratory until CI passes and its report is independently audited. This standard does not cure survivorship bias, guarantee timestamp-matched FX execution, or establish profitability.

## V45 result review — 3 December 2026

The V45 timing-corrected, drift-aware cash-and-units ledger run completed successfully, and its four synthetic regression tests passed. The V46 independent regression suite adds exact expected open-to-open return and drift-turnover assertions plus invalid-price rejection.

The frozen V24 strategy underperformed the 80%-invested equal-weight buy-and-hold benchmark in every chronological fold at every tested cost. V45 mean relative CAGR by trading cost per side was:
- 0.10%: -5.4845 percentage points (0/5 folds beat benchmark)
- 0.25%: -9.9194 pp (0/5)
- 0.50%: -16.8904 pp (0/5)
- 0.75%: -23.3673 pp (0/5)
- 1.00%: -29.3832 pp (0/5)

Decision: reject V24 as a candidate under this historical test. Do not tune parameters, change the universe, or start forward validation to try to reverse this result. The result is a rejection of this implementation on this test, not proof that all trading strategies are unprofitable.

The V45 report records Yahoo Finance daily adjusted prices, date-aligned rather than timestamp-matched FX, no detailed dividend reconciliation, no tax/slippage/market-impact/cash-interest modelling, and a ten-instrument universe. These limitations prevent treating the report as execution-grade evidence. V45 success means the workflow and current synthetic checks passed; it does not mean the research engine has passed every research-standard gate.
