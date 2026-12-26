# SAFETRADE scheduled verification note — 2026-12-26 03:36 UTC

## Decision

**NO-GO / NO TRADE.** Research and isolated CI review only. No broker, Trading 212, Streamlit Community Cloud paper account, production `paper_state.json`, AWS account, credentials, live configuration or real orders were accessed. No strategy parameters or repository protection settings were changed. V24 remains rejected.

## V64 evidence recheck

- Research branch: `v64-reproducible-market-audit`.
- Current branch head at check: `081989a934c6af6815dedc00e56c627e33e4fec5` (this head adds the 2026-12-26 monitor report; the last audited code commit remains `3e0ef3ba10217088a88f9bdef9377e4686edc098`).
- Latest V64 workflow: [51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), completed success on 2026-12-24; Ubuntu job [159267378918](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718/job/159267378918) completed successfully.
- Latest artifact: [17746058043](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718/artifacts/17746058043), ZIP SHA-256 `f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`; 25 members. Audit JSON SHA-256 `ae0debd31589dec147e72f0a41c4dba7ccbade2ef85bf87393dea21931bcec38`.
- The artifact records Yahoo Finance/yfinance only. Adjusted/unadjusted requests are the same provider, not independent feeds. Source CSV hashes are hashes of normalized CSV serialisations; original HTTP response hashes are unavailable.
- Reconfirmed VUSA.L: 37 excluded invalid adjusted OHLC observations (36 material range inversions plus one non-finite observation); VUAG.L: 162 (161 range inversions plus one non-finite). The 45 zero-volume and one volume-one VUAG observations remain flagged. Root cause cannot be attributed to corporate actions or adjustment processing without independent venue data.
- Reconfirmed four missing expected XLON sessions in both ETFs: 2025-10-24, 2026-03-06, 2026-12-18 and 2026-12-21. No interpolation or silent repair.
- Indicator reference suite: 25 tests completed successfully in the V64 job. It covers the documented all-gains RSI NaN, all-loss RSI 0, flat-series RSI/ADX NaN, zero ATR, overnight-gap true range and production SMA ATR versus Wilder ATR distinction.
- Ledger reconciliation: artifact contains 20 instrument/segment rows and matches the reported trade counts, fee-inclusive net P&L ordering, equity curves, ending equity and drawdown for the compared exposed fields. Exact production per-trade execution dates and fee breakdown remain unavailable; therefore execution-date/fee-level production reconciliation is **not complete**.
- Existing frozen OOS starts remain preserved. The audit still has only one frozen OOS period, not three, and lacks the full requested 0.25%/0.50% cost, spread/slippage and matched-cost buy-and-hold suite. Its metrics are diagnostics only, not profitability claims.

## Independent source check

- Market History's official US dataset page states raw consolidated-tape daily data from 2016-01-01, but no-account access is limited to newest 100 daily bars or date ranges within the last two years; full-history access requires a signed-in free account allowance or paid bars. See https://getmarkethistory.com/data/stocks/us and https://getmarkethistory.com/docs/guides/download-historical-price-data. No account, key, trial or purchase was made, and no Market History data file was downloaded in this run. It remains a candidate for a recent US cross-check only, not a lawful no-account full ten-year feed.
- LSEG/London Stock Exchange says its historical data products are source/unnormalised and available by subscription or one-off history through its Data Shop. See https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products and https://marketdata.londonstockexchange.com/historical-home. This is not a verified free no-account full-history OHLCV route for VUSA.L/VUAG.L; no account or purchase was attempted.
- Therefore all four instrument datasets remain **DATA REJECTED** for the full historical acceptance audit. Exact-close timestamped USD/GBP observations and verified GBP/GBp/GBX/GBXP scale evidence also remain absent.

## PR #7, PaperBroker and CI

- PR #7 remains open and draft: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7. Current head: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`. No merge or deployment.
- PR run [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520) completed successfully; log evidence: revisioned-store 26 tests, state persistence 2 tests, S3 adapter 14 tests, dashboard/PaperBroker 9 tests plus 4 subtests, and compile step successful.
- S3 integration run [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469) completed successfully: OSV pip-audit reported no known vulnerabilities, Pillow regression 2 tests passed, full suite 64 passed plus 4 subtests.
- Revisioned-store matrix [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455): Ubuntu 23 tests passed; Windows 23 tests passed; macOS was cancelled at its 15-minute execution window and has no successful completed log. A previous push matrix run [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649) also had macOS cancelled. macOS remains unverified. The workflow defines a 20-minute job timeout; no change to the workflow or matrix was made in this check.
- Branch protection for the V64 branch is reported disabled. Main branch protection could not be re-read: GitHub returned 403 resource-not-accessible for the protection endpoint. No ruleset/branch setting was changed.
- AWS remains design-only: no credentials or account access; bucket policy, versioning, encryption, Object Lock, IAM separation, KMS custody and real restore are not configured or verified.
- The Streamlit Community Cloud read-only account export remains outstanding and was not attempted. Approved risk settings remain 0.5% risk/trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown.

## Next blocking actions

1. Obtain a lawful, independent complete history for VUSA.L and VUAG.L with explicit adjustment and currency metadata, plus authoritative XLON volume/action evidence.
2. Obtain independent full-period MSFT/AAPL data and exact US-session-close USD/GBP observations; do not substitute daily FX closes or hourly bar-start timestamps.
3. Expose a production execution trace with per-trade dates and fee breakdown so every ledger event can be reconciled directly.
4. Only after data and execution gates pass, run three chronological OOS windows, 0.10%/0.25%/0.50% per-side costs, documented spread/slippage and matching-cost buy-and-hold.
5. Obtain a completed successful macOS matrix job log.
6. Recheck main-branch protection once the GitHub integration has read permission.
7. Keep all PaperBroker and recovery testing isolated; do not access or mutate the hosted paper account.

**Trade decision: NO TRADE.** Independent data, synchronized FX, direct production execution/fee trace, multi-window acceptance audit, macOS CI and approved hosted account export are unresolved.
