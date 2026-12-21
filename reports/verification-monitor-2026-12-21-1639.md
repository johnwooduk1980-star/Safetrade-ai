# SAFETRADE hourly monitor — 2026-12-21 16:39 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** Research-only. No order, broker request, deployment, merge, AWS operation, or access to protected Streamlit Community Cloud `paper_state.json` was performed. V24 remains rejected.

## V64 latest verified evidence

- Branch: `v64-reproducible-market-audit`; the last recorded branch head in the prior report is `4e8fc536ac6c97a8ca9a679294678152da396d11`. This check did not change application code.
- Latest code/test workflow inspected: [50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), commit `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`, 2026-12-18. The single `reproducible-audit` job completed successfully; all listed workflow steps completed.
- The job log explicitly shows 25 independent test methods across exact-timestamp FX/currency, exchange-calendar mapping, missing-observation behavior, RSI edge cases, SMA-vs-Wilder ATR, OHLC inversion/precision, and overnight true-range gap fixtures. The log includes successful `unittest` case output; no failures are shown.
- Artifact: [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473), 2,934,478 bytes; ZIP SHA-256 `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399bdd0b0d16175`.
- This workflow is newer than the original 7 December artifact 16079447798, but it is still a 18 December run, not a run against the current documentation-only branch head.

### Audit limitations remain material

- Data provider remains Yahoo Finance/yfinance; its adjusted and unadjusted pulls are not independent providers.
- The audit log records retrieval timestamps and source-observation/excluded-row outputs, but vendor revision identity is unavailable.
- VUSA.L has 36 OHLC range anomalies; VUAG.L has 161. VUAG.L has 45 zero-volume and 46 volume<=1 observations. These remain unresolved, not classified as harmless corporate-action behaviour.
- Missing expected XLON sessions still listed: 2025-10-24 and 2026-03-06.
- Indicator edge fixtures pass for the implemented semantics: production RSI is NaN for all-gain and flat series because zero average loss is NaN; all-loss RSI is zero. Production ATR remains rolling SMA of true range; Wilder ATR is separately calculated and intentionally differs. This verifies defined implementation behaviour, not that production conventions are canonical.
- The report log states production `bot._simulate_backtest` does not expose per-trade entry/exit dates or a fee breakdown. Research ledger execution dates therefore cannot be certified by a direct date-by-date three-way comparison.
- Exact-close FX tests exist, but no independently sourced timestamped FX dataset has been accepted.

## PR #7 and cross-platform CI

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open and draft. Its latest observed CI runs are historical (7–8 December), not fresh checks against a newly verified head:

- [47923539109](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539109): Ubuntu, Windows, macOS revisioned-store jobs all completed successfully. Each platform log ends with dashboard integration `9 passed, 4 subtests passed`; the report records 26 unittest cases and 23 adapter cases.
- [47923539068](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539068): persistence/backup job completed; `62 passed, 4 subtests passed`, 9 unittest cases and compilation completed.
- [47923539230](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539230): S3 adapter integration job completed successfully; historical test evidence only.
- No AWS bucket, IAM role, KMS key, Object Lock, versioning, lifecycle, TLS-only policy, or real restore has been configured or verified.

## Newly surfaced draft PRs requiring careful review

- [PR #18](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/18) proposes Wilder-smoothed RSI/ATR/ADX and a Yahoo-vs-Stooq comparison. Its own description says CI has not yet run. It changes indicator conventions and must not be merged or used to tune/rescue the frozen strategy; compare as a separately labelled research variant only.
- [PR #17](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/17) proposes demo order-write helpers with a default-off switch. This monitor did not inspect or execute those paths. It remains draft/unmerged and outside this run's allowed activity. No demo order capability is enabled by this report.

## Independent data-source blocker

- Official LSE documentation says historical exchange data is available through its Data Shop as one-off purchases or subscriptions; licensing is required for exchange-data use. This is not a no-cost public full-history feed. See [LSE historical data products](https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products) and [LSE market-data licensing](https://www.londonstockexchange.com/en/markets-products/market-data/market-data-licensing).
- The EODData LSE historical page states registration/membership and purchase for historical data; it does not meet the no-account/no-purchase constraint.
- HF Market Data remains only a US-stock candidate; no raw response/file has been retrieved and hashed in this run. It does not establish VUSA.L/VUAG.L coverage.
- TrueFX historical tick data remains unverified for freely accessible archives, pair direction, and exact market-close observations. No FX file has been accepted.

## Trading gate

VUSA.L, VUAG.L, MSFT and AAPL remain **DATA REJECTED** for readiness. Outstanding gates include independent lawful OHLC source files and hashes, full exchange-calendar/row exception reconciliation, USD/GBP exact-close observations, currency scale proof, production execution-date/fee ledger parity, and the approved read-only Streamlit paper-account export.

Approved risk settings remain unchanged: 0.5% risk/trade, 1% daily loss limit, 20% maximum position fraction, 5% maximum drawdown. No protected paper state was read or modified.

**NO TRADE.** No signal is certified and no order has been submitted.
