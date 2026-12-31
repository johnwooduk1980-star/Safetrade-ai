# SAFETRADE hourly verification — 2026-12-31 20:33 UTC

## Disposition

**DATA REJECTED / NO-GO / NO TRADE.** This is one discrete check. No order, broker session, protected production paper-state file, AWS account, deployment, production configuration or repository protection setting was accessed or changed.

## New independent public-source check

Stock Analysis identifies S&P Global Market Intelligence as its historical-price data provider and says its daily history is adjusted for stock splits. This is a provider distinct from Yahoo Finance, but the pages surfaced here are not a full-history raw download and do not provide source bytes suitable for SHA-256 verification.

- VUSA (LSE, GBP): https://stockanalysis.com/quote/lon/VUSA/history/
- VUAG (LSE, GBP): https://stockanalysis.com/quote/lon/VUAG/history/
- MSFT (NASDAQ, USD): https://stockanalysis.com/stocks/msft/history/
- AAPL (NASDAQ, USD): https://stockanalysis.com/stocks/aapl/history/

Last fully completed common session available in the current pages is 2026-12-30:
- VUSA: close 109.58 GBP.
- VUAG: close 112.22 GBP.
- MSFT: close 462.17 USD.
- AAPL: close 339.98 USD.

These are public-page spot observations only, not accepted OHLC datasets. The Stock Analysis historical views are limited to a six-month display (50 rows per page), insufficient to establish the required complete frozen V64 history.

The 2026-12-31 page snapshots are not accepted as completed candles: VUSA history page shows a 10:28 GMT snapshot; VUAG history page shows an 08:00 GMT snapshot with missing volume; another VUAG quote page shows a later 12:35 GMT quote. These inconsistent intraday snapshots do not provide a coherent final daily OHLCV record. The US market was still in its regular session at the time of this check (15:33 EST); 31 December US bars are incomplete.

Provider pages and public exchange schedule references:
- https://stockanalysis.com/quote/lon/VUSA/history/
- https://stockanalysis.com/quote/lon/VUAG/history/
- https://stockanalysis.com/stocks/msft/history/
- https://stockanalysis.com/stocks/aapl/history/
- https://www.londonstockexchange.com/en/resources/markets-products/business-days
- https://marketcalendars.com/markets/lse/2026-03-06
- https://marketcalendars.com/markets/lse?year=2025

No raw S&P Global download was obtained, so no raw-file SHA-256, exact retrieval timestamp, full row count or complete adjustment manifest is claimed. GBP is shown for the LSE traded lines and USD for MSFT/AAPL, but no currency scaling was applied to these spot checks.

## Historical audit and V64 CI

- Branch: `v64-reproducible-market-audit`
- Current branch head at check: `12e59296370d890c7401e567d2ee857daa473fff` (monitor documentation commit).
- Latest completed V64 workflow found: [51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`, completed 2026-12-24.
- Job `159267378918` passed; actual log confirms 25 V64 reference tests passed, compilation/audit generation completed, artifact `17746058043` uploaded.
- No workflow run was found for the current branch head `12e59296370d890c7401e567d2ee857daa473fff`; therefore the current head has no fresh CI evidence.
- Original requested artifact remains workflow `47863153265`, artifact `16079447798`, commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`, archive SHA-256 `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.

The latest V64 job log documents that the production API does not expose per-trade execution dates or a separately itemised fee breakdown. Therefore exact three-way execution-date and fee parity remains unproven. The report's documented production ATR SMA versus Wilder ATR distinction and RSI zero-loss NaN behaviour have reference tests, but they do not resolve the independent-feed or ledger blockers.

The latest evidence review records:
- VUSA.L: 36 finite range inversions plus one non-finite row in the later 2026-12-24 artifact review.
- VUAG.L: 161 finite range inversions plus one non-finite row; 45 zero-volume observations and 46 observations with volume <= 1 in that later review.
- Older 2026-12-07 artifact counts were 36/161 without the later non-finite-row classification.
- The 2025-10-24 and 2026-03-06 dates remain expected-session exceptions in the V64 calendar reconciliation. The 2026-03-06 date is independently shown as a normal LSE session. Neither disputed date has been filled or silently removed.
- 2026-12-18 and 2026-12-21 are disputed source-snapshot omissions, not confirmed missing sessions.

The latest V64 report records a one-split OOS evaluation only, not the required three chronological periods and cost matrix. Full production-ledger reconciliation, exact-close FX and matched-cost buy-and-hold remain blocked. No profitability claim is made.

## PR #7 and CI

- PR: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7
- State: open, draft, unmerged.
- Head: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

Latest visible PR workflows remain dated 2026-12-24:
- Run `51599289520`: completed success; job `159483759036` logs inspected.
- Run `51599289469`: completed success; job `159483758485` logs inspected.
- Run `51599289455`: `startup_failure`; no jobs were created. No later retry is present in the current run list.

Revisioned-store push run `51599282649` completed successfully. Actual Ubuntu, Windows and macOS job logs each show 23 revisioned-store tests passed, 23 signed-manifest/S3 tests passed, and 9 dashboard/PaperBroker tests plus 4 subtests passed. This is isolated CI evidence only.

The PR diff includes unrelated strategy/stop parameter changes in `bot.py` beyond its backup/restore scope. Do not merge; isolate/review those changes on the draft branch before any later approval. No edit or merge was made in this check.

## Security and account boundaries

- AWS remains design/research only. No AWS bucket, IAM, KMS, Object Lock, versioning, encryption policy, signing broker or real restore is configured or verified.
- A fresh branch-protection read is unavailable to the connected integration (HTTP 403); no settings were changed. Previously reported disabled protection is not freshly confirmed.
- A complete current Dependabot/code-scanning alert inventory is unavailable through the connected integration.
- Streamlit hosted paper-account export remains outstanding and requires explicit approval. Protected production `paper_state.json` was not accessed.
- Approved risk settings remain 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction and 5% maximum drawdown.
- V24 remains rejected and untouched.

## Instrument readiness

- VUSA.L: **DATA REJECTED** — full independent history, row-level OHLC anomalies, volume/session reconciliation unresolved.
- VUAG.L: **DATA REJECTED** — same, including zero/low-volume rows and inconsistent intraday public snapshots.
- MSFT: **DATA REJECTED** — complete independent history and exact XNAS-close USD/GBP tick alignment unavailable.
- AAPL: **DATA REJECTED** — complete independent history and exact XNAS-close USD/GBP tick alignment unavailable.

Do not run the full three-window OOS, 0.10%/0.25%/0.50% per-side cost, spread/slippage and matched-cost buy-and-hold audit until all datasets, exceptions, FX timestamps, execution dates, fees and ledger records reconcile.

**Overall: NO-GO / NO TRADE.** No signal was enabled and no order was submitted.
