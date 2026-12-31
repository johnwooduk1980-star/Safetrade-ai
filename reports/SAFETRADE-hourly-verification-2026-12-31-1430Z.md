# SAFETRADE hourly verification — 2026-12-31 14:30 UTC

## Decision

**DATA REJECTED / NO-GO / NO TRADE** for VUSA.L, VUAG.L, MSFT and AAPL. This is one discrete verification check, not continuous execution. No order, broker integration, production deployment, merge, protected paper-state access, AWS account access or repository protection change occurred.

## Current repository and V64 evidence

- V64 research branch: `v64-reproducible-market-audit`.
- Branch head at the start of this check: `35fea35ecc341df9c9450d446b57962bb5524200` (the previous report commit).
- No push workflow run was returned for that V64 commit; no current V64 audit/indicator CI pass is evidenced.
- Prior V64 artifact remains `16079447798`, from workflow `47863153265`, source head `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`, artifact digest `sha256:8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`. This is a historical artifact, not evidence for current branch code.

The existing audit report records:
- VUSA.L: 2,523 rows; 36 OHLC range anomalies; 2 expected sessions absent.
- VUAG.L: 1,911 rows; 161 OHLC range anomalies; 45 zero-volume rows and 94 rows at or below 1,000 volume; 2 expected sessions absent.
- MSFT and AAPL: 2,512 rows each in the historical artifact, but that dataset ends 2026-12-04 and is not current.
- The two XLON sessions under investigation are 2025-10-24 and 2026-03-06.

A fresh calendar cross-check found both dates listed as LSE open sessions by MarketCalendars (24 Oct 2025 and 6 Mar 2026). LSE's official business-days page says it generally operates each weekday except specified public/bank holidays. This supports retaining both as missing expected-session exceptions; it does not explain why the provider rows are absent. No claim is made that the individual ETF traded on those dates without checking instrument-level official records.

Official LSE historical products describe source-origin, unnormalised market data and one-off history downloads / subscriptions. No purchase or account was made. The two missing sessions and 197 OHLC exceptions remain unresolved; no row was repaired or discarded.

## Independent data retrieval attempt

Market History documents free, no-key US daily OHLCV requests covering the latest two years for AAPL/MSFT. This does not meet the complete historical requirement, but could provide a recent independent cross-check. On this run, direct retrieval attempts for both AAPL and MSFT endpoints returned inaccessible/internal errors. No CSV bytes were received, so no new retrieval timestamp, row count or SHA-256 is claimed. No credentials, account, trial or subscription were created or requested.

The Market History US dataset documentation describes US consolidated-tape coverage and adjustment options. It does not resolve the XLON ETFs. LSE historical access remains a separate source-access blocker.

## PR #7 and CI

PR #7 remains open, draft, unmerged, at head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

- Push state-store run [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): completed success. Ubuntu, Windows and macOS jobs each completed successfully; all listed steps succeeded.
- PR state-store run [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455): completed with `startup_failure`; job endpoint returned no jobs. This remains unresolved.
- PR regression run [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed success.
- Push S3 integration [51599282749](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282749): completed success; all listed steps succeeded, including OSV scan, Pillow regression, compile and full test suite.
- PR S3 integration [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed success; all listed steps succeeded.

The successful PR #7 tests use mocked/isolated resources. They do not verify AWS configuration or a real cloud restore. The PR itself explicitly states that bucket policy, versioning, encryption, IAM, retention, automated schedule and real restore are not configured.

## Repository controls and security

- Main branch metadata reports `protected=false`.
- V64 branch metadata reports `protected=false`.
- No branch-protection settings were changed. The separate branch-protection API endpoint returned 403 for this connection, so the branch metadata is the available evidence.
- OSV scan step completed successfully in both S3 integration workflows. No full current Dependabot/code-scanning alert inventory was available; do not interpret this as proof that no alerts exist.
- AWS remains design/research only. No credentials or AWS resources were accessed or verified.

## Remaining gates

1. Independent full-history OHLC for all four instruments.
2. Row-level adjudication of all 36 VUSA.L and 161 VUAG.L anomalies, plus VUAG.L volume exceptions.
3. Official instrument-level evidence for the two absent XLON sessions.
4. Currency metadata and GBp/GBX scaling verification.
5. Timestamp-exact USD/GBP observations at eligible XNAS closes.
6. Independently implemented indicator edge-case CI on current V64 branch.
7. Three-way trade-ledger reconciliation (custom ledger, `bot._simulate_backtest`, `bot.run_backtest`) including dates, fees, equity and drawdown.
8. Approved read-only hosted paper-account export; protected `paper_state.json` remains untouched.
9. PR #7 startup-failure diagnosis and resolution, without merge/deployment.

The complete OOS/cost/benchmark audit must remain blocked until accepted independent data and synchronized FX are available. No profitability claim is made. V24 remains rejected. Approved risk settings remain 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction and 5% maximum drawdown.
