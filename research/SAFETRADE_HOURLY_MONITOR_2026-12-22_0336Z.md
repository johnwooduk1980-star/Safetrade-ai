# SAFETRADE hourly engineering monitor — 2026-12-22 03:36 UTC

## Decision

**NO-GO / NO TRADE.** Research and evidence review only. No orders, broker access, production deployment, merge, AWS operation, or production configuration change. The protected Streamlit `paper_state.json` was not accessed. V24 remains rejected.

## V64 branch and actual artifact inspection

- Branch at start of this check: `v64-reproducible-market-audit`
- Branch HEAD: `1db184441ec68938dff7c9cd5248b089069ac5d3`
- Last audit-code commit with completed CI: `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`
- Comparison: 37 commits ahead of the audit-code commit; all 37 files in the comparison are added Markdown reports. No audit code/workflow/test files changed after the tested audit commit.
- Workflow [50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), job [155008480301](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/job/155008480301), completed success on 2026-12-18.
- The job log confirms 25/25 independent indicator/FX tests passed (0.258s); compile, corrected historical audit, and artifact upload steps completed.
- Artifact [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473), ZIP SHA-256: `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`. The downloaded ZIP was re-hashed in this check and matched exactly. It contains 25 files.
- Earlier artifact 16079447798 is superseded by 17209360473.

## Artifact-level data findings

Provider is Yahoo Finance via yfinance, 10-year daily data, adjusted and unadjusted requests. These are two transformations from one provider, **not independent sources**. Retrieval windows were 2026-12-18 08:33:10–08:33:16 UTC.

| Instrument | Source rows | OHLC range exceptions | Zero volume | Volume <= 1 | Excluded |
|---|---:|---:|---:|---:|---:|
| VUSA.L | 2,524 | 36 | 0 | 0 | 37 |
| VUAG.L | 1,920 | 161 | 45 | 46 | 162 |
| MSFT | 2,513 | 0 | 0 | 0 | 0 |
| AAPL | 2,513 | 0 | 0 | 0 | 0 |

VUSA's 37 excluded rows are 36 invalid OHLC rows plus one incomplete final-session candle. VUAG's 162 are 161 invalid OHLC rows plus one incomplete final-session candle. The incomplete row is dated 2026-12-18: downloads ran at 08:33 UTC, shortly after the London session opened, so it is not a completed daily candle and must not enter signal/backtest data.

All 36 VUSA and 161 VUAG finite OHLC range inversions also occur in the same provider's unadjusted download. Thus Yahoo's adjusted transformation is not established as the cause. Two VUSA exception rows coincide with corporate-action fields, but the unadjusted OHLC is also invalid; causation is not proven. Keep every exception visible and rejected pending independent venue evidence.

VUAG has 45 zero-volume rows and one additional volume-one row (46 total volume<=1). These remain separately flagged; volume flags are not evidence that an OHLC row is safe or invalid by themselves. VUSA has no zero/low-volume rows in this artifact.

### Expected XLON sessions

The artifact's XLON calendar reconciliation finds these absent from both adjusted and unadjusted ETF files:

- 2025-10-24 — candidate missing vendor observation; unresolved.
- 2026-03-06 — candidate missing vendor observation; unresolved.
- 2026-12-17 — candidate missing vendor observation; unresolved. Earlier public-page spot checks surfaced 17 December observations, so this is a source-snapshot discrepancy to reconcile, not proof that XLON was closed.

No synthetic candles were inserted. The 2026-12-18 partial candle is excluded as incomplete, not classified as an exchange-session omission. The artifact records source-file hashes and download timestamps; these are hashes of the retrieved CSV members, not hashes of independent provider originals.

Source file hashes:
- VUSA adjusted: `5473d2df926c5ceafee900d529819981ba9e05a5fe15858bd8d21fc1e753fa39`
- VUSA unadjusted: `5b017abe8ff67a3a881eabb93b7dfbe55410685950757a3365bfaebded5adaa5`
- VUAG adjusted: `9dc9a055398fc50a53a891f63ba121e2f0654ed6a36f8fad5399e6bc405a0bec`
- VUAG unadjusted: `7551f683eba3c29d3d005e728f0a249ca96a6f7f3b75357a96a22f6814eb4d8d`
- MSFT adjusted: `c3cc95806d46526414d5f3aa6c0721bb4841f6b23d37f1c94fd45555f72e42a2`
- MSFT unadjusted: `4dc6222d00be834810fbd9e3c419ce1bdadacc9cb7ebdb5e474628c29da3ee13`
- AAPL adjusted: `9881a51bf6e9d3a7a52a141a3e7c39a7731fcc22869e7a6eeb0f2ec5ae617ae3`
- AAPL unadjusted: `d671b4333dcca60a3b2078de0714794dc107231f957b101615377955510a36a6`

