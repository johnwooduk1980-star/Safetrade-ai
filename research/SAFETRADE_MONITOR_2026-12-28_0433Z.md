# SAFETRADE discrete verification report — 2026-12-28 04:33 UTC

## Scope and safety
One discrete monitor check. Research and paper-only. No production configuration, live `paper_state.json`, broker credentials, Trading 212 account, AWS resources, orders, deployment, or merge were accessed or changed. Approved risk limits remain 0.5% per trade, 1% daily loss, 20% maximum position fraction, and 5% maximum drawdown.

## V64 branch state
- Branch: `v64-reproducible-market-audit`
- Head at start of this check: `649c8b23a67c142284a512383cd5669ec72b2bcf`
- Branch protection: GitHub branch API reports `protected=false`.
- Main head: `219caa5e9069c35b9859e1791365a66f7bd71057`; main protection also reports `protected=false`.
- Previous source artifact remains workflow `47863153265`, artifact `16079447798`, original audit commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`.

No new market-data audit was run because the necessary independently complete inputs were not obtained. Prior anomaly findings remain open: 36 VUSA.L and 161 VUAG.L OHLC range exceptions; 45 VUAG.L zero-volume observations; candidate missing XLON dates 2025-10-24 and 2026-03-06. Do not classify these as vendor behaviour or corporate-action effects without row-level source evidence. Do not silently repair/drop them.

## New public-source research
- Morningstar XLON VUAG historical page exposed daily OHLCV rows through 2026-12-24. The 2026-12-24 row: O 112.20, H 112.38, L 112.14, C 112.22, volume 171,514. This is a partial page view, not a downloaded full-history file; it has no raw-file hash and cannot close the full-history requirement.
- Investors Chronicle's VUAG:LSE:GBP page independently shows the same 2026-12-24 OHLC and volume 171,514. Some other daily volume observations differ between public page extracts (for example 2026-12-22), so row-level reconciliation remains required.
- Morningstar's XLON VUSA page exposes a partial daily history, latest extract through 2026-12-10; insufficient for the complete VUSA.L series.
- Market History documentation says US daily bars for the last two years can be requested without an account or key, and raw bars are stored as-traded with explicit split/all adjustment options. Direct API retrieval attempts for AAPL and MSFT via the current web retrieval channel failed as inaccessible. No data files or hashes were obtained; retry through an approved downloadable route on a later check.
- FRED DEXUSUK remains unsuitable for same-close FX: it is a daily New York noon buying rate, not a timestamp-aligned US market-close quote.
- No subscriptions, accounts, trials, API keys, or credentials were obtained.

## CI and PR #7
PR #7:
- URL: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7
- State: open, draft, unmerged.
- Head: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

Inspected GitHub workflow metadata and job records:
- PR workflow 51599289520: completed success; job `pr7-persistence-backup` completed success. Its log confirms 9 dashboard/PaperBroker integration tests passed; test cases include duplicate-candle idempotency, overnight gap stop execution, strategy-exit precedence, invalid OHLC rejection, same-session entry/stop and cash/fee/trade-history reconciliation.
- S3 integration workflow 51599289469: completed success. Actual log confirms OSV reported no known vulnerabilities, Pillow regression 2 passed, and full suite 64 passed plus 4 subtests.
- Revisioned state-store workflow 51599289455: startup_failure at workflow level; its jobs endpoint showed Ubuntu success, Windows success, macOS cancelled. Ubuntu and Windows job steps include multiprocessing/crash tests, genuine ECDSA/isolated restore adversarial tests, dashboard/PaperBroker accounting reconciliation and compile checks. macOS is not passed.
- A retry of cancelled macOS job ID 161452519001 was accepted by GitHub. The subsequent workflow query still returned the prior workflow metadata; no completed retry logs are available yet. Treat macOS as pending/unverified.
- Push runs 51599282749 (S3 integration) succeeded; 51599282649 (state-store matrix) had cancelled macOS with Ubuntu and Windows successful.

The actual PR job log confirms 9 integration tests; actual S3 job log confirms 64 pytest tests plus 4 subtests and 2 Pillow tests. Do not infer additional test counts from prior summaries.

## Still blocked / DATA REJECTED
- VUSA.L and VUAG.L: full independent historical daily OHLC and all disputed-row resolutions outstanding.
- MSFT and AAPL: independent two-year public source documented, but direct retrieval failed this check; no files/hashes.
- USD/GBP: no same-market-close timestamped FX feed.
- Currency scale and adjustment basis: cannot certify for the full four-instrument data set.
- EMA/RSI/ATR/ADX independent reference fixtures and production ATR SMA versus Wilder / RSI zero-loss NaN review: not newly executed this check.
- Custom ledger versus `bot._simulate_backtest` and `bot.run_backtest` execution-date, fee, equity and drawdown reconciliation: outstanding.
- Three OOS segments, cost scenarios, slippage and matched buy-and-hold comparison: not run because input-data gates fail.
- Streamlit Community Cloud read-only paper-account export: outstanding and not attempted.
- AWS bucket/IAM/KMS/versioning/object-lock/restore: design-only; no AWS account access.
- Main and V64 branch protections disabled. No settings changed. GitHub branch API confirms this explicitly.
- Dependabot/code-scanning alert inventory not exposed by the current available GitHub connector actions; only the completed OSV scan above is evidenced.

## Decision
Overall: **NO-GO / NO TRADE**. No instrument is eligible for a trade-readiness alert. No signals or orders were generated. Preserve all raw observations and unresolved exceptions.
