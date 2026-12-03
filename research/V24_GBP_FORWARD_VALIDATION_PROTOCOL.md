# SAFETRADE V24 — Prospective GBP Paper Validation Protocol

**Status:** Proposed protocol; not yet started.  
**Candidate:** Frozen V24 daily volatility-squeeze breakout.  
**Reporting currency:** GBP.  
**Research only:** No broker connection, live orders, real-money trading, or production deployment.

## 1. Purpose

Test whether the frozen V24 rules show repeatable performance prospectively after GBP currency conversion and predeclared costs. Historical V43 results are exploratory and must not be used to tune the forward test.

## 2. Start and duration

- Freeze the protocol and code before the first eligible session after 3 December 2026.
- Proposed first eligible session: 4 December 2026, subject to the relevant market being open and complete data being available.
- Minimum observation period: 8 calendar weeks.
- Maximum initial observation period: 12 calendar weeks.
- Do not restart the clock, remove poor days, or change the rules after observing results.
- If the period has too few independent completed trades for meaningful assessment, classify the result as inconclusive rather than extending selectively.

## 3. Frozen universe and rules

Universe: VUSA.L, VWRL.L, MSFT, AAPL, SGLN.L, IGLT.L, SPY, QQQ, GLD, TLT.

- 20-session Bollinger bandwidth must be in its trailing 252-session bottom quintile.
- Enter on a close above the prior 20-session high while above the 200-session simple moving average.
- Exit below the prior 10-session low or below the 200-session simple moving average.
- Signals formed at a completed close may only be acted on at the next eligible session's open.
- Equal-weight active positions, maximum total exposure 80%; remainder held as cash.
- No short positions, leverage, discretionary overrides, parameter changes, or universe substitutions.

## 4. Currency and execution assumptions

- The portfolio ledger and benchmark are denominated in GBP.
- Convert USD-denominated instruments using historical GBP/USD data aligned by trading date. Record the raw FX series and conversion rate used for every valuation and fill.
- The date-aligned daily FX conversion is an approximation, not a timestamp-matched executable FX quote. Record this limitation in every report.
- Apply 0.25% per-side trading cost to traded notional.
- Apply an additional 0.10% per-side FX conversion cost to USD-denominated buys and sells.
- Run a separate 0.50% per-side trading-cost stress calculation; it must not replace or alter the primary ledger.
- Charge entry, reductions, exits, and final liquidation costs. No double counting.
- Do not assume fills at the signal close. Record the next-open reference price and all costs separately.

## 5. Shadow ledger and benchmark

- Use a separate, isolated shadow ledger with £50 initial notional. Do not read or write production paper_state.json.
- Maintain cash, units, GBP market value, open positions, fees, FX costs, realised/unrealised P&L, and total equity.
- Maintain an 80%-invested equal-weight buy-and-hold benchmark over the same universe, in GBP, with identical entry/exit cost conventions and 20% initial cash.
- Reconcile daily equity independently from cash plus position market values; stop and flag the test on any unexplained discrepancy.
- Log missing data, stale FX, market holidays, corporate actions, and rejected or delayed theoretical fills. Never silently forward-fill beyond the previous available FX session.

## 6. Daily audit log

For every session, persist:
- UTC timestamp, market session date, source, and data freshness;
- raw asset open/close prices and GBP/USD conversion values;
- indicator values, signal state, and reason for each entry/exit/hold;
- next-session reference fill, units, exposure, trading fee, FX fee;
- daily strategy and benchmark equity, cash, drawdown, and reconciliation difference;
- data errors, missing observations, and any manual intervention (manual intervention invalidates the affected observation).

Keep append-only logs and a version/hash of the frozen code and configuration.

## 7. Predeclared assessment

At 8 weeks, assess completeness and operational correctness only; do not stop early because performance looks good or bad. Complete the 12-week window unless a safety or data-integrity failure invalidates the run.

At the end of 12 weeks, report:
- net GBP return and annualised statistics, with the short sample clearly identified;
- benchmark-relative return;
- maximum drawdown and daily volatility;
- number of completed round trips and turnover;
- realised trading and FX costs;
- exposure, cash, and concentration;
- all data gaps and accounting reconciliations;
- results under the 0.50% trading-cost stress case.

A positive result is not sufficient on its own. Require complete logs, zero unexplained accounting differences, no look-ahead, enough completed trades to interpret, and positive benchmark-relative performance after the predeclared primary costs. Even if these conditions are met, 8–12 weeks is preliminary paper evidence, not proof of future profitability or permission to trade live.

## 8. Stop conditions

Stop and mark the test invalid/inconclusive if:
- prices or FX are missing, stale, or misaligned and cannot be resolved without look-ahead;
- cash, units, fees, FX costs, or equity fail reconciliation;
- the frozen rule or universe changes;
- data source or execution assumptions change materially;
- production state or any live brokerage account is touched.

## 9. Execution-timing validation gate

The historical V43 backtest was found to apply a close-derived signal to the open-to-open return interval that began before the signal was known. Treat V43 performance as timing-contaminated and do not use its positive results as evidence for acceptance. V44 corrects this by applying the prior completed close's signal at the current session open, then measuring P&L from that open to the next open. The V44 implementation and output must be independently reviewed before this protocol can be approved or the forward clock can start.

## 10. Approval gate

This document defines a proposed protocol only. Do not start the forward clock until V44 timing validation is complete and the forward script, append-only log, FX alignment checks, benchmark accounting, and independent reconciliation have been reviewed. Never merge this research branch into production.
