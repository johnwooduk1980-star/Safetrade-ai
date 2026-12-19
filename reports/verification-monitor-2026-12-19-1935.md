# SAFETRADE verification monitor — 2026-12-19 19:35 UTC

## Decision

**DATA REJECTED / NO-GO / NO TRADE.** This was a discrete read-only verification and source-discovery check. No order, broker action, deployment, merge, production-state read/write or live paper-account access occurred. No new market-data file was accepted.

## Repository and CI

- Research branch: `v64-reproducible-market-audit`
- Observed branch HEAD before this report: `6d3ce4098cb142835865927aaeb289653322341b`.
- Last completed V64 run: [50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), head `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`, completed-successful on 2026-12-18. One Ubuntu job; the independent indicator/FX regression step logged **25 tests passed**. The audit and artifact-upload steps completed.
- Artifact: [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473), ZIP SHA-256 `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`.
- This is not CI evidence for current HEAD `6d3ce4098cb142835865927aaeb289653322341b`. No workflow run or status check was returned for current HEAD. This report-only commit does not modify an audit workflow input and is not represented as a test run.

## Latest V64 artifact inspection

The artifact was downloaded and its archive digest independently recomputed; the digest matched GitHub's artifact metadata. It contains the adjusted and unadjusted Yahoo source CSVs, per-row observations and exclusions, missing-session report, indicator comparison, production reconciliation, equity curves and trade ledger.

Provider for all four instruments: Yahoo Finance via yfinance, 10-year daily requests, adjusted and unadjusted variants, corporate-action fields requested. The source CSV hashes below are from the artifact's manifest. These are two Yahoo variants, **not independent providers**.

| Instrument | Adjusted rows | Unadjusted rows | Adjusted SHA-256 | Unadjusted SHA-256 |
|---|---:|---:|---|---|
| VUSA.L | 2,524 | 2,524 | `5473d2df926c5ceafee900d529819981ba9e05a5fe15858bd8d21fc1e753fa39` | `5b017abe8ff67a3a881eabb93b7dfbe55410685950757a3365bfaebded5adaa5` |
| VUAG.L | 1,920 | 1,920 | `9dc9a055398fc50a53a891f63ba121e2f0654ed6a36f8fad5399e6bc405a0bec` | `7551f683eba3c29d3d005e728f0a249ca96a6f7f3b75357a96a22f6814eb4d8d` |
| MSFT | 2,513 | 2,513 | `c3cc95806d46526414d5f3aa6c0721bb4841f6b23d37f1c94fd45555f72e42a2` | `4dc6222d00be834810fbd9e3c419ce1bdadacc9cb7ebdb5e474628c29da3ee13` |
| AAPL | 2,513 | 2,513 | `9881a51bf6e9d3a7a52a141a3e7c39a7731fcc22869a7e6eeb0f2ec5ae617ae3` | `d671b4333dcca60a3b2078de0714794dc107231f957b101615377955510a36a6` |

Download completion timestamps were recorded in the manifest on 2026-12-18 08:33 UTC. The adjusted/unadjusted downloads were sequential requests to the same provider; they do not establish independent provenance.

### London ETF row and calendar exceptions

Both XLON source variants omit the same expected sessions:

- 2025-10-24 — absent in adjusted and unadjusted VUSA.L and VUAG.L.
- 2026-03-06 — absent in adjusted and unadjusted VUSA.L and VUAG.L.
- 2026-12-17 — absent in adjusted and unadjusted VUSA.L and VUAG.L.

The 2026-12-18 bars were present in the source pull but incomplete at the 08:33 UTC capture and were correctly excluded. These missing dates must not be assumed to be exchange holidays; they remain unresolved source omissions pending independent venue records.

- VUSA.L: 36 material OHLC range inversions; all 36 also occur in the unadjusted Yahoo variant. Two of the 36 have a same-session dividend field, but the unadjusted rows are also invalid, so corporate action is not established as the cause. The other 34 have no same-session dividend/split field. All 36 remain invalid and excluded.
- VUAG.L: 161 material OHLC range inversions; all 161 also occur in the unadjusted Yahoo variant, with no same-session corporate-action field. They remain invalid and excluded.
- VUAG.L volume: 45 zero-volume rows and one row with volume 1. These remain flagged, not automatically removed; independent exchange-volume confirmation is absent.
- VUSA.L volume: no zero/low-volume rows in this artifact.
- The exclusions also include one incomplete 2026-12-18 candle for each London ETF: 37 VUSA exclusions = 36 invalid + 1 incomplete; 162 VUAG exclusions = 161 invalid + 1 incomplete.

