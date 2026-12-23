# SAFETRADE verification — 2026-12-23 19:05 UTC

## Disposition

**DATA REJECTED / NO-GO / NO TRADE.** This is one discrete hourly-monitor check, not continuous execution. No order, signal, merge, deployment, production configuration change, AWS operation, Trading 212 access, Streamlit Community Cloud access, or read/write of protected production `paper_state.json` occurred.

## HF Market Data — provider and retrieval finding

The HF Market Data public project README currently states that its live application/API was taken offline on 2026-09-04 and that its SPB Git repository is now the source of truth. The repository's source code is private and available only on request. The public API endpoint documentation is therefore not evidence that a live download is currently possible.

- No full AAPL or MSFT history was retrieved from HF Market Data in this check.
- No HF raw file, row count, retrieval timestamp or SHA-256 hash is claimed.
- No free account, paid plan, trial, credentials or API key was requested or created.
- The published historical inventory claims 7,670 US stocks and 5,161 ETFs; this aggregate count does not prove that either VUSA.L or VUAG.L is present in the ETF ticker inventory. The ticker endpoint could not be queried while the API is offline.
- Public project documentation lists `UNADJUSTED`, `adj_split` and `adj_splitdiv` series. It records exact 4:1 AAPL split arithmetic for 2020-08-31 (2020-08-28 close 499.23 becomes 124.8075 in split-only history). `adj_splitdiv` rebases the whole history to the dataset build date and is therefore not point-in-time stable; it can change when new dividends occur. This is a provider-methodology finding, not a validation of a retrieved file.
- Daily bars are date-labelled by the trading session; intraday timestamps are US/Eastern wall-clock bar-start labels. Daily bars include the official auction close and consolidated volume, so daily volume must not be equated with summed intraday bars. Daily date labels are not exact-close FX timestamps.

Sources:
- https://git.spboucher.ai/hfmarketdata
- https://git.spboucher.ai/anomaly-atlas/blob/main/research/data_source_profile.md
- https://git.spboucher.ai/anomaly-atlas/blob/main/research/artifact_taxonomy.md

## ETF instrument identity

Official Vanguard and LSE records independently confirm that the following are genuine London-listed instruments:

| LSE ticker | Exchange | ISIN | SEDOL |
|---|---|---|---|
| VUSA | XLON | IE00B3XXRP09 | B7NLLS3 |
| VUAG | XLON | IE00BFMXXD54 | BH3JG59 |

This confirms listing identity only. It does not confirm HF Market Data has either ticker in its ETF dataset.

Sources:
- https://www.vanguard.co.uk/uk-fund-directory/product/etf/equity/9503/sp-500-ucits-etf-usd-distributing
- https://www.vanguard.co.uk/professional/product/etf/equity/9694/sp-500-ucits-etf-usd-accumulating
- https://www.londonstockexchange.com/en/quote/etps/VUAG/vanguard-funds-plc

## LSE T+1 volume report

LSE/LSEG documents a free, instrument-level Total Market Volume report covering primary exchanges, MTFs, systematic internalisers and OTC trades, published on a T+1 basis at 08:00 the following trading day. It is distributed through the LSE Data Shop/SFTP route. The report is suitable to test whether Yahoo's zero/low daily volume is a true absence of market-wide trading or a vendor-volume omission.

The actual dated T+1 files were not obtained in this check. No report rows or volume reconciliation are claimed. The 46 VUAG.L low/zero-volume observations therefore remain unresolved pending those files.

Source: https://www.londonstockexchange.com/en/insights/uk-trading-volumes-update
Product specification: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products

### VUAG.L low/zero-volume observations from the 18 December Yahoo audit

45 observations have volume 0; one has volume 1 (2019-05-16). The complete dates are:

2019-05-14, 2019-05-15, 2019-05-16 (volume 1), 2019-05-17, 2019-05-20, 2019-05-21, 2019-05-23, 2019-05-24, 2019-05-28, 2019-05-29, 2019-05-30, 2019-05-31, 2019-06-03, 2019-06-04, 2019-06-05, 2019-06-06, 2019-06-07, 2019-06-10, 2019-06-11, 2019-06-12, 2019-06-13, 2019-06-14, 2019-06-17, 2019-06-18, 2019-06-21, 2019-06-25, 2019-06-26, 2019-06-28, 2019-07-01, 2019-07-02, 2019-07-03, 2019-07-04, 2019-07-05, 2019-07-10, 2019-07-16, 2019-07-17, 2019-07-26, 2019-08-13, 2019-08-21, 2019-09-04, 2019-09-11, 2019-09-16, 2019-09-20, 2019-09-25, 2019-09-26, 2019-10-23.

All 46 remain in source observations; no volume is imputed or repaired.

## Three missing XLON sessions

