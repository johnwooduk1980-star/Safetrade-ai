# Deeper execution-engine audit — 3 December 2026

**Branch:** `v46-v24-independent-ledger-tests`  
**Scope:** read-only source inspection of `bot.py` and `scripts/run_v45_research.py`, plus isolated synthetic reproduction tests. No production state or settings were accessed.

## Confirmed source-level findings

### 1. Legacy single-asset backtest does not test a newly opened position against the entry day's low

In `bot._simulate_backtest`, the existing-position stop block runs before the entry block. If flat at the start of a bar, a prior-close signal can open a position at that bar's open, but the same bar's low is never checked against the newly calculated stop. The position is first eligible for stop evaluation on the following bar.

This can materially overstate a trade when the entry day trades through the stop and later recovers. An isolated synthetic reproduction has been added at `tests/test_legacy_execution_diagnostics.py`.

### 2. Legacy backtest checks today's low before executing a prior-close market exit at today's open

For an existing position, the simulator tests `row.Low <= stop` before it evaluates the exit signal derived from the previous completed candle. If the previous close already generated an exit signal, a market exit should be eligible at the current open. The current code can instead record a stop fill based on a later intraday low. This changes the execution sequence and fill price. It may be conservative in some cases, but it is not the stated next-open market-exit model.

The second synthetic reproduction in `tests/test_legacy_execution_diagnostics.py` records this sequencing behaviour.

### 3. Legacy backtest and paper engine are not execution-identical

The historical simulator uses daily OHLC assumptions and a separate simplified position state. The live/paper broker path updates trailing stops from a latest close and receives a signal from the current latest indicator calculation. These paths have different data timing and event handling; V12's shared quantity helper alone does not establish full order/stop parity.

## V45 ledger review

### Positive controls observed in source

- Signals are evaluated from a prior completed date and applied at the current open.
- P&L is marked current open to next open.
- Holdings are represented as actual units plus cash.
- Rebalances target 80% total exposure equally across active assets.
- Trading costs are charged on actual traded GBP notional; an additional FX cost is charged on USD-asset turnover.
- A post-trade equity reconciliation is performed.
- Final liquidation clears units and charges final trading/FX costs.
- Benchmark entry costs are funded from its initial cash reserve.

### Remaining material limitations / questions

1. **FX timing:** USD prices are converted using daily GBP/USD open and close observations aligned by date. This is explicitly an approximation, not timestamp-matched execution FX.
2. **Calendar intersection:** concatenating all asset histories and dropping any row with a missing value creates a common-date intersection. UK and US exchange holidays differ, so the resulting signal windows are common observations, not each instrument's native trading sessions. The impact needs quantification.
3. **Universe concentration / proxy duplication:** the ten instruments include overlapping exposures (e.g. US broad-market/large-cap equity proxies and gold proxies) and only current surviving instruments. The current-universe test cannot establish survivorship-free historical universe performance.
4. **Adjusted data:** `load_prices` requests Yahoo Finance `auto_adjust=True`. This adjusts OHLC history, but the research ledger does not separately model distribution cash flows, fund share changes, withholding tax or exact reinvestment. Confirm the vendor's adjustment semantics and document that the test is a price-adjusted proxy rather than a broker-reconciled total-return ledger.
5. **Data provenance:** the script does not persist per-symbol raw response hashes, retrieval timestamps, vendor revision identifiers, missing-session diagnostics, or stale-observation reports. A generated timestamp alone is not a reproducible data snapshot.
6. **Benchmark interpretation:** the 80%-invested equal-weight benchmark matches the strategy's maximum exposure, not realised daily exposure or volatility. It is useful context but not a risk-matched comparator.
7. **Execution costs:** proportional costs are assumptions; no observed bid/ask spread, market impact, slippage, partial fills, FX spread, or cash interest.
8. **Fold independence:** each fold starts from £10,000 and is liquidated; results are separate experiments, not a compounded investor path. This is valid for fold comparison but must not be presented as a continuous account history.
9. **Signal construction:** `squeeze.shift(1)` requires the squeeze condition to have occurred one session before the breakout signal. This appears to encode a prior-squeeze-then-breakout rule, not an accidental execution look-ahead; keep the rule definition explicit.
10. **Robustness diagnostics:** per-asset and leave-one-out loops mutate the global `ASSETS` list temporarily and restore it after each complete loop. A failure mid-loop could leave global state changed for later report sections; use `try/finally` around temporary universe changes in a future isolated refactor.

## Research disposition

- The two legacy execution sequencing issues are defects to fix or explicitly model in a future isolated engine; do not alter production `bot.py` or merge changes.
- V45's ledger is more rigorous than the legacy simulator but is not execution-grade due to the limitations above.
- V24 remains rejected on V45's corrected five-fold evidence. Do not tune it or start forward validation to rescue it.
- No candidate is authorised for live trading or deployment.

## Next tests

- Add assertions that a new entry's stop is eligible on the entry bar under a clearly specified OHLC event-order convention.
- Add assertions that prior-close market exits execute at the next open before subsequent intraday lows.
- Quantify common-calendar row loss and native-session signal differences.
- Persist raw data snapshots and metadata; add duplicate, gap, stale-price and FX-age checks.
- Reconcile distributions/corporate actions and benchmark cash/holdings independently.
- Add try/finally protection to temporary asset-universe mutation in V45 research diagnostics.

## Safety boundary

Research branch only. No live broker, real orders, production deployment, main merge, production settings changes, or reads/writes of production `paper_state.json`. Preserve the £50 paper balance.
