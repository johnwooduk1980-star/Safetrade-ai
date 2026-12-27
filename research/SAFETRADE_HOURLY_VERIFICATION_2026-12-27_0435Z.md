# SAFETRADE hourly verification checkpoint — 2026-12-27 04:35 UTC

## Decision
OVERALL NO-GO / NO TRADE. This is a discrete scheduled verification check. Research-only. No orders, live broker access, merge, deployment, production configuration change, or access to protected Streamlit paper_state.json.

## Fresh independent-source research (2026-12-27)
Market History's current public documentation was rechecked:
- US stock dataset: https://getmarkethistory.com/data/stocks/us/
- Free daily download guide: https://getmarkethistory.com/docs/guides/download-historical-price-data/
- API reference: https://getmarkethistory.com/docs/api/reference
- FX 1-minute guide: https://getmarkethistory.com/docs/guides/forex-1-minute-data/
- Dataset status: https://getmarkethistory.com/status/
- Coverage: https://getmarkethistory.com/coverage/

Newly clarified facts:
- The US consolidated-tape dataset includes US-listed stocks/ETFs and corporate actions; raw as-traded prices are retained, with split-adjusted and split+dividend-adjusted views available separately.
- The provider documents no-key daily history for a requested range within the last two years, one dated request per IP every 30 seconds. The public coverage page currently lists daily bars from 2017-05-15 through 2026-12-24; minute bars extend to 2016-01-01.
- The provider status page reports stocks/us fresh through 2026-12-24 (last refresh 2026-12-26 07:20 UTC). This is provider freshness metadata, not downloaded evidence.
- The free no-key FX sample is only the newest 100 daily bars. Historical 1-minute FX retrieval is documented via keyed query endpoints. FX bars timestamp the bar OPEN and are bid quotes, not midpoint or consolidated trades. A bar timestamp alone does not establish an exact US close quote.
- The provider's US daily coverage is a candidate recent independent source for MSFT/AAPL, but not a complete solution for the entire frozen strategy/OOS history if it predates free daily coverage. FX minute data requires an account/key or purchased access; no account, key, subscription or trial was obtained.

Retrieval attempt:
- Tried the provider's no-key AAPL and MSFT dated daily endpoints via web retrieval on this run. Both returned inaccessible/internal retrieval errors.
- No raw provider payload was received. No source retrieval timestamp, row count, or SHA-256 can be claimed.
- This is an access-path failure for this run, not proof that the provider API itself is down; its own status page currently marks stocks/us fresh.
- No provider transformations were treated as independent sources.

London ETFs:
- LSE's official Data Shop catalogue confirms one-off historical datasets and subscriptions: https://marketdata.londonstockexchange.com/historical-home
- LSE product overview: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products
- No purchase/subscription was made; no independent VUSA.L/VUAG.L OHLC was obtained.

## V64 archived evidence and unresolved audit issues
Original artifact remains the only inspected source bundle: workflow 47863153265, artifact 16079447798. The earlier ZIP hash and member hashes are documented in research/SAFETRADE_HOURLY_VERIFICATION_2026-12-27_0239Z.md.
- Yahoo Finance/yfinance adjusted history is not independent of the existing production research source.
- VUSA.L: 36 finite adjusted OHLC range inversions plus non-finite observation(s) in the inspected artifact; DATA REJECTED.
- VUAG.L: 161 finite adjusted OHLC range inversions plus non-finite observation(s); 45 zero-volume rows and one volume=1 row; DATA REJECTED.
- CSV vs audit.json source-row counts differ by one row for each instrument; unresolved.
- Missing expected XLON sessions recorded in the existing audit: 2025-10-24, 2026-03-06, 2026-12-18 and 2026-12-21. These still need authoritative instrument-level exchange/session reconciliation; do not infer that every missing date is an exchange-open session without calendar evidence.
- Original vendor response bytes, original response hashes and download completion timestamps are still absent.
- Corporate-action/vendor adjustment vs invalid-data classification for every disputed ETF row remains unresolved. No rows repaired, interpolated or silently excluded.
- No new full indicator/edge-case or trade-ledger reconciliation was run in this check. Prior successful CI evidence is not a substitute for current per-instrument/per-segment execution-date and fee reconciliation.