The 18 December audit's XLON calendar reconciliation found these three expected sessions missing from both adjusted and unadjusted Yahoo files for both VUSA.L and VUAG.L:

| Expected session | Previous source session | Next source session | Classification |
|---|---|---|---|
| 2025-10-24 | 2025-10-23 | 2025-10-27 | Missing from both Yahoo pulls; reason unresolved |
| 2026-03-06 | 2026-03-05 | 2026-03-09 | Missing from both Yahoo pulls; reason unresolved |
| 2026-12-17 | 2026-12-16 | 2026-12-18 | Missing from both Yahoo pulls; reason unresolved |

The calendar marks each as an expected XLON session. Without the corresponding LSE T+1 volume and tradeable-instrument reports, it is not possible to distinguish a true no-trade day from a vendor omission or symbol/reference-data issue. All three investigations remain open.

## V64 artifact inspection and provenance

The user-specified successful run was retrieved and inspected:

- Workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265
- Commit: `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`
- Ubuntu job: `146782338935`, completed success
- Artifact: `16079447798`
- Artifact SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`

The later, expanded audit bundle was also inspected:

- Workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856
- Code-bearing commit: `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`
- Ubuntu job: `155008480301`, completed success
- Artifact: `17209360473`
- Artifact ZIP SHA-256: `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`

The latest V64 branch head before this report was `b888856e4c13a7ae60f9176027828effd82b5709`, a documentation-only commit dated 2026-12-23 08:36:43 UTC. No V64 code workflow was associated with that head. The 18 December artifact is the latest code-bearing audit evidence; this report does not mislabel it as a fresh current-head run.

### 18 December Yahoo source manifest — hashes and counts

All downloads were from Yahoo Finance via yfinance, 10-year daily requests, started 2026-12-18 08:33:10–08:33:18 UTC. Adjusted requests used `auto_adjust=True`; unadjusted requests used `auto_adjust=False`. The adjusted/unadjusted pair is one provider, not independent sources.

| Instrument | Rows each | Unadjusted SHA-256 | Adjusted SHA-256 |
|---|---:|---|---|
| VUSA.L | 2,524 | `5b017abe8ff67a3a881eabb93b7dfbe55410685950757a3365bfaebded5adaa5` | `5473d2df926c5ceafee900d529819981ba9e05a5fe15858bd8d21fc1e753fa39` |
| VUAG.L | 1,920 | `7551f683eba3c29d3d005e728f0a249ca96a6f7f3b75357a96a22f6814eb4d8d` | `9dc9a055398fc50a53a891f63ba121e2f0654ed6a36f8fad5399e6bc405a0bec` |
| MSFT | 2,513 | `4dc6222d00be834810fbd9e3c419ce1bdadacc9cb7ebdb5e474628c29da3ee13` | `c3cc95806d46526414d5f3aa6c0721bb4841f6b23d37f1c94fd45555f72e42a2` |
| AAPL | 2,513 | `d671b4333dcca60a3b2078de0714794dc107231f957b101615377955510a36a6` | `9881a51bf6e9d3a7a52a141a3e7c39a7731fcc22869a7e6eeb0f2ec5ae617ae3` |

### OHLC anomalies and exclusions

- VUSA.L: 36 material adjusted OHLC range inversions; all 36 also appear in the unadjusted download. Two rows carry a same-session corporate-action field, but their unadjusted OHLC is also invalid. Corporate action is therefore not established as the cause. Classification remains source/vendor OHLC invalid pending an independent venue feed. 37 rows were explicitly excluded from strategy calculations: 36 invalid rows plus one incomplete final session.
- VUAG.L: 161 material adjusted OHLC range inversions; all 161 also appear in the unadjusted download. No same-session corporate-action event is recorded for these rows. Classification remains source/vendor OHLC invalid pending an independent venue feed. 162 rows were explicitly excluded: 161 invalid rows plus one incomplete final session.
- Neither instrument's inversion set is explained by machine-precision rounding. All original source observations and excluded-row reasons are retained in the artifact.
- VUSA.L volume: 2,524 positive-volume observations, no zero/low flags.
- VUAG.L volume: 45 zero-volume observations and one volume-one observation; the LSE T+1 report is still required to classify them.

## Indicator and ledger audit findings

The expanded artifact independently compared EMA, RSI, ATR and ADX implementations across all four instruments. The recorded maximum absolute difference was zero for each compared indicator/row. This is formula-parity evidence, not proof that every production formula is the canonical convention.

- EMA, RSI and ADX reference recurrences are implemented separately from pandas `ewm`.
- Production ATR is a simple rolling SMA of true range; canonical Wilder ATR is separately reported and not substituted into the strategy.
- Production RSI returns NaN when average loss is zero; all-gain and flat-series fixtures therefore remain NaN.
- Edge fixtures include all gains, all losses, flat series, zero true range/denominators, overnight gaps and exact timestamp FX matching.

Across 20 instrument/segment rows in the 18 December reconciliation, custom ledger trade counts, fee-inclusive per-trade net P&L order, equity curves, ending equity and maximum drawdown matched `bot._simulate_backtest` and the available `run_backtest` summaries. However, that production API version did not expose per-trade entry/exit dates or itemised fee breakdown. The audit explicitly states that direct production execution-date reconciliation was not certifiable from that API. Do not treat the research ledger's dates as independently matched production dates.

## PR #19 — Windows discovery and fresh CI

PR #19 remains open, draft and unmerged:
https://github.com/johnwooduk1980-star/Safetrade-ai/pull/19

- Prior Windows failure on run `51315099147`, job `158523907074`: vcpkg successfully installed JPEG and zlib, but the workflow hard-coded `zlib.lib`, which was not present at the assumed path.
- Isolated workflow correction committed: `6d1fdf8b11676ab687d19808c48ef07d5a467b08`. It discovers release zlib/JPEG libraries recursively and exports explicit library paths rather than assuming a single filename.
- New-head security workflow run `51414516975`: Windows and Ubuntu were in progress when checked; macOS job `158866999048` was queued. No platform pass is claimed from this in-progress run.
- New-head S3 integration run `51414517100` was in progress.
- The earlier Ubuntu PR #19 run recorded 69 tests and 4 subtests passing, plus successful compilation and OSV dependency audit; targeted Pillow/ledger tests recorded 5 passed. Those are earlier-head results, not evidence for the new commit.
- The previous macOS job was cancelled. Fresh macOS evidence is still outstanding.

PR #19 now adds source-bar dates and timestamps to PaperBroker entries/exits and exposes trade ledgers from `_simulate_backtest` and `run_backtest`. Its tests cover synthetic backtest entry/exit dates, fees and app call-site metadata. A full four-instrument, row-for-row historical comparison against the research ledger has not yet been completed on the new code head.

## Blockers and gate

1. HF Market Data API is offline; full AAPL/MSFT files and exact ETF ticker inventory cannot be retrieved from it.
2. LSE T+1 report files have not been downloaded; 46 VUAG.L volume observations and all three missing-session causes remain unresolved.
3. No independent London ETF OHLC source is established; Yahoo adjusted and unadjusted files are not independent.
4. Exact same-instant USD/GBP close observations remain unverified.
5. Direct production execution-date reconciliation remains incomplete until the new PR #19 ledger code is CI-verified and the production trade dates are compared against the preserved research segments.
6. New-head Windows and macOS CI are not complete; macOS remains queued.
7. Main and V64 feature-branch protection are disabled. No repository settings were changed.

**NO TRADE.** No instrument is ready for user review. No signal generation or order submission is authorised. The protected paper account and approved risk settings remain untouched.


## 19:10 UTC continuation — PR #19 current-head CI

The isolated PR #19 work continued after the report above:

- Windows discovery correction commit: `2772b32d99943f954fa6fff2000de622b104eb59`. The observed vcpkg release filenames were `libz.lib` and `jpeg.lib`; the next run's Windows dependency-discovery step completed successfully on commit `6cf55bad5a5c09c06b55bf2b1335233317df1235`.
- Added a deterministic regression test in `tests/test_backtest_trade_ledger.py` to verify that `run_backtest` exposes date-bearing full/train/test ledgers, execution dates, fee components and net P&L arithmetic. Test commit: `6cf55bad5a5c09c06b55bf2b1335233317df1235`.
- Updated the security workflow to include that ledger regression test: `223dc9ae9afe6ff445822f8826cb38271cce331e` (current PR #19 head at the time of this addendum).
- Current-head workflow run `51415430759`: Ubuntu in progress, Windows in progress, macOS queued. No current-head platform pass is claimed.
- Current-head full S3 integration run `51415430730`: queued/in progress. The prior run `51415189517` on the preceding head is also still in progress.
- The preceding-head Ubuntu targeted security/provenance suite passed 5 tests, but that run did not include the newly added full/train/test ledger test. The latest workflow has been updated to include it; completed logs are still required.
- The earlier Windows library-discovery step failure was specifically resolved by recognizing `libz.lib`. Overall Windows job success remains unverified until dependency installation, audit and test steps complete.
- macOS has not yet produced a fresh completed job; it remains queued on run `51415430759`.

The full historical production execution-date comparison remains open. This synthetic CI test verifies the production API's date/fee ledger shape, but does not itself compare all 20 historical instrument/segment ledgers from the 18 December Yahoo artifact against new production output. No profitability or trade-readiness claim follows from these tests.
