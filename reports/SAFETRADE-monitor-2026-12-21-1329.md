# SAFETRADE monitor report — 2026-12-21 13:29 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** Research and evidence review only. No order, broker connection, production deployment, merge, AWS operation, or access to the protected Streamlit `paper_state.json` was performed. V24 remains rejected. Approved risk configuration remains 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction, 5% maximum drawdown.

## V64 artifact reinspection

- Original requested workflow [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) completed successfully on `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`; artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798), ZIP SHA-256 `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- Reinspected the later completed artifact [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473) from [workflow 50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), audited code head `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`. Downloaded ZIP SHA-256 independently recomputed in this run: `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`. All 11 job steps completed successfully; reference/FX suite reported 25 tests passing; compile, audit and upload steps succeeded.
- Current research branch head at inspection: `83296a279869ef444cbdc91b62f40da9f12aaa47` (report-only commit, 2026-12-21 12:38:32 UTC). No completed V64 workflow is attached to this later documentation head. The last code-bearing V64 run remains 50257749856. V64 workflow is path-filtered to code/tests/workflow files; no code change or new test run was made in this check.

### Reproduced data exceptions in artifact 17209360473

All four instruments remain sourced only from Yahoo Finance via yfinance. Adjusted and unadjusted files are two transformations from the same vendor, not independent data sources.

| Instrument | Adjusted rows | Invalid OHLC rows | Volume <= 1 | Missing expected sessions | Excluded rows |
|---|---:|---:|---:|---|---:|
| VUSA.L | 2,524 | 36 | 0 | 2025-10-24; 2026-03-06; 2026-12-17 | 37 |
| VUAG.L | 1,920 | 161 | 46 (45 zero, 1 one) | 2025-10-24; 2026-03-06; 2026-12-17 | 162 |
| MSFT | 2,513 | 0 | 0 | none in XNYS-resolved calendar | 0 |
| AAPL | 2,513 | 0 | 0 | none in XNYS-resolved calendar | 0 |

The six missing-session records are present in `missing-expected-sessions.csv` (three XLON dates for each ETF). VUSA's 36 and VUAG's 161 range inversions occur in both adjusted and unadjusted Yahoo-derived series. They are classified as invalid in both provider variants, not as proven corporate-action effects. VUAG's 45 zero-volume and one volume-one observations are flagged and retained in source-observation data. The artifact records 37/162 exclusions respectively: invalid OHLC rows plus one incomplete latest-session candle each. No source rows were silently repaired. The cause of the repeated range anomalies and sparse volumes remains unresolved without an independent venue/tape series and corporate-action cross-check.

### Provenance and hashes

Download completion timestamps are provider request-completion times (not independently verified venue timestamps). The ZIP includes source files, source-observation files, excluded-row registers, missing-session list, indicators, trade ledger, equity curves, and reconciliation CSV.

| Instrument | Adjusted CSV SHA-256 | Unadjusted CSV SHA-256 |
|---|---|---|
| VUSA.L | `5473d2df926c5ceafee900d529819981ba9e05a5fe15858bd8d21fc1e753fa39` | `5b017abe8ff67a3a881eabb93b7dfbe55410685950757a3365bfaebded5adaa5` |
| VUAG.L | `9dc9a055398fc50a53a891f63ba121e2f0654ed6a36f8fad5399e6bc405a0bec` | `7551f683eba3c29d3d005e728f0a249ca96a6f7f3b75357a96a22f6814eb4d8d` |
| MSFT | `c3cc95806d46526414d5f3aa6c0721bb4841f6b23d37f1c94fd45555f72e42a2` | `4dc6222d00be834810fbd9e3c419ce1bdadacc9cb7ebdb5e474628c29da3ee13` |
| AAPL | `9881a51bf6e9d3a7a52a141a3e7c39a7731fcc22869a7e6eeb0f2ec5ae617ae3` | `d671b4333dcca60a3b2078de0714794dc107231f957b101615377955510a36a6` |

Download completion UTC: VUSA.L adjusted 08:33:11.031657; VUAG.L 08:33:13.663940; MSFT 08:33:15.751212; AAPL 08:33:18.469710 on 2026-12-18. These hashes establish artifact member integrity, not provider independence or original HTTP-response byte provenance.

### Indicators and ledger

- 25/25 V64 reference/FX tests passed in the completed workflow. Edge fixtures cover all-gain RSI NaN, all-loss RSI zero, flat RSI/ADX NaN, zero true range/ATR, overnight-gap true range, Wilder ATR seed/gap handling, and exact timestamp FX rejection. The reference implementation is separately coded but reproduces production recurrence; it is not an independent vendor oracle.
- Production ATR remains a rolling SMA of true range; canonical Wilder ATR is separately calculated and not substituted into strategy results. Production RSI keeps NaN when average loss is zero (all-gain and flat cases); this is documented, not signal approval.
- The 20-row ledger reconciliation artifact shows custom versus `bot._simulate_backtest` matching trade counts, ordered net P&L, equity curves, ending equity and drawdown in all 20 instrument/segment rows. `bot.run_backtest` exposes comparable fields for 12/20 rows; eight frozen-segment rows are unavailable through that API. Production fee breakdown and per-trade execution dates are not exposed, so direct fee-component and execution-date reconciliation remains incomplete. Do not describe the ledger as fully reconciled.
- Frozen OOS boundaries are retained: VUSA.L 2023-12-12; VUAG.L 2024-09-04; MSFT/AAPL 2023-12-08. The dynamic 70/30 split differs and is reported separately.
- No complete three-window OOS audit, 0.10%/0.25%/0.50% per-side cost matrix, documented spread/slippage, or matched-cost buy-and-hold benchmark has been accepted.

## Independent data and FX

- HF Market Data's public documentation describes keyless daily stock/ETF bars since 2010 and a 5,000-row/request limit. The raw endpoint could not be retrieved in this run, so no HF file, hash, row count, adjustment basis or instrument coverage is claimed. It remains a US-equity candidate only; London ETF availability is unverified.
- LSE official historical products are available through its Data Shop as one-off/subscription datasets; no free public full-history VUSA/VUAG OHLCV file was established. No purchase or account was attempted.
- TrueFX advertises historical timestamped tick data, but access/licensing/account constraints were not cleared and no raw tick file was retrieved. No exact-close USD/GBP series was built.
- MSFT/AAPL USD conversion remains blocked: daily FX bars do not prove a quote at each exact eligible US close timestamp. GBP metadata for the ETFs does not independently prove GBP versus GBp/GBX/GBXP price scale.

## PR #7, state store, AWS and security

- PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open, draft and unmerged; head `6c9046111b04f31a73f001e560f01effb2c40e00`. Completed PR regression run [47923539068](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539068) succeeded; its job steps for state persistence, S3 adapter, signed-manifest/restore validation and dashboard/PaperBroker reconciliation all completed successfully. S3 suite [47923539230](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539230) succeeded, including `pip-audit`, compile and full pytest steps. These are 2026-12-07 results, not fresh tests against a newer head.
- Revisioned state-store matrix [47923539109](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539109): Ubuntu, Windows and macOS jobs all completed successfully; each ran revisioned-store multiprocessing/crash tests, ECDSA/isolated-restore adversarial tests and dashboard-to-PaperBroker reconciliation. Previously inspected logs recorded 26/26 tests per platform and dashboard integration 9 tests plus 4 subtests. No matrix job is queued or currently running.
- The completed 2026-12-07 S3 CI pip-audit step passed; the earlier scan reported no known vulnerabilities. No fresh Dependabot/code-scanning alert inventory was available in this check.
- GitHub branch metadata confirms `main` and `v64-reproducible-market-audit` are `protected=false`; required checks are not enforced. No settings were changed.
- AWS remains design/research only. No credentials or account access; no bucket, KMS signer custody, Object Lock, IAM separation, or real restore has been configured or verified.

## Other engineering and live-account gates

- Main-branch V7/V8/V9 workflows on 2026-12-21 (runs 50770033256, 50771519816, 50778114733) completed successfully, but they do not close the independent data, exact FX, production ledger or demo-order gates. Daily-bar stop-loss synthetic diagnostics and PaperBroker regression have no fresh completed run in this check; the latest PaperBroker branch regression observed was 2026-12-09 run 48351864816 (success), with earlier failed attempts on the same day.
- Streamlit Community Cloud read-only paper-account export remains outstanding. No balance, positions, trades or live `paper_state.json` contents were accessed. The protected £50 account remains untouched.

## Gate result

**DATA REJECTED / OVERALL NO-GO / NO TRADE.** Blockers: independent full-history OHLC for all four instruments (especially XLON ETFs); unresolved 36/161 ETF OHLC rows and three missing XLON sessions; independent currency scale; exact-close USD/GBP observations; production execution-date and fee-component trace; three-window multi-cost/benchmark audit; current approved read-only paper-account state; and fresh instrument-specific completed-candle validation. No signal is READY FOR USER REVIEW. No order submitted.