Because the same material OHLC inversions are present in adjusted and unadjusted Yahoo variants, the adjustment transformation alone is not causal. The available evidence supports classifying them as unresolved Yahoo/source OHLC invalidity, not as proven corporate-action adjustments. No values were repaired or interpolated.

### Indicators and ledger

- The artifact records 25 indicator/reference/FX regression tests passed. EMA, RSI, ATR and ADX matched the separately coded recurrence reference on the compared eligible rows (2,474 VUSA; 1,745 VUAG; 2,500 each MSFT and AAPL).
- Production ATR remains a rolling SMA; the reference separately reports canonical Wilder ATR. RSI remains NaN when average loss is zero (including all-gain and flat fixtures). These are documented method behaviours, not evidence that invalid source bars are acceptable.
- The dated research ledger reconciles the fields exposed by `bot._simulate_backtest` and `bot.run_backtest` across 20 instrument/segment rows: trade count, fee-inclusive net P&L sequence, equity curve, ending equity and drawdown match. The production API still does not expose exact per-trade execution dates or itemised fee components; ledger date/fee reconciliation is therefore not fully independent.
- USD/GBP exact timestamp matching at the eligible US session close remains unproven. The artifact explicitly blocks GBP-denominated MSFT/AAPL accounting until this is supplied.
- No three chronological OOS windows, 0.10%/0.25%/0.50% per-side cost sweep, documented spread/slippage or matching-cost buy-and-hold comparison was run. Do not treat the single frozen OOS segment as satisfying those gates.

## Independent source acquisition

### AAPL/MSFT and HF Market Data

No raw AAPL/MSFT files were obtained from HF Market Data. Its public project README states that the hosted application was removed from its cluster on 2026-09-04 and that the old `hfmarketdata.io` URL is out of service; the repository source is not public. The old indexed API example is not proof of a functioning endpoint or of the adjustment basis of any actual file. No hashes, row counts or retrieval timestamps are claimed for HF data.

- Provider status evidence: https://git.spboucher.ai/hfmarketdata (README says service URL is out of service; source access on request).
- Market History offers no-key daily US-stock downloads for only the latest two years; longer/full-history access requires an account/key and paid bars. That window does not cover the frozen 2023-12-08 US OOS boundary, so it is only a partial cross-check and was not accepted as a full-history replacement: https://getmarkethistory.com/docs/guides/download-historical-price-data/.
- No user account was created, no trial or paid service was used, and no credentials were requested.

### London ETF alternatives

No genuinely independent free full-history VUSA.L/VUAG.L OHLCV feed was secured.

- EODData's LSE download requires free registration and says historical data up to 30 years can be purchased; no account was created: https://www.eoddata.com/download.aspx?e=LSE.
- FT/Markit Digital's VUSA historical page is limited to one year at a time and does not establish full-history OHLCV for both ETFs: https://markets.ft.markitdigital.com/data/etfs/tearsheet/historical?s=VUSA%3ALSE%3AGBP.
- Vanguard's VUAG fund page provides a historical price/NAV-like series, not the daily traded OHLC and volume required to adjudicate bar-range anomalies: https://www.vanguard.co.uk/uk-fund-directory/product/etf/equity/9694/sp-500-ucits.
- LSEG/London Stock Exchange EOD OHLCV products require paid/subscription access or historical purchase: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products.

## Remaining gates and safeguards

- Independent raw AAPL/MSFT history and independent full-history VUSA.L/VUAG.L OHLCV: **not obtained**.
- Disputed ETF rows and all three missing XLON sessions: **unresolved**.
- Exact-close USD/GBP observations: **not obtained**.
- Production execution dates and itemised fee components: **not independently exposed/reconciled**.
- Fresh V64 CI at current branch HEAD: **not evidenced**.
- PR #7 remains open and draft, head `6c9046111b04f31a73f001e560f01effb2c40e00`; no merge/deploy. Its last observed push/PR CI is historical (2026-12-07), not fresh.
- Main and PR feature branches currently report `protected=false` in branch metadata. No protection settings were changed.
- Dependency audit in the last PR CI run reported “No known vulnerabilities found”; the repository's current Dependabot/code-scanning alert state could not be read through the available GitHub API connection.
- AWS remains design/research only; no AWS resources or controls are configured or verified.
- The real Streamlit Community Cloud paper-account export remains outstanding. Protected production `paper_state.json` was not accessed. Approved settings remain 0.5% risk/trade, 1% daily loss, 20% max position fraction and 5% max drawdown. V24 remains rejected.

**Overall: NO-GO / NO TRADE.** No instrument is READY FOR USER REVIEW. No signal or order was generated or submitted.
