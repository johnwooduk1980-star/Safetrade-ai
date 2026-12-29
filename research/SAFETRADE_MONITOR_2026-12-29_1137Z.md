# SAFETRADE discrete verification report — 2026-12-29 11:37 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** One discrete monitoring check. No signals enabled or orders submitted. No broker/Trading 212 access, Streamlit account export, protected paper_state.json access, AWS account access, deployment, production change, merge, or main-branch setting change.

Approved limits remain risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%. V24 remains rejected.

## V64 branch and audit evidence

- Branch: `v64-reproducible-market-audit`
- Branch head confirmed through GitHub API: `5a80c0624d43182925ddc4fc80262f950cd4dfb4`
- Branch protection metadata: `protected=false`.
- Latest branch report inspected: `research/SAFETRADE_MONITOR_2026-12-29_0934Z.md`, blob SHA `c25859567cb4c142fe1ea8748cccce9f9990ab09`.
- The earlier V64 source workflow remains successful run 47863153265, artifact 16079447798. Artifact's recorded SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.

No new V64 source audit or market-data workflow was triggered by the documentation-only report commits. No new full backtest or ledger reconciliation is claimed.

The prior artifact counts remain the accepted inventory for that specific Yahoo/yfinance adjusted dataset: VUSA.L 36 OHLC range exceptions; VUAG.L 161 OHLC range exceptions and 45 zero-volume observations. The prior report also lists two candidate missing XLON sessions (2025-10-24 and 2026-03-06), plus two later candidate dates (2026-12-18 and 2026-12-21) that still require instrument-level reconciliation. No rows were corrected, interpolated, or dropped. Exact anomaly causes are not yet established.

## Fresh source lookup: GBP/USD

Dukascopy's GBP/USD instrument page documents:
- Instrument `gbpusd`; tick history starts 2003-05-04.
- Tick records contain both bid and ask and millisecond UTC timestamps.
- Tick timestamps are suitable for investigating quotes around the exact XNAS close, unlike daily FX bars or hourly bar-start timestamps.
- Large downloads are batched by hour; documentation recommends throttling, caching and retries.

Sources:
- https://www.dukascopy-node.app/instrument/gbpusd
- https://www.dukascopy-node.app/downloading-tick-data
- https://www.dukascopy-node.app/output-formats

This is a promising provider route, **not yet accepted FX evidence**. No raw GBP/USD tick file was downloaded, hashed, or aligned to any XNAS close in this run. A retrieval plus licensing and quote-side review remains necessary. No USD signal may use this candidate data until timestamp, staleness and conversion-side checks pass.

No complete independent daily OHLC file was retrieved for any of VUSA.L, VUAG.L, MSFT or AAPL in this run. All four datasets remain DATA REJECTED for the full audit gate.

## PR #7 — current head and CI

GitHub confirms PR #7:
- Open and draft; no merge.
- Head branch: `safetrade-s3-backup-recovery`.
- Head SHA: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.
- Last PR metadata update: 2026-12-24T13:55:52Z.

Latest known push and pull_request workflows for this head:
- S3 backup integration run 51599282749 (push): success.
- S3 backup integration run 51599289469 (pull_request): success.
- SAFETRADE PR run 51599289520 (pull_request): success.
- Revisioned-store/backup-auth run 51599289455 (pull_request): startup_failure; no job rows available for inspection.
- Revisioned-store/backup-auth run 51599282649 (push): run attempt 25. macOS job `162461732382` is queued; Ubuntu job `162461735634` and Windows job `162461818989` report success, but their completed timestamps/logs are from 2026-12-24 and are not fresh execution evidence for 2026-12-29.

Actual fetched logs from PR #7 successful jobs:
- S3 integration job `159483758485`: OSV reported no known vulnerabilities; 2 targeted Pillow CVE tests passed; full suite 64 passed plus 4 subtests.
- PR persistence job `159483759036`: signed-manifest suite 9 passed; dashboard/PaperBroker integration suite 9 passed, including duplicate-candle idempotency, overnight gap stop fill, intraday stop fill, prior-close strategy exit precedence, same-session entry/stop ledger reconciliation, cash/fees and invalid OHLC rejection. S3 adapter tests 14 passed in same job.
These logs are dated 2026-12-24. They do not establish a fresh 2026-12-29 test pass.

A retry of the cancelled macOS job was accepted at 2026-12-29T11:38:51Z; the latest job listing still shows macOS queued. No macOS pass is claimed.

## Repository protection and security visibility

- GitHub branch metadata reports main `protected=false` and V64 branch `protected=false`.
- Direct main branch-protection endpoint returned HTTP 403 (integration lacks permission to read the detailed protection resource). The branch metadata's protected=false is the available evidence; no setting was changed.
- Dependabot and code-scanning alert endpoints were not available through the connected GitHub fetch interface. Alert inventory remains unverified.
- PR #7 body explicitly says AWS bucket policy, versioning, encryption, IAM, lifecycle retention, automated schedule and real restore are not configured. AWS remains design-only; no AWS resources are claimed configured or verified.

## Paper account and trading

The hosted Streamlit paper-account export remains outstanding. Protected `paper_state.json` was not accessed. No balance, positions, trade history or runtime risk settings are newly asserted. No read/write, reset or deployment performed.

## Stop-loss / PaperBroker work

PR #7's 2026-12-24 logs include 9 dashboard/PaperBroker integration tests. They explicitly cover:
- Active risk lock without ledger mutation.
- Dashboard buy cash and position cost reconciliation.
- Duplicate dashboard candle idempotency.
- Intraday stop at stop price.
- Overnight gap through stop at session open.
- Prior-close strategy exit precedence.
- Same-session entry then stop ledger reconciliation.
- Strategy exit cash, fees and trade history.
- Invalid OHLC rejection before mutation.

This is useful historical PR-head evidence only. No fresh synthetic diagnostic run or full isolated transaction-recovery suite was executed in this check.

## Instrument-by-instrument status

| Instrument | Status | Blockers |
|---|---|---|
| VUSA.L | DATA REJECTED | Independent OHLC; 36 source-artifact OHLC exceptions; row-level causes; missing sessions; GBP/GBp evidence |
| VUAG.L | DATA REJECTED | Independent OHLC; 161 source-artifact OHLC exceptions; 45 zero-volume rows; row-level causes; missing sessions; currency scale |
| MSFT | DATA REJECTED | Independent full-history OHLC file and hash; synchronized timestamped USD/GBP FX |
| AAPL | DATA REJECTED | Independent full-history OHLC file and hash; synchronized timestamped USD/GBP FX |

No indicator/backtest/three-fold OOS/multi-cost/buy-and-hold audit was rerun because input data and FX acceptance gates remain closed. Production execution dates, fees and detailed ledger parity remain unresolved. No profitability claim is made.

**Final: NO-GO / NO TRADE.** Do not enable signals or submit any demo order. The current queued macOS job and missing independent market/FX files are explicit blockers.
