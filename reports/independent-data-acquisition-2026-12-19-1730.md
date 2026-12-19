# SAFETRADE monitor addendum — 2026-12-19 17:30 UTC

## Decision

**DATA REJECTED / NO-GO / NO TRADE.** No actual HF Market Data raw AAPL/MSFT files were retrieved in this check. No independent full-history VUSA.L/VUAG.L dataset was obtained. No source file was repaired, interpolated or silently dropped. The frozen V64 out-of-sample boundaries remain unchanged.

## HF Market Data: service availability

The public HF Market Data repository README explicitly states that the `hfmarketdata.io` application was removed from its hosting cluster on **2026-09-04**, with its processes stopped and node copy deleted. It calls the repository the project's source of truth. This is stronger operational evidence than the older landing-page/search snippet advertising a keyless API. The API endpoint probes made during this check did not return data. Therefore the old example endpoint is not a functioning download route and must not be treated as a source.

Provider status evidence:
- https://git.spboucher.ai/hfmarketdata
- README lines 30–31 record the withdrawal date; lines 97–107 describe the former keyless API.
- The repository itself is public for README/statistics, but source access is on request; no access request was made.

**Result:** AAPL and MSFT HF Market Data raw files: not obtained; no hashes, row counts, adjustment basis or retrieval timestamps can be claimed.

## London ETF feed search

1. **LSEG / London Stock Exchange Data Shop** is the strongest authoritative source. LSE says its historical products are straight-from-source, unnormalised and include EOD summaries with opening/closing prices, high/low and volume. It offers subscriptions or one-off historical downloads, so the complete feed is not available under the no-purchase constraint. Its free Total Market Volume report is volume-only and cannot replace OHLC. https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products
2. **EODData** offers LSE daily downloads but requires registration for its free EOD services and says up to 30 years of historical data can be purchased. No registration or purchase was made. https://www.eoddata.com/download.aspx?e=LSE
3. **London Strategic Edge** advertises daily OHLCV for UK stocks and ETFs, a free key, and a most-recent-ten-years limit; older history requires a paid plan. It is a candidate only if an already-authorised key is available, which is not available in this run. It does not meet the current no-new-account/no-key constraint. https://www.londonstrategicedge.com/free-market-data-api/

No qualifying anonymous, free, full-history London ETF feed was verified. The search did not produce a lawful raw file for either ETF.

## Latest completed V64 workflow evidence

- Branch: `v64-reproducible-market-audit`
- Current branch head: `da2c398e6caee6102c76fee8d3ce4d4ba22c6048` (report-only acquisition investigation commit).
- Latest completed V64 workflow observed: run **50257749856**, run #24, commit `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`, completed **2026-12-18 08:33:26 UTC**, conclusion **success**.
- Workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856
- Artifact: **17209360473**, `safetrade-v64-reproducible-audit`, 2,934,478 bytes, SHA-256 `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`, expires 2027-03-18.
- The current report-only head commit did not trigger V64 because the workflow push filter excludes report paths. No fresh V64 run for `da2c398e...` is claimed. The workflow supports manual dispatch, but the available action interface in this run has no dispatch operation.

The V64 job log confirms 25 indicator/reference/FX tests passed and the historical audit completed. EMA, RSI, ATR and ADX matched the separate recurrence implementation over 2,500 compared rows per instrument with zero reported absolute difference. Fixtures cover all-gain/all-loss/flat, zero denominators, overnight gaps, missing observations, ATR gap handling, OHLC range inversions, currency conversion and exact timestamp FX. Production ATR remains rolling SMA; canonical Wilder ATR is reported separately. RSI with zero average loss remains NaN.

### Existing source evidence — still Yahoo Finance only

The completed workflow used two Yahoo Finance `yfinance` requests per instrument (adjusted and unadjusted). These are not independent providers. The following hashes are useful for reproducing that run, but they do not satisfy the independent-feed gate.

| Instrument | Rows (adjusted/unadjusted) | Quote currency | Unadjusted SHA-256 | Adjusted SHA-256 |
|---|---:|---|---|---|
| VUSA.L | 2,524 / 2,524 | GBP | `5b017abe8ff67a3a881eabb93b7dfbe55410685950757a3365bfaebded5adaa5` | `5473d2df926c5ceafee900d529819981ba9e05a5fe15858bd8d21fc1e753fa39` |
| VUAG.L | 1,920 / 1,920 | GBP | `7551f683eba3c29d3d005e728f0a249ca96a6f7f3b75357a96a22f6814eb4d8d` | `9dc9a055398fc50a53a891f63ba121e2f0654ed6a36f8fad5399e6bc405a0bec` |
| MSFT | 2,513 / 2,513 | USD | `4dc6222d00be834810fbd9e3c419ce1bdadacc9cb7ebdb5e474628c29da3ee13` | `c3cc95806d46526414d5f3aa6c0721bb4841f6b23d37f1c94fd45555f72e42a2` |
| AAPL | 2,513 / 2,513 | USD | `d671b4333dcca60a3b2078de0714794dc107231f957b101615377955510a36a6` | `9881a51bf6e9d3a7a52a141a3e7c39a7731fcc22869a7e6eeb0f2ec5ae617ae3` |

