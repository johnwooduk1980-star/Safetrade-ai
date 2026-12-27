# SAFETRADE hourly verification checkpoint — 2026-12-27 06:32 UTC

## Decision
OVERALL DATA REJECTED / NO-GO / NO TRADE. Discrete research check only. No orders, broker access, production account access, merge, deployment, production configuration change, or live paper_state.json access.

## Fresh public-source checks (2026-12-27)
- Market History docs confirm that no-key daily US-stock bars are available for the latest two years only; the full historical range and other timeframes require a key/account or paid bars. Its current explorer sample displays AAPL OHLCV through 2026-12-24 and says the underlying US dataset begins 2016-01-01, but this public sample is not a downloaded full-history file and cannot substitute for source payload/hash evidence. Docs: https://getmarkethistory.com/docs/guides/download-historical-price-data ; coverage: https://getmarkethistory.com/data/stocks/us/ ; sample: https://getmarkethistory.com/explore/
- Attempted direct no-key AAPL daily CSV retrieval for 2025-12-27 to 2026-12-27; web retrieval returned inaccessible/internal error and container urllib failed DNS resolution. No file, row count, download timestamp or SHA-256 produced. No MSFT file retrieved. No account/key/trial/purchase attempted.
- Dukascopy's official historical export describes bid/ask quotes and volumes: https://www.dukascopy.com/api/data/get/historical-data-export . Public downloader documentation describes tick records with millisecond UTC timestamps and both bid and ask: https://www.dukascopy-node.app/downloading-tick-data . No GBPUSD tick file was retrieved or hashed. Exact timestamp match remains unproven; a daily close, nearest tick or minute bar is not accepted as the required same-time FX observation.
- LSE business-day calendar confirms weekday trading subject to England/Wales bank holidays, 24 Dec 2026 as a half-day (closing process from 12:30 London), and 25 and 28 Dec as non-trading days: https://www.londonstockexchange.com/en/resources/markets-products/business-days . For this Sunday check, the latest possible completed XLON session was 24 Dec. The V64 Yahoo-derived audit file stops at 23 Dec, so it is stale by one eligible session for any fresh signal.
- Nasdaq's official 2026 holiday schedule confirms early close at 13:00 ET on 24 Dec and closure on 25 Dec: https://www.nasdaqtrader.com/TraderNews.aspx?id=ETA2026-79 . Market History's AAPL daily sample shows a 24 Dec row, but the source's timestamp is a bar label/open-time convention and not an exact close timestamp or a downloaded raw file.

