# SAFETRADE hourly verification — 2026-12-30 07:33 UTC

## Decision

**NO-GO / NO TRADE.** This was one discrete verification pass. No orders, broker requests, production deployment, merge, AWS access, or protected paper-state read/write occurred.

## Fresh independent-source investigation

The Pubmarks public dataset README now confirms that its published AAPL and MSFT CSV links are served through GitHub Pages and that the build chain invokes a `pubmarks/macrotrends` binary. It lists AAPL and MSFT OHLCV histories from 1980 and 1986 respectively. This clarifies the data-production chain, but does not establish the underlying original market-data vendor, adjustment basis, raw timestamps, licensing, or independent provenance. Direct CSV URL retrievals for AAPL and MSFT returned inaccessible/internal errors in this pass. No bytes, row counts, retrieval timestamps or SHA-256 hashes were obtained. Treat both as candidates only, not accepted datasets.

Exact public dataset URLs:
- https://pubmarks.github.io/datasets/stocks/AAPL/ohlcv.csv
- https://pubmarks.github.io/datasets/stocks/MSFT/ohlcv.csv

The same URL pattern for VUSA.L and VUAG.L is not evidenced by Pubmarks' published ticker list and must not be assumed. Pubmarks therefore does not resolve the London ETF data requirement. Its README also documents a Macrotrends-derived build chain; transformations of that source are not independent provider corroboration.

The public FX provider page reviewed advertises historical minute/tick FX but does not expose a free retrievable timestamped series in this pass. The Bank of England's published dealer observations are late-afternoon reference values made available the following morning, not verified executable/market-close observations at the exact XNAS close. No FX value was accepted.

## V64 market audit

The branch `v64-reproducible-market-audit` remains blocked on the existing data and audit findings:
- VUSA.L: 36 disputed OHLC range observations.
- VUAG.L: 161 disputed OHLC range observations; 45 zero-volume and 46 volume-at-or-below-one observations.
- Candidate missing XLON sessions: 2025-10-24 and 2026-03-06.
- Manifest/CSV row-count and excluded-row accounting discrepancy remains unresolved.
- No independently reconciled four-instrument full-history dataset, exact-close FX, independent indicator edge-case oracle, or full execution-ledger parity result is available.

The original workflow 47863153265 / artifact 16079447798 remain baseline evidence only. The 06:38 report commit 5ed539d136ebf3a71218a76fdf647b2862195230 has no returned push workflow runs or combined status entries. No V64 CI pass is claimed. No backtest/OOS/cost/benchmark rerun is justified.

## PR #7 and CI

PR #7 remains open and draft; its head SHA recorded in the 06:38 report is a71b1075aaccad6b39153c539b4cac4cbb25b1aa.

Fresh connected GitHub checks:
- Push run 51599282649: macOS, Windows and Ubuntu jobs completed successfully. Each job's actual step records show 26 revisioned-store tests, 23 signed-manifest/S3 tests, and 9 dashboard/PaperBroker integration tests with 4 subtests. The macOS log was inspected in this pass and confirms 26/23/9 and 4 subtests.
- PR run 51599289520: one completed successful persistence job. Its log confirms 26 state-store tests, 2 persistence tests, 14 S3 tests, 9 signed-manifest tests and 9 dashboard/PaperBroker integration tests with 4 subtests.
- PR run 51599289455: startup_failure with no jobs; no pass inferred.
- Push run 51599282749: prior verified successful full suite and OSV dependency scan; 64 passed and 4 subtests passed.

These results apply only to those recorded commits/runs. They do not certify the V64 research branch or configure AWS resources.

## PaperBroker / stops / security

The latest inspected PR #7 logs cover crash/restart and uncertain revision commits, duplicate-candle idempotency, gap-through-stop at open, intraday stop fill, prior-close exit precedence, invalid OHLC rejection, same-session entry/stop, and dashboard cash/fee/trade-history reconciliation. Deeper PaperBroker recovery and the complete production historical execution ledger remain outstanding.

AWS remains design-only: no bucket, versioning, encryption, Object Lock, IAM/KMS, retention, or real restore has been configured or verified. Branch-protection/code-scanning configuration could not be independently read in this pass; do not alter repository settings without approval. The protected Streamlit export remains outstanding; do not access `paper_state.json`. Approved risk settings remain 0.5% per trade, 1% daily loss, 20% maximum position, and 5% maximum drawdown. V24 remains rejected.

## Gate

**NO TRADE** for VUSA.L, VUAG.L, MSFT and AAPL. Required independent OHLC/session reconciliation, exact timestamp FX, indicator validation, ledger/fee/execution-date parity, full OOS/cost/benchmark audit, deeper PaperBroker evidence, and approved read-only paper-account state are not all evidenced. No profitability claim or readiness alert is justified.