Download timestamps are recorded in workflow run 50257749856's job log (2026-12-18 08:33 UTC). No new download occurred in this check.

### London exceptions from that run

- VUSA.L: XLON expected sessions 2,527; observed 2,524. Missing dates: **2025-10-24, 2026-03-06, 2026-12-17**. 36 finite OHLC range inversions occur in both adjusted and unadjusted sources; zero nonfinite rows; zero zero/low-volume rows. 37 excluded rows = 36 invalid OHLC + 1 incomplete exchange-session row.
- VUAG.L: XLON expected sessions 1,923; observed 1,920. Same missing dates: **2025-10-24, 2026-03-06, 2026-12-17**. 161 finite OHLC range inversions occur in both adjusted and unadjusted sources; zero nonfinite rows. Volume: 45 zero-volume rows and one additional row with volume <=1 (46 rows <=1 total). 162 excluded rows = 161 invalid OHLC + 1 incomplete exchange-session row.
- Because the inversions occur in both Yahoo adjusted and unadjusted variants, they are not explained solely by Yahoo's adjustment transformation. Their root cause remains unresolved between upstream/vendor data defects and corporate-action/source handling until independently matched raw rows and corporate-action records are available. They remain invalid; no silent repairs were made.
- Zero/low volume is flagged, not automatically excluded. The 2026-12-17 gap and incomplete final session require source/calendar reconciliation; they must not be assumed to be valid exchange closures.

### US data and FX

MSFT and AAPL each have 2,513 rows and no missing XNYS expected sessions in the last V64 run. The calendar library maps the requested XNAS alias to XNYS; this alias was explicitly regression-tested. This does not make Yahoo an independent source. Exact same-timestamp USD/GBP observations were not established; daily FX candles do not prove the required US close alignment. USD-to-GBP authorization remains blocked.

### Trade-ledger reconciliation limitation

The V64 run confirms custom-ledger versus `bot._simulate_backtest` agreement for trade counts, fee-inclusive net P&L, ending equity and drawdown on reported segments. The production API does **not** expose per-trade execution dates or a separate fee breakdown. The ledger's dates align to production equity-curve sessions, but exact production entry/exit-date equality cannot be independently certified. The default `bot.run_backtest` 70/30 split also differs from frozen V64 OOS starts; the audit keeps frozen OOS dates separately rather than substituting the dynamic split. This remains a reconciliation limitation, not a pass.

## PR #7 and revisioned-store CI

- PR #7 remains **open and draft**, head `6c9046111b04f31a73f001e560f01effb2c40e00`; no merge/deploy.
- Latest observed push and pull_request workflow runs for that head are from 2026-12-07 and completed successfully.
- Completed platform matrix: Ubuntu, Windows and macOS all successful. Each platform log shows 26 revisioned JSON-store tests, 23 signed-manifest/S3 tests, and 9 PaperBroker/dashboard integration tests plus 4 subtests. No platform is marked passed on queued or incomplete evidence.
- This is historical completed evidence; no fresh PR workflow run was observed on 2026-12-19.
- PR description still explicitly says AWS bucket policy, versioning, encryption, IAM roles, retention, automated schedule and real restore are not configured. AWS remains design-only; no credentials/account access.

## Security and protected state

- V64 branch protection is disabled (GitHub branch metadata: `protected=false`).
- Main branch protection read was denied by GitHub API 403 for the connected integration; do not infer a new status from that failed request. Previously recorded disabled state remains unmodified.
- Dependabot/code-scanning alert endpoints were not accessible via the available GitHub read interface; scanning status is unverified in this check.
- No AWS resources were configured or verified.
- No access to the protected Streamlit Community Cloud `paper_state.json`; no read, reset, write, deployment, broker action or order was attempted.
- Approved risk settings remain 0.5% risk/trade, 1% daily loss limit, 20% max position fraction and 5% max drawdown. V24 remains rejected.

## Gate status

**NO TRADE.** Independent raw data, London full-history data, disputed-row resolution, exact-close USD/GBP observations and exact production execution-date reconciliation remain unresolved. No fresh completed-candle signal is authorised. No multi-cost/OOS profitability audit was rerun because the prerequisite data gates are not satisfied.
