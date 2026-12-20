# SAFETRADE monitor — 2026-12-20 00:39 UTC

## Decision

**NO-GO / NO TRADE.** This was a discrete verification check. No order, broker action, deployment, production configuration change, or access to the protected Streamlit Community Cloud `paper_state.json` occurred. No AWS resources were configured or tested. V24 remains rejected.

## Current branch and V64 CI

- Research branch: `v64-reproducible-market-audit`
- Branch HEAD at check: `4bfcbf102b22eac6572baaf75c87a0bff7a4570f`
- HEAD commit: `docs(research): record V64 artifact evidence review and blockers`, 2026-12-19 21:33:56 UTC.
- The HEAD is a report-only commit. GitHub's commit workflow-run query for this exact HEAD and `push` event returned no runs. Do not claim a fresh V64 CI pass for this head.
- Last V64 success documented on the branch remains workflow [50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), commit `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`, 2026-12-18 08:33 UTC. It is historical evidence, not current-head CI.
- Original requested workflow [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) remains a successful 2026-12-07 run on `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`; its artifact was independently found to omit unadjusted files and exception/session evidence, and its own audit metadata did not reconcile with invalid rows in the delivered OHLC files.

The existing V64 independent review remains controlling: VUSA.L has 36 OHLC range violations; VUAG.L has 161, plus 45 zero-volume rows and one volume-one row. The three missing XLON sessions are 2025-10-24, 2026-03-06 and 2026-12-17. No row was repaired or silently discarded. Shared adjusted/unadjusted Yahoo anomalies do not establish corporate actions as the cause. Exact production per-trade execution-date and fee-component reconciliation remains unavailable. Frozen OOS starts remain VUSA.L 2023-12-12, VUAG.L 2024-09-04, MSFT 2023-12-08 and AAPL 2023-12-08. No new backtest was run because independent data gates remain open.

## Independent data-source search

No qualifying full-history four-instrument dataset was retrieved.

- **HF Market Data:** the provider's public repository states the former `hfmarketdata.io` application was removed from its hosting cluster on 2026-09-04 and the node copy deleted. Treat this endpoint as unavailable, not a functioning download source: https://git.spboucher.ai/hfmarketdata
- **Market History:** its documented no-key daily download is limited to the last two years for US stocks; other datasets serve only the newest 100 daily bars without a key. This may be a partial AAPL/MSFT cross-check, but it does not supply the required full frozen-history dataset and cannot resolve the full OOS audit: https://getmarkethistory.com/docs/guides/download-historical-price-data/
- **Pubmarks datasets:** it publishes AAPL/MSFT history, but its own provenance policy says price years are published only when bit-for-bit reproducible from an unrestricted source (Yahoo or a legacy reference database), with vendor attribution removed. It is therefore not established as independent from the existing Yahoo dataset and is not accepted as an independent provider: https://github.com/Pubmarks/Datasets
- **London ETF history:** LSEG historical EOD products are authoritative candidates but paid; EODData requires registration and offers historical data for purchase. Neither meets the no-purchase/no-new-account constraints: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products and https://www.eoddata.com/download.aspx?e=LSE
- **FX:** FXCM publishes timestamped tick files for GBPUSD and other pairs, UTC, from January 2019 through 2023, under a personal-use EULA. This does not cover the 2024–2026 portion of the required window and does not by itself provide USD/GBP (inverse bid/ask handling would also need explicit validation): https://github.com/fxcm/MarketData/blob/master/TickData/README.md. No exact-close FX file was retrieved or accepted in this check.

No provider files were downloaded, so no new raw-file hashes, row counts or adjustment-basis claims are made. No transformation of Yahoo data is counted as an independent source.

## PR #7 and state-store CI

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open and draft, unmerged and undeployed. Current inspected head: `6c9046111b04f31a73f001e560f01effb2c40e00`.

The latest workflow runs found for that head are completed successes from 2026-12-07:
- Revisioned JSON state-store matrix: [47923539109](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539109). Ubuntu, Windows and macOS all completed successfully. Each job log shows 26 revisioned-store tests, 23 signed-manifest/S3 tests and 9 dashboard/PaperBroker integration tests plus 4 subtests.
- PR persistence/backup: [47923539068](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539068). Completed successfully; logs show 26 revisioned-store tests, 2 state-persistence tests, 14 S3 backup tests, 9 signed-manifest tests and 9 dashboard/PaperBroker tests.
- S3 integration: [47923539230](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539230). Completed successfully; pip-audit, compilation and full pytest steps completed.

These are real completed logs, but they are historical; no fresh PR #7 run was observed on the current check. AWS signer/KMS custody, IAM/bucket policy, encryption, versioning, Object Lock, lifecycle, TLS enforcement and genuine restore remain unconfigured/unverified. Mock-key tests are not AWS deployment evidence.

## Repository security and protected state

- V64 branch protection is disabled per the latest recorded branch metadata.
- The connected GitHub integration's main-branch protection read returned HTTP 403 (resource not accessible); this run cannot freshly confirm main protection. No settings were changed.
- Dependency/security scanning endpoints were not accessible through the available read connection; current alert status is unverified.
- No AWS account/credentials or production paper-account access was used.
- Approved risk settings remain 0.5% risk/trade, 1% daily loss limit, 20% max position fraction and 5% max drawdown.

## Outstanding blockers

1. Independent, full-history lawful daily OHLC for VUSA.L and VUAG.L.
2. Independent AAPL/MSFT history covering the full required frozen research period, with raw files and verified adjustment basis.
3. Venue-backed row-level resolution of all 36 VUSA.L and 161 VUAG.L OHLC violations, low/zero volume observations and missing XLON sessions.
4. Exact timezone-aware USD/GBP observations aligned to each eligible US close timestamp, plus proven GBP/GBp/GBX/GBXP scale metadata.
5. Production per-trade execution-date and individual fee-component reconciliation.
6. Fresh V64 CI evidence for a current code-bearing head; the current branch HEAD has no V64 run.
7. Fresh PR #7/state-store CI evidence; latest inspected runs are 2026-12-07.
8. Approved read-only Streamlit paper-account export remains outstanding; protected `paper_state.json` was not accessed.
9. Main-branch protection and current dependency/security scan status remain unverified through this integration.

**Trade gate:** all four instruments remain DATA REJECTED for signal use. No synchronized FX/ledger/account-state gate combination is complete. No strategy backtest was rerun and no profitability claim is made.