## Indicators, FX and ledger

- The 25-test reference suite covers all-gains RSI NaN, all-loss RSI=0, flat RSI/ADX NaN and ATR=0, zero denominators, overnight gaps, OHLC tolerance, FX exact timestamp and missing-input/gap policy.
- Production ATR is a rolling SMA of true range; canonical Wilder ATR is computed separately and differs. Production RSI remains NaN when average loss is zero. No strategy tuning was performed.
- Across 20 instrument/segment rows, trade counts, fee-inclusive net P&L, equity curves, ending equity and drawdown match the custom ledger / production outputs.
- **Still not certified:** production APIs do not expose per-trade execution dates or fee-component breakdown. The ledger's dates are mapped to production equity-curve sessions and fee arithmetic reconstructed from fills/config; this is not a direct production execution-date trace.
- USD conversion remains blocked without a timezone-aware USD/GBP quote exactly at the eligible MSFT/AAPL session-close timestamp.
- The frozen OOS starts remain VUSA.L 2023-12-12, VUAG.L 2024-09-04, MSFT 2023-12-08 and AAPL 2023-12-08. Three chronological OOS windows, 0.25%/0.50% per-side costs, spread/slippage and matched-cost buy-and-hold were not run because source acceptance is blocked.

## Independent data acquisition

Market History documents a no-key daily US-stock route for the latest two years, but not the complete frozen 10-year history; its full-history query requires a key and purchased bars. Its published dataset is described as US consolidated tape and raw/as-traded prices. A direct retrieval attempt from this execution environment failed DNS resolution, so no file, row count, retrieval timestamp or SHA-256 is claimed. Documentation: https://getmarkethistory.com/docs/guides/download-historical-price-data/ and https://getmarkethistory.com/data/stocks/us/.

LSE historical analytics are sold via the LSE Data Shop; no purchase or registration was attempted. No independent complete VUSA.L/VUAG.L feed was acquired. Exact-close FX observations were not acquired. No account, trial, API key, password or subscription was created or requested.

## CI, PR #7 and repository controls

- V64: Ubuntu job 155008480301 passed 25 tests on tested code commit 912ae47f9558d5a0e1319753a4f8d1a0336e82a5. Later branch commits are documentation-only; no source changes to re-run.
- PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains OPEN and DRAFT, head `6c9046111b04f31a73f001e560f01effb2c40e00`, unmerged and undeployed.
- Historical matrix [run 47923539109](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539109): Ubuntu, Windows and macOS all completed successfully. Each ran 26 revisioned-store tests; Windows had two platform-specific skips. Each ran 23 signed-manifest/S3 tests and 9 dashboard/PaperBroker integration tests with 4 subtests. These are historical 7–8 December runs, not fresh CI.
- Branch metadata reports `protected=false` for `main`, V64 and the PR head branch. Repository rulesets returned an empty list. No protection setting was changed.
- Dependabot and code-scanning alert endpoints remain inaccessible through the available GitHub integration; status is UNVERIFIED, not clean.
- PR #7's backup design remains fail-closed pending an independently administered signing service/trusted-key provisioning. AWS bucket controls, IAM, retention, scheduled backup and real restore are not configured or verified.

## Current blockers / decision

All four instruments remain **DATA REJECTED** for trading. Independent complete history, disputed ETF row reconciliation, complete XLON/XNAS sessions, exact-close FX, direct production execution-date/fee evidence, multi-fold/multi-cost/benchmark tests, and an approved read-only Streamlit paper-account export remain outstanding. PaperBroker and stop-loss research remain isolated; no live state was touched.

**NO TRADE.** No instrument is READY FOR USER REVIEW. Preserve approved limits: 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction, 5% maximum drawdown. No order was proposed or submitted.
