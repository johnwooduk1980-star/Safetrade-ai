# SAFETRADE hourly verification monitor — 2026-12-21 17:36 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** Research-only. No application code, strategy settings, broker connection, order, production state, AWS resource, deployment, or merge was changed. Protected Streamlit Community Cloud `paper_state.json` was not accessed. V24 remains rejected.

## Branch and V64 CI evidence

- Research branch: `v64-reproducible-market-audit`
- Exact branch head at this check: `485c97568083251a34e2719d9e6e4b004d152306`.
- Compared with the latest inspected V64 test commit `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`: 34 commits ahead, 0 behind. The comparison lists documentation/evidence additions only; no application-code or test changes were present in that range.
- No push or pull_request workflow runs were returned for the current branch head `485c975...`. Therefore there is **no fresh CI result for the current head**.
- Latest V64 executable evidence remains workflow [50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), tested commit `912ae47...`, dated 18 December 2026. Its sole job `reproducible-audit` completed successfully; actual log says `Ran 25 tests in 0.258s`. Artifact [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473) uploaded (2,934,478 bytes). This is not current-head CI and does not close the data/ledger gates.
- Earlier requested artifact 16079447798 remains superseded by the later artifact above; no claim is made that either artifact independently proves market-data validity.

### Unresolved V64 evidence

- Yahoo Finance/yfinance is still the only accepted historical OHLC provider in the audit. Adjusted and unadjusted pulls from the same provider are not independent.
- VUSA.L: 36 adjusted-OHLC range anomalies remain unclassified.
- VUAG.L: 161 adjusted-OHLC range anomalies remain unclassified; 45 zero-volume and 46 volume<=1 observations remain unresolved.
- Expected XLON sessions still flagged missing: **2025-10-24** and **2026-03-06**. No inferred prices or interpolations were made.
- Production indicator behaviour remains documented: rolling-SMA ATR differs from Wilder ATR; RSI yields NaN where average loss is zero in the production implementation. The 25 fixtures verify these implementation semantics, not canonicality or complete data correctness.
- The custom ledger cannot yet be certified against both production backtest paths: the inspected audit says `bot._simulate_backtest` does not expose per-trade entry/exit dates and a complete fee breakdown for direct date-level parity. Do not infer reconciliation from aggregate returns.
- Exact US-close FX remains unaccepted; same-session daily FX or hourly bar-start values do not satisfy exact timestamp alignment.

## Cross-platform state-store / PR #7

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) is still open, draft, unmerged. Current PR head observed: `6c9046111b04f31a73f001e560f01effb2c40e00`.

The linked commit has historical completed push and pull_request workflows, not fresh runs at this check:
- Pull-request matrix [47923539109](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539109): Ubuntu, Windows, macOS all completed successfully. Actual logs show 26 unittest cases and 23 pytest cases, plus dashboard integration `9 passed, 4 subtests passed` on each platform.
- Pull-request persistence/backup [47923539068](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539068): completed successfully; logs include `62 passed, 4 subtests passed`, 9 additional unittest cases and compilation.
- Pull-request S3 adapter [47923539230](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539230): completed successfully.
- Matching push workflows [47923529121](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923529121) and [47923529127](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923529127) also completed successfully.
- These are historical evidence (7–8 December), not proof that a fresh run passed against a newly changed head. No code was changed in this monitor.

## PRs requiring containment

- PR #18 remains draft at head `11208ccb220392951202a586d206c29f6a8f88ec`; it proposes Wilder-smoothed indicator conventions and a Stooq comparison. Its body explicitly says CI has not yet run. Keep separate from the frozen production strategy; do not tune or merge it.
- PR #17 remains draft at head `a2cde06378f5f9fb853ddb2cd6ecccd3a33782e3`. Its diff contains Trading 212 demo POST helpers and Streamlit order controls. This monitor did not invoke them. Keep the branch isolated and do not enable its order-write switch; no order was submitted.

## Independent provider research — candidates, not accepted data

- Financial Times exposes VUSA:LSE:GBP daily OHLC/volume history, but its public page indicates only one year is viewable at a time. This is a useful independent cross-check candidate, not yet a retrieved/hash-preserved full-history file: https://markets.ft.com/data/etfs/tearsheet/historical?s=VUSA%3ALSE%3AGBP
- Vanguard's official product page identifies VUAG's GBP London listing (ISIN IE00BFMXXD54; Bloomberg VUAG LN; Reuters VAVUAG.L) and advertises a 1,959-price download. The page also lists USD and other exchange listings for the same fund. This helps resolve instrument identity, but the retrieved public page alone does not establish a full daily OHLCV archive or adjustment basis: https://www.vanguard.co.uk/professional/product/etf/equity/9694/main.fafd37a76ef6915c.js
- Stooq remains unaccepted: no raw file was retrieved in this check, and ticker/venue mapping plus corporate-action basis need validation. Do not treat a Yahoo-vs-Stooq comparison as independent until the Stooq source response and instrument identity are proven.
- Alpha Vantage documentation says full daily history (25+ years) requires a premium key; free compact output is limited to 100 points. No key/account was requested or used: https://www.alphavantage.co/documentation/
- TrueFX advertises historical tick data, but the current official page primarily directs customers to paid streaming plans. No archive, access rights, pair direction, or aligned USD/GBP close observations were retrieved/verified: https://www.truefx.com/
- No downloaded source files were accepted; therefore no SHA-256, row count, retrieval timestamp, or source adjustment-basis claims are reported for these candidates.

## Repository security and AWS

- Main-branch protection endpoint returned HTTP 403 (integration lacks permission to read this admin endpoint). Repository rulesets endpoint returned an empty list. Current branch-protection status therefore cannot be independently confirmed in this check; no settings were changed.
- Dependabot and code-scanning alert endpoints were not available through the connected GitHub integration. Dependency/security alert status is **unverified**, not clean.
- PR #7 explicitly states no AWS bucket, IAM role, KMS signer, versioning, Object Lock, lifecycle retention, public-access block, TLS-only policy, or real restore has been configured/verified. AWS review remains design-only; no credentials/account access were used.

## PaperBroker and stop-loss diagnostics

No new executable tests were run in this check. Prior historical CI is recorded above only. The current unresolved items remain transaction recovery/uncertain-commit and restart coverage, duplicate-candle idempotency, end-to-end ledger parity, and synthetic stop-fill precedence/gap scenarios. Do not label these as passed based on the older matrix.

The approved risk settings remain unchanged: `risk_per_trade=0.5%`, `daily_loss_limit=1%`, `max_position_fraction=20%`, `max_drawdown=5%`. The real Streamlit Community Cloud paper-account export remains outstanding and was not accessed.

## Instrument readiness

| Instrument | Status | Principal blockers |
|---|---|---|
| VUSA.L | DATA REJECTED | 36 OHLC anomalies; missing XLON session; no independent full-history file; currency/adjustment provenance unresolved |
| VUAG.L | DATA REJECTED | 161 OHLC anomalies; zero/low-volume exceptions; missing XLON session; no independent full-history OHLCV file |
| MSFT | DATA REJECTED | No accepted independent raw OHLC file with provenance/hash; exact-close USD/GBP FX absent |
| AAPL | DATA REJECTED | No accepted independent raw OHLC file with provenance/hash; exact-close USD/GBP FX absent |

Do not run the full OOS/multi-cost/benchmark audit until every required data and ledger gate is resolved. No profitability claim is made.

**Final gate: NO TRADE.** No instrument has a certified fresh signal, complete independent data, synchronized FX where required, reconciled execution ledger, and approved read-only account state. No autonomous or manual order was submitted.
