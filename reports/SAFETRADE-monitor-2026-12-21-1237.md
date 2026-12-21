# SAFETRADE monitor report — 2026-12-21 12:37 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** Research and CI evidence only. No order, broker connection, production deployment, merge, AWS operation, or access to the protected Streamlit `paper_state.json` was performed. V24 remains rejected.

## Repository state and CI

- Research branch: `v64-reproducible-market-audit`
- Current branch head observed: `aa531c1fa363113c3c403c59cc7aa6b81e09fff2` (2026-12-21 11:35:26 UTC; commit message: “Document V64 monitor status and independent data blockers”).
- Latest completed V64 workflow observed: [run 50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), commit `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`, completed 2026-12-18, job `reproducible-audit` success. This workflow predates the current branch head; no completed workflow was found for `aa531c1`.
- Latest V64 job log confirms **25/25 independent indicator/FX tests passed**; compile, corrected historical audit and artifact upload completed. Artifact [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473), ZIP SHA-256 `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`.
- The older requested artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798) remains available; its digest is `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`. Its original evidence was superseded by later audit revisions and is not data acceptance.
- The 2026-12-18 V64 run is successful CI, **not** independent market-data acceptance.

## V64 market-data findings from completed run 50257749856

The latest workflow still downloads all four instruments from Yahoo Finance via yfinance. Its adjusted and unadjusted downloads are two transformations from one provider, not independent feeds.

| Instrument | Provider rows | Material finite OHLC range inversions | Volume <= 1 | Expected sessions missing | Excluded rows |
|---|---:|---:|---:|---|---:|
| VUSA.L | 2,524 | 36 | 0 | 2025-10-24; 2026-03-06; 2026-12-17 | 37 (36 invalid OHLC + 1 incomplete session) |
| VUAG.L | 1,920 | 161 | 46 (45 zero + 1 volume-one) | 2025-10-24; 2026-03-06; 2026-12-17 | 162 (161 invalid OHLC + 1 incomplete session) |
| MSFT | 2,513 | 0 | 0 | none in this provider/calendar comparison | 0 |
| AAPL | 2,513 | 0 | 0 | none in this provider/calendar comparison | 0 |

- VUSA.L: all 36 range anomalies remain invalid in both adjusted and unadjusted provider data; audit classification count is 36 `invalid_ohlc_in_both_adjusted_and_unadjusted_sources`. This does not establish a corporate-action cause.
- VUAG.L: all 161 range anomalies remain invalid in both adjusted and unadjusted provider data; 45 zero-volume and 46 volume-at-most-one observations are separately flagged. No row was silently repaired.
- The three XLON session gaps are present in both Yahoo-derived variants. Dates 2025-10-24 and 2026-03-06 remain unresolved; 2026-12-17 is also absent in the 2026-12-18 download. No venue-grade bulk feed has closed these gaps.
- Provider file hashes and download timestamps are present in the 2026-12-18 audit log/artifact. They identify Yahoo-derived files only and do not establish source independence.
- The latest run reports currency metadata GBP for VUSA.L/VUAG.L and USD for MSFT/AAPL. GBP metadata is not sufficient to independently prove GBp/GBX scaling. USD conversion remains blocked: the daily FX series does not prove an observation at each exact eligible US close timestamp.
- The audit preserves the frozen OOS starts (VUSA 2023-12-12; VUAG 2024-09-04; MSFT/AAPL 2023-12-08), but explicitly reports `run_backtest`'s default 70/30 split differs (VUSA 2024-01-10; VUAG 2024-11-19). The custom frozen-window simulation is separately compared. Execution-date and fee-component reconciliation against both production entry points remains incomplete.

## Indicator and execution checks

- The completed V64 test suite includes all-gain, all-loss, flat, zero-denominator, overnight-gap, missing-observation, Wilder ATR gap-seed, machine-precision OHLC, and FX exact-timestamp fixtures.
- Production ATR remains simple rolling SMA of true range; canonical Wilder ATR is separately calculated and not substituted into strategy results.
- Production/reference RSI intentionally preserves NaN when average loss is zero (including all-gain and flat fixtures); this is a documented behaviour, not a pass for signal readiness.
- Production backtest fee-inclusive aggregates are reported, but trade-by-trade execution dates and fee components are not independently exposed/reconciled. Do not claim full ledger reconciliation.
- No frozen three-fold OOS / 0.10%, 0.25%, 0.50% per-side plus spread/slippage / matched-cost buy-and-hold audit was accepted or rerun on independent data.

## Independent source search

- [HF Market Data](https://www.hfmarketdata.io/) publicly advertises no-signup daily stock/ETF bars since 2010, with an example AAPL daily endpoint and a 5,000-row/request no-key limit. This is a promising US-equity candidate, but no raw file was retrieved or hashed in this run; it does not close the London ETF requirement.
- [London Stock Exchange historical products](https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products) offer official historical products and one-off history via the Data Shop. No free public full-history VUSA/VUAG download was established; no purchase or account was attempted.
- [EODData LSE history](https://www.eoddata.com/download.aspx?e=LSE) requires registration and offers longer history for purchase; not used.
- [TrueFX historical tick downloads](https://www.truefx.com/truefx-historical-downloads-2/) describe timestamped tick-level bid/offer data. A raw archive was not retrieved here; it remains only a candidate for exact-close USD/GBP construction after timestamp, pair-direction and licensing checks.

## PR #7, state store and security posture

- PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open, draft, unmerged; head `6c9046111b04f31a73f001e560f01effb2c40e00`. Its push and pull_request CI runs (2026-12-07) all completed successfully.
- Revisioned JSON matrix: Ubuntu, Windows and macOS each completed **26/26 tests** successfully; dashboard integration completed **9 tests plus 4 subtests** successfully. PR persistence: **2 passed**. S3 adapter: **14 passed**. Signed-manifest tests: **9 passed**. These are historical results on the then-current PR head, not fresh tests against a newer head.
- `pip-audit -r requirements.txt` on 2026-12-07 reported “No known vulnerabilities found”; not a fresh repository-wide Dependabot/code-scanning status.
- GitHub branch metadata currently reports both `main` and `v64-reproducible-market-audit` as `protected=false`. No settings were changed. This leaves required-check enforcement absent.
- AWS remains design-only: no credentials/account access; no bucket policy, versioning, KMS, Object Lock, IAM separation, or real restore has been configured or verified.

## Remaining blockers and gate

1. Independent full-history daily OHLC for all four instruments, especially venue-quality XLON VUSA/VUAG data.
2. Row-level independent reconciliation of 36 VUSA and 161 VUAG invalid OHLC observations and the missing XLON dates above.
3. Verified quote currency and GBP/GBp/GBX/GBXP scale, with pence conversion exactly once.
4. Timestamp-exact USD/GBP observations for MSFT/AAPL eligible US closes.
5. Per-trade production execution-date and fee-component trace reconciliation.
6. Approved read-only Streamlit paper-account export; intentionally still outstanding and no protected file accessed.
7. Fresh completed-candle signal after all instrument gates; no current signal is authorised.

**NO TRADE.** Do not run performance acceptance or propose an order while any blocker remains. Approved risk settings remain unchanged: 0.5% risk per trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown.
