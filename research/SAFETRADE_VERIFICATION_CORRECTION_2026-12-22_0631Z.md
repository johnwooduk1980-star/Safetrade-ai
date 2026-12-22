# SAFETRADE verification correction — 2026-12-22 06:31 UTC

## Decision

**NO-GO / NO TRADE.** This is a discrete monitor check. No orders, broker access, deployment, merge, AWS operation, production configuration change, or access to protected Streamlit `paper_state.json`. V24 remains rejected.

## Direct inspection of requested V64 artifact

Inspected workflow run [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) and downloaded artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265). GitHub artifact metadata digest and locally computed ZIP SHA-256 agree:

- Artifact: `safetrade-v64-reproducible-audit`
- Created: 2026-12-07 16:11:10 UTC
- Workflow head: `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`
- ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`
- ZIP contains 8 files: four adjusted OHLC CSVs, audit.json, indicator-comparison.csv, equity-curves.csv and trade-by-trade-ledger.csv.
- Source declaration: Yahoo Finance via yfinance, `auto_adjust=True`, daily interval, actions enabled. Adjusted/unadjusted transformations from this vendor are not independent feeds.
- Download/retrieval performed 2026-12-22 06:31 UTC; original source download timestamp recorded only to the extent present in the audit metadata (generated 2026-12-07 16:11:09 UTC). No separate provider response timestamp or revision ID is present.

### SHA-256 and actual CSV row counts

| File | CSV data rows | SHA-256 |
|---|---:|---|
| VUSA_L-adjusted-ohlc.csv | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| VUAG_L-adjusted-ohlc.csv | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| MSFT-adjusted-ohlc.csv | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| AAPL-adjusted-ohlc.csv | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| audit.json | — | `298016135031bcb5ee1d63488339eef1d39937fec5cd844b7d5267623f150e5c` |
| indicator-comparison.csv | — | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| trade-by-trade-ledger.csv | — | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |
| equity-curves.csv | — | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |

### Row-level validation findings

Independent recomputation from the four CSV files confirms:

| Instrument | Finite OHLC range inversions | Zero volume | Volume <= 1 | Duplicate dates |
|---|---:|---:|---:|---:|
| VUSA.L | 36 | 0 | 0 | 0 |
| VUAG.L | 161 | 45 | 46 | 0 |
| MSFT | 0 | 0 | 0 | 0 |
| AAPL | 0 | 0 | 0 | 0 |

No non-finite OHLC rows were found in these CSVs. VUSA.L and VUAG.L range inversions are genuine row-level observations in this vendor-adjusted file; their cause cannot be attributed conclusively to corporate actions versus vendor adjustment methodology without independent raw/unadjusted source data and corporate-action reconciliation. They remain unresolved and are not repaired or removed. VUAG.L zero/low volume is separately flagged; volume observations do not independently establish OHLC validity.

### Material audit-evidence inconsistency

The artifact's `audit.json` reports source_rows of 2,524 (VUSA.L), 1,912 (VUAG.L), 2,513 (MSFT) and 2,513 (AAPL), while the delivered CSVs contain 2,523, 1,911, 2,512 and 2,512 data rows respectively. The audit JSON also reports zero excluded incomplete/invalid rows. Thus each source_rows count exceeds the corresponding delivered CSV by one, without a row-level exclusion record explaining the difference. This is an evidence/provenance gap and must be corrected in the reproducible audit before acceptance.

The audit JSON reports full/train/OOS aggregate trade metrics and indicator comparisons, but it does not by itself prove direct production execution-date/fee-component reconciliation or canonical independent formula correctness. It explicitly records RSI zero-loss NaN behaviour and the independent implementation's formula choice; production ATR is rolling SMA of true range, which differs from Wilder smoothing. These differences and missing warm-up values need explicit edge-case fixtures (all gains, all losses, flat series, zero denominators and gaps) with test logs before the indicators can be accepted.

### Calendar reconciliation

The artifact does not include a dated authoritative XLON/XNAS expected-session calendar, nor a row-level missing-session reconciliation. Candidate XLON dates already flagged for follow-up are 2025-10-24 and 2026-03-06; 2026-12-17 was also previously recorded as a source-snapshot discrepancy. These remain unresolved candidates, not independently proven exchange-session omissions. No interpolation or synthetic bars are permitted.

## Current branch and CI

- Research branch: `v64-reproducible-market-audit`.
- Branch currently observed before this correction report: `8d2a5dcdda22d9430d570fc785ebcb59f54165ad`.
- The latest V64 completed workflow in the branch run listing is [50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), head `912ae47f9558d5a0e131975b78f92a53d0fee7fc` (full SHA: `912ae47f9558d5a0e131975b78f92a53d0fee7fc`), completed success on 2026-12-18. Its single reproducible-audit job and all listed steps completed successfully, including independent V64 reference/FX regressions, corrected historical audit and artifact upload.
- That successful run is not evidence for the later documentation HEAD, and is not a fresh CI run for the branch HEAD observed in this check. No test count is inferred from the step summary.
- The branch is reported unprotected by GitHub (`protected=false`).

## Instrument status and trade gate

| Instrument | Dataset status | Specific blocker |
|---|---|---|
| VUSA.L | DATA REJECTED | 36 range inversions; no independent feed; no complete expected-session reconciliation |
| VUAG.L | DATA REJECTED | 161 range inversions; 45 zero-volume and 46 volume<=1 rows; no independent feed/calendar reconciliation |
| MSFT | DATA REJECTED | Independent full-history acceptance and exact US-close USD/GBP FX timestamps absent |
| AAPL | DATA REJECTED | Independent full-history acceptance and exact US-close USD/GBP FX timestamps absent |

The OOS periods and metrics in the artifact are historical outputs from the single Yahoo-derived source and are not promoted as accepted performance evidence. The full three-period OOS / 0.10%, 0.25%, 0.50% per-side cost / spread-slippage / matched buy-and-hold suite is not rerun because source acceptance is blocked. No profitability claim is made.

## PR #7 and cross-platform evidence

PR #7 remains open, draft, unmerged and undeployed: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7. Head remains `6c9046111b04f31a73f001e560f01effb2c40e00`. Historical push and pull_request matrix jobs completed successfully on 2026-12-07/08: Ubuntu, Windows and macOS each show completed success. This is historical evidence, not a fresh current-head run. AWS backup/restore remains design-only; AWS resources and real restore are not configured or verified. Main branch-protection endpoint returned 403 (integration lacks access); no repository settings were changed. Dependency/code-scanning alert status remains unverified.

## Remaining blockers

1. Obtain independent lawful full-history daily OHLC for VUSA.L and VUAG.L; resolve every disputed row and explain zero/low volume with source evidence.
2. Obtain independent full-history MSFT/AAPL source data and exact timestamped USD/GBP quotes aligned to eligible US session closes.
3. Add source download timestamps, row counts, hashes, excluded-row records and authoritative expected-session calendars to the generated audit manifest; resolve the one-row count mismatch for all four files.
4. Validate EMA/RSI/ATR/ADX against independent formulas and explicit edge fixtures; document ATR SMA vs Wilder and RSI zero-loss NaN.
5. Reconcile custom ledger, `bot._simulate_backtest` and `bot.run_backtest` trade-by-trade including execution dates and fee components.
6. Complete isolated PaperBroker/state-store recovery and dashboard consistency tests with inspected logs.
7. Obtain approved read-only Streamlit paper-account export; production `paper_state.json` remains untouched and unaccessed.
8. Complete AWS signer/trusted-key and adversarial isolated restore verification; real AWS remains unavailable.
9. Obtain fresh CI for the current V64 and PR #7 heads and authorized security-alert visibility.

Approved risk limits remain unchanged: 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction and 5% maximum drawdown.

**Final status: NO-GO / NO TRADE.** No instrument is READY FOR USER REVIEW. No order was proposed or submitted.