## Re-inspected V64 artifact
Downloaded artifact 17746058043 from workflow 51534174718 during this check. ZIP SHA-256 independently recomputed from downloaded bytes:
`f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`.
Artifact generated 2026-12-24 07:16:44 UTC, code commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`. The actual GitHub job log confirms successful artifact upload, exact ZIP byte count 2,942,290 and matching SHA-256. It contains 25 files, including source CSVs, audit.json, excluded rows, missing-session list, indicator comparison and production ledger reconciliation.
The artifact's timestamps matter: it is not a fresh 27 Dec download. The prior report's code commit is not proven to be the current branch head; no branch SHA was returned by branch search.

### Source hashes and provenance limitations
All four instruments in the artifact come from Yahoo Finance via yfinance. Adjusted and unadjusted CSVs are two transformations from one provider, not independent feeds. SHA-256 values cover normalized CSV serialization, not raw provider HTTP bytes; yfinance did not expose original response bytes.
- VUSA.L GBP, 2,522 adjusted and 2,522 unadjusted rows. Unadjusted normalized CSV SHA-256: `ac293d91768ebfa5be8f6916848ff01316e097a825c5d3195e53d3518f8e22e5`. Adjusted: `1dd641954cf638658a7e403e2ab7a47207739101041ba12dd3258e63f0720451`.
- VUAG.L GBP, 1,922 / 1,922 rows. Unadjusted: `914e37c96767291f68571228faf993d838a8a5228846f3eb31b3b5c65a2b8590`. Adjusted: `7060bef97ded4cc0948dd3f679fedd49b74c3e53e94ed39c1d97538b2932fc51`.
- MSFT USD, 2,512 / 2,512 rows. Unadjusted: `b72c60a3c3abbbc2d7c2e2e05e4cf1319585f9b216556f7dbdca0b3733e5dd4a`. Adjusted: `a734e9b658fb7775c79984796afdd4670d1fedf38a03eb56203a2eb24a1a21c6`.
- AAPL USD, 2,512 / 2,512 rows. Unadjusted: `75c935054f74973cdfb84e8a5731871de9319d728104349403ca21ec2c1bee3c`. Adjusted: `936de7da90f8bf9e0e0545543f25a9d0567e47840c510105bc6115519b54ec74`.
Download start/completion times are recorded in the artifact's source_manifest; all acquisition timestamps are on 24 Dec 2026 07:16 UTC.

### ETF anomalies and missing sessions
- VUSA.L: 2,522 observed vs 2,526 expected XLON sessions in artifact's cutoff. 36 material finite OHLC inversions plus one non-finite OHLC row were excluded; one machine-precision-only range issue was retained under the recorded 1e-12 tolerance. The 36 material inversions also occur in the unadjusted Yahoo data. Two coincide with dividend metadata, but unadjusted OHLC is also invalid, so corporate action is not established as cause. Zero-volume rows: 0.
- VUAG.L: 1,922 observed vs 1,926 expected sessions. 161 material finite OHLC inversions plus one non-finite row were excluded. All 161 inversions also occur in unadjusted Yahoo data with no same-session corporate action. 45 zero-volume and one volume=1 observation are flagged, not automatically dropped.
- Both ETFs miss 2025-10-24, 2026-03-06, 2026-12-18 and 2026-12-21 in both adjusted and unadjusted requests. No duplicates are recorded. 24 Oct 2025 and 6 Mar 2026 are normal XLON sessions; the two December dates are weekdays and not LSE holidays. 24 Dec 2026 is a half-day and was not yet in the 07:16 UTC source pull. No interpolation or silent repairs.
- MSFT and AAPL each have 2,512 rows and no OHLC exclusions in this vendor artifact; neither is independently verified.

## Indicator and backtest audit
- Artifact reports separate reference EMA/RSI/ATR/ADX comparisons with zero numerical difference across compared rows. Reference recurrences are separately implemented. This does not prove canonical formula semantics without the fixture suite.
- Production ATR is rolling SMA of true range; Wilder ATR is separately reported and not substituted. Production RSI is NaN when average loss is zero; all-gain and flat fixtures therefore remain NaN. All-loss RSI returns 0 after the first valid change. Zero true range gives ATR=0 and ADX=NaN; true range includes overnight gaps.
- 20 instrument/segment comparisons report matching trade counts, fee-inclusive net P&L sequence, ending equity and max drawdown. Production API does not expose itemised fee breakdown or per-trade execution dates; those fields cannot be independently reconciled field-for-field. The ledger records its own fill dates. This is a remaining API evidence gap.
- Frozen OOS starts remain VUSA.L 2023-12-12, VUAG.L 2024-09-04, MSFT 2023-12-08, AAPL 2023-12-08. Frozen OOS trade counts: 63, 36, 32, 45 respectively. These are research counts only, not profitability claims.
- Artifact uses 0.10% per-side only. Three chronological OOS folds, 0.25% and 0.50% costs, spread/slippage and matched-cost buy-and-hold have not been run. USD results remain native USD; exact-close FX is not validated.

## Connected GitHub inspection and actual job evidence
PR #7 metadata freshly fetched: open, draft, unmerged, head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`, 74 commits, updated 2026-12-24 13:55:52 UTC. PR body explicitly states S3 is opt-in and real bucket policy/versioning/encryption/IAM/lifecycle/automated schedule/restore are not configured.
- V64 workflow 51534174718: job 159267378918 completed success; all steps including reference/FX regressions, compile, historical audit and artifact upload succeeded. Actual log confirms artifact ZIP hash above.
- PR #7 pull_request workflow 51599289520: job 159483759036 completed success; steps include revisioned state store, fail-closed persistence, S3 adapter, signed manifest/restore, dashboard/PaperBroker and compile.
- PR #7 push workflow 51599282649: Windows job 159751287196 and Ubuntu job 159751358056 passed; macOS job 159751284252 was cancelled.
- Revisioned matrix 51599289455: Ubuntu 160881853809 and Windows 160881855136 passed; macOS 160881852864 was cancelled.
- S3 integration workflow 51599289469: job 159483758485 passed; log shows OSV pip-audit “No known vulnerabilities found”, Pillow fixture 2 passed, full suite 64 passed and 4 subtests passed, compilation succeeded.
- This run requested retries of both cancelled macOS jobs. GitHub accepted retries; latest jobs are queued: state-store macOS job 161000810105 and PR push macOS job 161000813791. They are NOT passed. Ubuntu/Windows jobs on both retry attempts remain completed success.
- Exact logs from successful Linux/Windows jobs show revisioned-store 26 tests (Windows 2 skipped), signed-manifest/S3 23 passed, dashboard/PaperBroker 9 passed and 4 subtests passed. PR S3 integration full suite 64 passed, 4 subtests passed, Pillow fixture 2 passed. These are isolated CI fixtures only.

## Blockers and decision
1. Independent full-history OHLC for VUSA.L/VUAG.L/MSFT/AAPL and raw payload hashes.
2. Reconcile each ETF exception against independent venue data; establish whether zero-volume rows are genuine.
3. Exact eligible US-close USD/GBP quote timestamps and verified currency metadata/scaling.
4. Production fee breakdown and execution-date trace unavailable from current production simulation API.
5. Three-fold chronological OOS, multi-cost/spread-slippage and matching buy-and-hold remain unrun.
6. macOS retries queued; no success evidence yet.
7. Protected Streamlit Community Cloud read-only export remains outstanding; do not inspect or modify live paper_state.json.
8. AWS security is design-only; no AWS credentials or account access. No resources are claimed configured.
9. Main/feature branch protection and GitHub dependency/code-scanning status were not independently verified this check; do not change settings without approval.

## Safety
No orders, live trading, broker integration, production deployment/configuration changes, merges or protected paper account access. £50 paper account remains untouched. Approved settings remain 0.5% risk/trade, 1% daily loss limit, 20% max position, 5% max drawdown. V24 remains rejected. No profitability claims. Overall DATA REJECTED / NO-GO / NO TRADE.
