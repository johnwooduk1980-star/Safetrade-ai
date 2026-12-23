# SAFETRADE hourly verification monitor — 2026-12-23 07:39 UTC

## Disposition

**DATA REJECTED / NO-GO / NO TRADE.** Research-only. No code, strategy, production configuration, broker, AWS account, Streamlit Community Cloud account or protected paper_state.json was changed or accessed. No order or signal was generated.

## New exchange-calendar finding

Fresh lookup on 2026-12-23 found both disputed dates are ordinary XLON trading days:
- 2025-10-24: LSE open, 08:00–16:30 local time (MarketCalendars, exchange_calendars:XLON). See https://marketcalendars.com/markets/lse/2025-10-24
- 2026-03-06: LSE open, 08:00–16:30 GMT (MarketCalendars, exchange_calendars:XLON). See https://marketcalendars.com/markets/lse/2026-03-06

This upgrades both from unclassified candidate dates to **expected market sessions with missing observations in the prior source snapshot**. It does not prove VUSA/VUAG themselves were continuously tradable or exclude a security-specific suspension; that requires instrument-level evidence. Do not insert or interpolate prices.

Official LSE business-day information states the exchange generally operates each weekday except recognised English/Welsh public and bank holidays: https://www.londonstockexchange.com/en/resources/markets-products/business-days

## Independent data feed attempt

Fresh docs lookup confirms GetMarketHistory:
- US daily OHLC bars are raw; split/dividend adjustments are separate actions.
- US no-key daily history can be requested over the latest two years, with a one-request-per-address/30-second limit.
- Its 1d bars represent the regular US session; timestamps are bar-open UTC.
- Global stock data describes European symbols as SWFX CFD bid quotes, not exchange prices, so it is not an acceptable independent XLON ETF source.
- FX data is a distinct dataset; no timestamp-matched USD/GBP observation was retrieved.

Docs: https://getmarkethistory.com/docs/guides/download-historical-price-data ; https://getmarkethistory.com/docs/guides/historical-stock-market-data ; https://getmarkethistory.com/data/stocks/global

An actual keyless API retrieval was attempted via the available browser/download route and failed as inaccessible. **No CSV was obtained; no new data hash or row count is claimed.** A two-year US feed also cannot replace the frozen multi-year V64 dataset. No London ETF feed or exact-close FX evidence was obtained.

## V64 status

Latest code-bearing run remains https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856 on commit 912ae47f9558d5a0e1319753a4f8d1a0336e82a5. Ubuntu job 155008480301 completed successfully. Artifact 17209360473, SHA-256 64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175. The audit source manifest is entirely Yahoo Finance/yfinance; adjusted and unadjusted pulls are not independent providers. Its 25 reference/FX fixtures passed, but data exceptions and execution-ledger limitations remain. Existing 36 VUSA.L and 161 VUAG.L OHLC range inversions remain unresolved; VUAG.L also has 45 zero-volume and one one-unit-volume observations. No fresh complete historical audit or profitability claim is justified.

## PR #7 and CI

PR #7 remains open and draft at head 6c9046111b04f31a73f001e560f01effb2c40e00: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7

- PR run 47923539068: completed success; all listed state, persistence, backup, signature, dashboard integration and compile steps completed.
- PR S3 run 47923539230: completed success; pip-audit, compile and pytest steps completed.
- Push S3 run 47923529127: failed at pip-audit; remaining steps skipped.
- Push revisioned-store run 47923529121: failed overall; Ubuntu and Windows jobs completed successfully; macOS job cancelled.
- Later revisioned-store run 47923539109: Ubuntu and Windows jobs completed successfully; macOS job 158360910696 ended **cancelled**, not queued and not passed.

The push pip-audit failure and successful PR pip-audit result are inconsistent. Pillow 13.0.0 / CVE-2026-137940 was reported in the prior failed scan; the precise dependency resolution remains to be reconciled. No dependency finding is declared fixed.

## Remaining blockers

1. No independent, complete raw OHLC dataset for VUSA.L/VUAG.L/MSFT/AAPL with provenance and hashes.
2. The two XLON dates are expected market sessions; instrument-specific cause of missing bars remains unverified.
3. USD/GBP exact eligible US-close FX timestamp evidence missing.
4. GBP/GBp/GBX/GBXP independent scale verification incomplete.
5. Production execution timestamps and fee-by-fee ledger evidence incomplete.
6. Three chronological OOS periods, requested cost matrix, spread/slippage and matched-cost buy-and-hold not completed.
7. Approved read-only Streamlit paper-account export remains outstanding.
8. macOS CI job cancelled; fresh completed successful macOS evidence absent.
9. Dependency scan discrepancy unresolved.
10. GitHub branch-protection/dependency-alert settings could not be fully rechecked through the current integration.

AWS remains design-only; no AWS resource or restore is claimed configured or verified. Approved risk settings remain 0.5% per trade, 1% daily loss, 20% maximum position fraction and 5% maximum drawdown. V24 remains rejected.

**Gate: NO TRADE.** No instrument qualifies for READY FOR USER REVIEW. No order was submitted.
