# SAFETRADE hourly engineering monitor — 2026-12-22

## Decision

**NO-GO / NO TRADE.** This check is research-only. No order was proposed or submitted; no broker or Trading 212 credentials were accessed; the protected Streamlit `paper_state.json` was not read or changed. No merge, deployment, AWS operation, or production configuration change occurred. V24 remains rejected.

## V64 branch and reproducible audit

- Research branch: `v64-reproducible-market-audit`
- Current branch head at this check: `9be7f10197ca5a4c8f61479f264743d9736c4bf5` (documentation-only monitor update dated 2026-12-21).
- Latest audit code commit with completed audit CI: `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`.
- Workflow [50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), completed successfully 2026-12-18. Job `reproducible-audit`: 25/25 independent reference/FX tests passed; compile, corrected historical audit and artifact upload steps completed.
- Artifact [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473), ZIP SHA-256: `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`.
- The user-cited earlier artifact 16079447798 was superseded by this later evidence bundle. No new code or test run was made in this check; the current branch head is later only because the 2026-12-21 report was committed.

### Data status

The 2026-12-18 audit still uses Yahoo Finance/yfinance as the sole bulk historical source. Adjusted and unadjusted requests are transformations from the same vendor, not independent sources. Source download windows, per-file hashes, raw/adjusted rows, excluded-row files, missing-session CSV, indicator comparisons, trade ledger and production reconciliation are present in the bundle, but this does not cure source independence.

| Instrument | Current status | Known exceptions / gate |
|---|---|---|
| VUSA.L | DATA REJECTED | 36 finite OHLC range inversions, also present in same-provider unadjusted data; missing XLON sessions 2025-10-24 and 2026-03-06 unresolved. 2026-12-17 vendor omission was spot-checked against StockAnalysis, not closed by a hashed bulk feed. |
| VUAG.L | DATA REJECTED | 161 finite OHLC range inversions, 45 zero-volume rows and one volume-one row; same two unresolved XLON sessions. |
| MSFT | DATA REJECTED | No complete independent historical source and no exact eligible US-close USD/GBP observations. |
| AAPL | DATA REJECTED | No complete independent historical source and no exact eligible US-close USD/GBP observations. |

All finite ETF range inversions also occur in the same vendor's unadjusted observations; dividend/split adjustment is therefore not established as their cause. Two VUSA observations coincide with corporate-action fields, but causation remains unproven. Low/zero volume is flagged, not silently discarded. No interpolation or silent repair is accepted.

### Provider search / retrieval blocker

- Stooq's historical CSV endpoint is reported as access-denied unless the user completes a page challenge or obtains a provider key; this check did not create an account, request a key, or bypass the challenge. It is not an unattended lawful source for this run.
- Alpha Vantage's full-history endpoint requires a user API key and its free tier limits full history; no key/account was requested.
- Market History's documented no-key path covers only recent US daily bars and does not supply the required UK ETF history or frozen ten-year coverage.
- LSEG/London Stock Exchange historical data is a paid Data Shop product; EODData requires registration/purchase for extended LSE history.
- StockAnalysis/S&P Global pages remain spot-check-only, not complete downloadable four-instrument datasets.
- No independent OHLC file was retrieved or hashed in this check. No exact-timestamp FX source was obtained. Daily reference FX rates and daily FX candles do not meet the same eligible US-session-close timestamp requirement.

### Indicators and ledger

The 25-test reference/FX suite passed on the tested 2026-12-18 code commit. The report and CI log explicitly retain production semantics: EMA/RSI/ADX references are separately implemented without pandas EWM; production ATR is a rolling SMA of true range while canonical Wilder ATR is reported separately; production RSI returns NaN when smoothed average loss is zero, including all-gain and flat fixtures. Gap/missing-value fixtures are included.

Production reconciliation reports matching trade counts, fee-inclusive net P&L, equity curves, ending equity and drawdown within floating-point tolerance. However, `bot._simulate_backtest` does not expose per-trade execution dates or fee components, so date-by-date execution and fee-component reconciliation is not certified. Three-fold OOS, 0.25%/0.50% per-side costs, documented spread/slippage and matching-date/matching-cost buy-and-hold remain unrun because source acceptance is blocked. No profitability claim is made.

## PR #7 and revisioned-store CI

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open, draft, unmerged, with head `6c9046111b04f31a73f001e560f01effb2c40e00`. No newer push or pull_request run was found for that unchanged head during this check; the following successful runs are historical (2026-12-07), not fresh CI on a new head:

- Revisioned JSON store / backup-authentication matrix [run 47923539109](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539109): Ubuntu, Windows and macOS all completed successfully. Each platform ran 26 revisioned-store tests; signed-manifest plus S3 tests reported 23 passed; dashboard/PaperBroker integration reported 9 passed and 4 subtests passed.
- PR persistence/backup regression [run 47923539068](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539068): completed successfully; logs show 26 revisioned-store tests, 2 state-persistence tests, 14 S3 adapter tests, 9 signed-manifest tests and 9 dashboard/PaperBroker tests (with 4 subtests).
- S3 integration [run 47923539230](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539230): completed successfully; `pip-audit` reported “No known vulnerabilities found”; full suite reported 62 passed and 4 subtests passed.
- Matching push runs [47923529121](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923529121) and [47923529127](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923529127) also completed successfully on the then-current PR head.

These logs exercise isolated fixtures, temporary files and mocked S3/signing. They are not evidence of real AWS configuration or production account validation. PR code deliberately fails closed for remote backup until an independently administered signer and trusted public-key provisioning exist.

## Repository controls and security

- GitHub branch metadata currently reports `protected: false` for both `main` and `v64-reproducible-market-audit`; the repository rulesets endpoint returned an empty list. No settings were changed.
- Current Dependabot and code-scanning alert endpoints were not accessible through the available integration. The historical PR #7 `pip-audit` pass is not a current repository-wide scan.
- No AWS credentials, KMS signer, IAM roles, S3 bucket policy, versioning, Object Lock, lifecycle retention, public-access block, TLS-only policy, audit logging or real restore were configured or verified.
- The Streamlit Community Cloud paper-account export remains outstanding. Do not infer balance, positions or trades. Preserve approved limits: 0.5% risk/trade, 1% daily loss, 20% max position fraction, 5% max drawdown.

## Current blockers and next acceptance criteria

1. Obtain complete lawful independent OHLC for all four instruments with provider identity, identifiers, currency, adjustment basis, source/retrieval timestamps, row counts and SHA-256 hashes.
2. Reconcile every ETF exception and missing XLON session (2025-10-24, 2026-03-06) against independent venue data; preserve all disputed rows and reasons.
3. Obtain timezone-aware USD/GBP observations exactly aligned to eligible MSFT/AAPL close timestamps; reject daily/bar-start FX.
4. Independently verify GBP/GBp/GBX/GBXP metadata and price scale.
5. Expose production per-trade execution-date and fee-component traces, then close ledger reconciliation.
6. Only after data gates pass, run the frozen three chronological OOS folds, all three cost levels (0.10%, 0.25%, 0.50% per side) plus documented spread/slippage, and matching-date/matching-cost buy-and-hold comparisons.
7. Obtain explicit approval for any read-only paper-account export; never read or write the protected live state autonomously.

**Trade readiness: NO TRADE.** Each of the seven demo gates remains blocked by at least one unresolved evidence item. No instrument is READY FOR USER REVIEW.
