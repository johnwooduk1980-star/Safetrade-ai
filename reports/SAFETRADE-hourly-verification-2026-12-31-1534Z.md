# SAFETRADE hourly verification — 2026-12-31 15:34 UTC

## Decision

**DATA REJECTED / NO-GO / NO TRADE** for VUSA.L, VUAG.L, MSFT and AAPL. This report records one discrete check. No order, live broker access, protected paper-state access, merge, deployment, AWS access or repository-setting change occurred.

## V64 research branch

- Branch: `v64-reproducible-market-audit`
- Head at check: `f65664c1238da0b0d61816d250a01899a7189482`
- The previous report commit is still the branch head; this run has not executed or modified strategy/backtest code.
- No V64 push workflow is present in the latest 20 repository workflow runs. The newest visible repository runs are scheduled V7/V8/V9 diagnostics on main, dated 2026-12-30, not evidence for the V64 branch.
- Historical audit artifact remains workflow `47863153265`, artifact `16079447798`, original source commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`, digest `sha256:8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`. It is historical evidence only.

The existing row-level counts remain: VUSA.L 36 OHLC anomalies and VUAG.L 161. VUAG.L volume flags remain 45 zero-volume rows and 94 rows at or below 1,000. XLON expected-session exceptions remain 2025-10-24 and 2026-03-06. This run did not obtain source rows or raw files, so no fresh file hashes, timestamps, or adjudications are claimed.

## New independent-source investigation

Market History's current documentation confirms:
- No-key daily US-stock OHLCV is available for a requested date range over the latest two years, one request per address every 30 seconds.
- Its US stock dataset describes consolidated-tape daily bars, with regular-session data and adjustment options.
- The dataset advertises coverage from 2016-01-01, but full-history/bulk access is outside the no-key free route and paid bars/key are required.

Fresh AAPL and MSFT CSV endpoint retrievals were attempted from the documented no-key route during this check. Both returned inaccessible/internal errors in the available retrieval tools. No bytes were retrieved; therefore no row counts, source timestamps or SHA-256 hashes are reported. No key, account, trial or purchase was requested.

Sources:
- https://getmarkethistory.com/docs/guides/download-historical-price-data
- https://getmarkethistory.com/data/stocks/us/
- https://getmarkethistory.com/docs/quickstart

For London ETFs, a fresh FT historical page lookup exposes VUSA:LSE:GBP daily OHLCV but limits display to one year. It is useful as a secondary spot-check lead, not a full-history downloadable source and not an independently hashed dataset:
- https://markets.ft.markitdigital.com/data/etfs/tearsheet/historical?s=VUSA%3ALSE%3AGBP
- LSE official historical products are available as one-off downloads or subscriptions; no purchase or account was made: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products

## PR #7 current state

Fresh GitHub PR lookup confirms:
- PR #7 is open, draft, unmerged.
- Head branch: `safetrade-s3-backup-recovery`
- Head SHA: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`
- Base: `main`

Latest visible PR-branch runs are still dated 2026-12-24:
- Push revisioned-store run 51599282649: completed success.
- PR regression run 51599289520: completed success.
- Push S3 integration run 51599282749: completed success.
- PR S3 integration run 51599289469: completed success.
- PR revisioned-store run 51599289455: completed `startup_failure`; no jobs were created.

No newer PR branch run appeared in the current run listing. The successful workflows are not new evidence for this check and are not proof of real AWS readiness.

**Important scope concern:** PR #7's current diff includes changes to strategy conditions and ATR stop/trailing parameters in `bot.py`, beyond its backup/restore purpose. The PR text also changes strategy description. These are not approved as a strategy retune in this task. Do not merge; isolate/revert those unrelated strategy changes on the draft branch before any later review, preserving approved risk settings. No edit was made in this check.

The PR describes mocked signing and fake S3 tests. AWS bucket policy, encryption, versioning, Object Lock, IAM, KMS/signing broker, retention and real restore remain unconfigured/unverified.

## Repository controls

- Branch metadata previously reported main and V64 as unprotected.
- A fresh branch-protection endpoint read returned HTTP 403 (integration lacks access); no setting was changed.
- Latest repository run list includes scheduled main-branch V7/V8/V9 checks from 2026-12-30; their success does not validate V64.
- The recent PR S3 integration included an OSV step, but a complete current dependency/code-scanning alert inventory was not available.

## Remaining hard blockers

1. Full independent OHLC for all four instruments; no new raw CSV was retrieved.
2. Row-by-row adjudication of 36 VUSA.L and 161 VUAG.L anomalies, VUAG.L low/zero volume flags, and the two expected XLON sessions.
3. Provider-confirmed currency and pence scaling.
4. Timestamp-exact USD/GBP at eligible XNAS close.
5. Independent EMA/RSI/ATR/ADX edge-case fixtures on current V64 code; explicitly verify ATR SMA versus Wilder and RSI zero-loss NaN semantics.
6. Custom ledger vs `bot._simulate_backtest` vs `bot.run_backtest` reconciliation for every instrument and OOS segment.
7. Isolated PaperBroker recovery/risk-lock regression with inspectable current logs.
8. PR #7 startup failure and out-of-scope strategy diff.
9. Approved read-only hosted paper-account export; protected `paper_state.json` remains untouched.
10. Branch-protection and complete dependency/code-scanning status remain unavailable to this integration.

Do not run the full OOS/cost/buy-and-hold audit until all accepted datasets, currency metadata and synchronized FX are present. No profitability claim is made. V24 remains rejected. Approved risk settings remain 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction and 5% maximum drawdown.
