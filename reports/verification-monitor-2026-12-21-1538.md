# SAFETRADE monitor report — 2026-12-21 15:38 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** Research-only. No demo or live order was submitted. No broker connection, production deployment, merge, AWS operation, or read/write of the protected Streamlit Community Cloud `paper_state.json` occurred. V24 remains rejected.

## V64 artifact re-inspection

- Branch: `v64-reproducible-market-audit`
- Current branch head observed: `4e8fc536ac6c97a8ca9a679294678152da396d11` (documentation-only monitor update; no new V64 workflow run was triggered by that commit because the workflow path filter excludes report-only changes).
- Historical audit run: [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265), commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`; job `reproducible-audit` completed successfully, all 13 listed steps completed.
- Artifact: [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798), 1,268,715 bytes, created 2026-12-07 16:11:10 UTC, expires 2027-03-07, SHA-256 `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- Artifact audit JSON says Yahoo Finance via yfinance, daily bars, `auto_adjust=True`, actions enabled; generated 2026-12-07 16:11:09 UTC. It does not preserve a provider download timestamp or vendor revision identifier.

### Recomputed artifact-file hashes and checks

| File | Rows | SHA-256 |
|---|---:|---|
| VUSA_L-adjusted-ohlc.csv | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| VUAG_L-adjusted-ohlc.csv | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| MSFT-adjusted-ohlc.csv | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| AAPL-adjusted-ohlc.csv | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |

Hashes are of the CSV payloads extracted from the GitHub artifact, not source-provider download hashes.

| Instrument | OHLC range violations | Zero volume | Volume <= 1 |
|---|---:|---:|---:|
| VUSA.L | 36 | 0 | 0 |
| VUAG.L | 161 | 45 | 46 |
| MSFT | 0 | 0 | 0 |
| AAPL | 0 | 0 | 0 |

The 36 VUSA and 161 VUAG exception dates are recorded row-by-row in `research/reports/v64-artifact-review-2026-12-19.md`. All remain unresolved / DATA REJECTED. Adjusting all OHLC fields by a common factor should preserve high/low ordering; these exceptions are not accepted as harmless adjusted-price effects. The current evidence does not distinguish vendor field inconsistency from corporate-action processing or source errors. VUAG zero/very-low volume is likewise unresolved and is not silently excluded.

### Expected XLON sessions

The two still-unresolved expected sessions missing from both ETF series are:

- 2025-10-24
- 2026-03-06

No synthetic bars, interpolation, or silent repairs were made. The VUSA/VUAG calendar reconciliation remains incomplete for acceptance.

### Indicators and ledger

The artifact's zero-difference comparison is a reproducibility comparison against matching stated formulas, not independent canonical validation. It still reports independent missing values (RSI 1–3 rows, ATR 13 rows, ADX one row per instrument). Production ATR is a 14-row SMA of true range, not Wilder ATR. Production RSI's zero-average-loss case remains NaN. Edge-case fixtures and separate Wilder reference results remain acceptance requirements.

The artifact does not establish the required three-way, per-instrument/per-segment trade reconciliation including execution dates and fee components. Production `bot._simulate_backtest` does not currently expose the complete per-trade date/fee trace needed to certify that comparison. No 3-fold OOS / 0.10%, 0.25%, 0.50% per-side cost plus spread/slippage / matched buy-and-hold audit was accepted.

## PR #7 and state-store CI

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open, draft, unmerged. Head: `6c9046111b04f31a73f001e560f01effb2c40e00`.

Latest observed completed workflows for that head:

- [Run 47923539109](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539109): revisioned JSON store matrix; Ubuntu, Windows and macOS jobs all completed successfully. Each log reports 26 unittest cases, 23 pytest adapter cases passed, and dashboard integration 9 passed plus 4 subtests.
- [Run 47923539068](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539068): PR #7 persistence/backup regression completed successfully; log reports 62 passed and 4 subtests passed.
- [Run 47923539230](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539230): S3 adapter integration completed successfully; log reports 62 passed and 4 subtests passed.

These are completed GitHub job logs, but do not constitute an AWS deployment or real restore. PR code explicitly fails closed for remote backup unless an independently provisioned signer and trusted public-key map are injected. AWS bucket, IAM, KMS/signing service, versioning, Object Lock, TLS-only policy, lifecycle and real restore remain unconfigured/unverified.

## Repository security and remaining blockers

- V64 branch metadata currently reports branch protection disabled. Main-branch protection read returned HTTP 403 (integration lacks required administration permission); no settings were changed.
- Dependabot and code-scanning alert endpoints were not accessible through the available GitHub read integration. The PR's historical `pip-audit` CI success is not a current repository-wide security scan.
- No independently sourced full-history daily OHLC for all four instruments has been retrieved.
- No exact-US-close timestamp USD/GBP observation set has been accepted.
- GBP / GBp / GBX / GBXP scaling still needs provider metadata and independent scale validation.
- Streamlit Community Cloud paper-account export remains outstanding and unapproved for access. Preserve risk settings: 0.5% risk/trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown.

**Instrument status: VUSA.L, VUAG.L, MSFT and AAPL are all DATA REJECTED for trading readiness.** No fresh eligible signal is certified. **NO TRADE.**


## Additional checks completed after report publication

- Main branch metadata was successfully read: `protected=false`. The V64 branch also reports `protected=false`; repository rulesets endpoint returned an empty list. No protection settings were changed.
- Dependabot and code-scanning alert endpoints remain unavailable through this connection, so their current alert counts cannot be certified.
- The latest completed V64 code/test run remains [50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), commit `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`, 2026-12-18. Its sole audit job completed successfully; the log records 25/25 independent indicator/FX regression tests and artifact upload. It is not a run against the current documentation-only head `4e8fc536ac6c97a8ca9a679294678152da396d11` or this report commit.
- New provider research found [HF Market Data](https://www.hfmarketdata.io/) advertises a keyless daily OHLC endpoint, free no-signup access and up to 5,000 rows/request / 100,000 rows/hour for initial access. This is a viable retrieval candidate for MSFT/AAPL, but an actual raw response could not be retrieved through this runtime; no data is accepted and no hash is claimed. It does not yet prove UK ETF coverage or licence/adjustment metadata for the required instruments.
- [TrueFX historical tick data](https://spreadsheet1.com/truefx.html) is described as free downloadable bid/ask CSV with GMT millisecond timestamps. No archive was retrieved. It remains only a candidate for exact-close USD/GBP reconstruction, with pair direction and quote matching still to be verified.
- [EODData LSE history](https://www.eoddata.com/download.aspx?AspxAutoDetectCookieSupport=1&e=LSE) states that historical history up to 30 years can be purchased and requires registration/membership; this does not meet the no-account/no-purchase constraint. No account or trial was created.

No data gate changed. Overall remains DATA REJECTED / NO-GO / NO TRADE.
