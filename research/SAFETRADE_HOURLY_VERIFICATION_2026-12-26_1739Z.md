# SAFETRADE hourly verification — 2026-12-26 17:39 UTC

## Decision
NO-GO / NO TRADE. No signal or order was generated or submitted. Protected production paper_state.json was not accessed.

## V64 research branch
- Branch: v64-reproducible-market-audit
- Verified head at this check: f1a8ff16b55ddb8ba07d638500da8d58aca45d58
- Branch protection: explicitly reported disabled by GitHub branch API.
- No push workflow was associated with the documentation-only head commit.
- Original workflow 47863153265 / artifact 16079447798 remains a historical audit reference, not fresh provider data.
- Latest previously inspected comprehensive audit workflow: 51534174718 / artifact 17746058043.
- Known unresolved exceptions remain: VUSA.L 36 range inversions; VUAG.L 161 range inversions; VUAG.L 45 zero-volume plus one volume=1 observation; candidate missing XLON sessions 2025-10-24 and 2026-03-06, plus 2026-12-18 and 2026-12-21 from the later calendar reconciliation. Do not classify these as proven exchange-wide omissions without official instrument-level evidence.
- Yahoo-derived data remains non-independent. No raw provider download, provider timestamp, or raw-source SHA-256 was obtained in this check.

## Fresh public-source lookup
- HF Market Data's own repository README now explicitly says its hosted service was taken offline 2026-09-04; repository is the remaining project source of truth, but the 350 GB dataset is not a freely downloadable public endpoint. https://git.spboucher.ai/hfmarketdata/blob/main/README.md
- LSE Data Shop offers one-off or subscription historical products; free Total Market Volume is volume-only and cannot substitute for OHLC. https://marketdata.londonstockexchange.com/historical-home
- EODData advertises current daily LSE downloads but requires registration; longer history is purchased. No account or purchase was made. https://www.eoddata.com/download.aspx?e=LSE
- LSEG describes ordinary-share EOD histories with raw and adjusted OHLCV and corporate-action data, but access is through paid products. https://www.lseg.com/en/data-catalogue/equities/pricing/equities-ordinary-shares-eod-historical-data
- No independent complete four-instrument dataset or exact-close USD/GBP observations were retrieved. All four instruments remain DATA REJECTED for this audit.

## PR #7 — current source inspection
- PR #7 is open, draft, unmerged.
- Current head: a71b1075aaccad6b39153c539b4cac4cbb25b1aa.
- The PR diff contains strategy changes (EMA200 alignment, ADX filter, changed exit thresholds and ATR stop/trailing rules) in addition to backup/recovery code. This is not an infrastructure-only change and must not replace the approved unchanged strategy. No strategy edits, merge or deployment were made.
- PR description states S3 is opt-in and not production configured; no AWS IAM/KMS, bucket policy, versioning, Object Lock, lifecycle, public-access block, TLS-only policy, or real restore is verified.

## CI evidence — actual job logs
PR workflow run 51599289455 (overall conclusion failure because macOS job was cancelled):
- Ubuntu job 160615521594: success; revisioned JSON store 26 passed; signed-manifest/S3 23 passed; dashboard/PaperBroker 9 passed plus 4 subtests; compile passed.
- Windows job 160615520960: success; revisioned JSON store 26 passed with 2 POSIX-only directory-fsync/open tests skipped; signed-manifest/S3 23 passed; dashboard/PaperBroker 9 passed plus 4 subtests; compile passed.
- macOS job 160615519667: cancelled; no completed successful evidence.
A targeted rerun of cancelled macOS job 160615519667 was accepted by GitHub during this check. Its completion is pending and is not counted as passed.

Other completed runs:
- S3 integration PR run 51599289469, job 159483758485: success; OSV pip-audit reported no known vulnerabilities in that requirements snapshot; Pillow regression 2 passed; full suite 64 passed plus 4 subtests; compile passed.
- PR persistence run 51599289520, job 159483759036: success; state-store 26 passed; state persistence 2 passed; S3 adapter 14 passed; signed manifest 9 passed; dashboard/PaperBroker 9 passed; compileall passed.

## Repository controls
- V64 branch protection is disabled according to branch API.
- Main branch protection read returned HTTP 403 (administration endpoint inaccessible to this integration); current main setting therefore not independently verified.
- Dependabot alert endpoint was not available through the connected GitHub integration; OSV scan above is the available completed dependency evidence.
- No repository settings changed.

## Other gates
- Indicator independent edge-case fixtures, exact per-trade production execution-date/fee reconciliation, complete PaperBroker uncertain-commit/restart testing, synchronized USD/GBP close timestamps, and GBP/GBp/GBX/GBXP provider metadata remain incomplete.
- Approved risk settings preserved: risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%.
- Live Streamlit paper-account export remains outstanding and requires explicit approval. No live state read/write.
- V24 remains rejected.

## Next actions
1. Inspect the result and logs of macOS job rerun 160615519667's new attempt.
2. Continue lawful independent data search without paid access, signup, trials, or credentials.
3. Obtain official instrument-level evidence for each disputed ETF row and session.
4. Finish indicator edge fixtures and per-trade ledger parity before any backtest readiness claim.
5. Keep PR #7 draft and isolate the strategy drift from backup/recovery review.

This report records one discrete hourly verification run; it does not imply continuous execution.