## GitHub and CI evidence
Repository: johnwooduk1980-star/Safetrade-ai

V64:
- Branch exists: v64-reproducible-market-audit.
- Commit 0e678fb870208c728f58e5cea7db56e6a45668ac documents the previous 03:31 checkpoint; its report stated the branch head at that time was c7b1a07ff76aad093f7df5b8ee987d4ef800e8fd. The branch head SHA was not independently returned by the branch-search endpoint on this check; no new head SHA is asserted.
- No push workflow runs were returned for commit 0e678fb870208c728f58e5cea7db56e6a45668ac.
- Historical V64 workflow 51534174718 has a completed successful reproducible-audit job, with reference/FX regressions, corrected historical audit and artifact upload steps successful. This is historical workflow evidence, not a rerun against a newer commit.

PR #7:
- https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7
- Open, draft=true, merged=false; head safetrade-s3-backup-recovery at a71b1075aaccad6b39153c539b4cac4cbb25b1aa.
- PR workflow 51599289520 completed success: 26 revisioned-store tests; state persistence 2 passed; S3 adapter 14 passed; signed manifest/restore 9 passed; dashboard/PaperBroker integration 9 passed; compile step passed.
- S3 integration workflow 51599289469 completed success: pip-audit reported "No known vulnerabilities found"; Pillow CVE fixture 2 passed; full suite 64 passed, 4 subtests passed; compile passed.
- These are CI results on PR #7 head, not proof of real AWS configuration or live-account recovery.
- PR body explicitly states AWS bucket policy, versioning, encryption, IAM roles, lifecycle retention, automated schedule and real restore test are not configured.

Revisioned JSON store matrix:
- Workflow 51599289455 overall failure.
- Ubuntu job 160881853809: completed success; 26 revisioned-store tests (2 skipped), 23 signed-manifest/S3 tests, 9 dashboard/PaperBroker tests (4 subtests); compile passed.
- Windows job 160881855136: completed success; same counts: 26 tests (2 skipped), 23 tests, 9 tests (4 subtests); compile passed.
- macOS job 160881852864: completed cancelled; NOT PASSED. No completed macOS logs or test counts.
- Workflow link: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455

Repository controls:
- Earlier branch metadata reports main and feature branch protection disabled; no settings changed in this check.
- Dependabot/code-scanning alert status remains unverified because the connected GitHub alert endpoints were unavailable.
- No new V64 or PR code changes made.

## Remaining blockers
1. No raw independent AAPL/MSFT OHLC download, source hash, row count or payload timestamp in this run.
2. No independent full-history VUSA.L/VUAG.L OHLC dataset; LSE historical products require purchase/subscription.
3. ETF disputed OHLC rows, zero/low volumes, candidate missing sessions, row-count mismatch and corporate-action attribution unresolved.
4. No exact timestamp-aligned historical USD/GBP quotes; provider FX minute history requires key/access not obtained. Do not substitute daily FX bars.
5. No complete per-instrument/per-segment reconciliation of custom ledger, bot._simulate_backtest and bot.run_backtest execution dates, fees, equity and drawdown.
6. No current completed-candle signal qualifies.
7. Protected Streamlit Community Cloud paper-account export remains outstanding; do not read/write paper_state.json. Current balance/positions/trades are unknown.
8. macOS matrix cancelled.
9. AWS resources, signing service/KMS custody, bucket controls and real restore are design-only and unverified.

## Safety and trading gate
- No order submitted; no Trading 212 access or credentials used.
- Protected paper_state.json not accessed or modified.
- No AWS credentials/resources used.
- No live trading, broker integration, production deployment, merge or production configuration change.
- Strategy parameters unchanged; V24 remains rejected.
- Approved risk settings unchanged: risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%.
- All four instruments remain DATA REJECTED for the full independent audit. Overall decision: NO-GO / NO TRADE.
- Do not run full multi-cost/OOS/buy-and-hold profitability evaluation until every instrument, disputed row, session, FX timestamp, currency scale and ledger item is reconciled.
- Never submit an order autonomously. Any future demo proposal must be shown for explicit individual user approval after all gates pass.
