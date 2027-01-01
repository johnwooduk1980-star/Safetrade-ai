# SAFETRADE monitor — 2027-01-01 11:33 UTC

## Scope and safety
Discrete monitor check. Research/paper-only. No broker calls, orders, Trading 212 access, AWS account access, deployment, merge, or production `paper_state.json` access/write. Approved risk settings unchanged: 0.5% risk/trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown. V24 remains rejected.

## V64 audit artifact inspection
- Inspected [workflow 51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), job `159267378918`, commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`, completed 2026-12-24. All 11 workflow steps completed successfully.
- Downloaded artifact `17746058043` (25 files; 15,135,516 uncompressed bytes). ZIP SHA-256: `f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`.
- The artifact includes adjusted/unadjusted normalized source CSVs, source-observation CSVs, excluded-row CSVs, missing expected sessions, indicator comparisons, trade ledger, equity curves, segment summaries, production reconciliation and audit JSON.
- Download timestamps: 2026-12-24 07:16:27–07:16:40 UTC (per instrument; detailed per-file timestamps in audit.json). Source interval 10 years, daily. Provider: Yahoo Finance via yfinance.
- The provider's raw HTTP payload bytes were not exposed by yfinance; raw provider payload SHA-256 values are null. The per-file SHA-256 values are for normalized CSV serialization, not raw vendor response bytes. Artifact ZIP hash above is exact.

### Row-level data findings
- VUSA.L: 2,522 source rows; 37 excluded OHLC rows (36 material finite range inversions plus one non-finite row); all 37 occur in both adjusted and unadjusted provider series. Two flagged rows have same-session dividend metadata (2017-06-22 and 2018-09-27), but unadjusted OHLC is also invalid, so corporate action is not established as cause. Remaining rows show no same-session action; source/vendor OHLC invalidity remains the supported classification pending exchange data. No zero/low-volume rows.
- VUAG.L: 1,922 source rows; 162 excluded OHLC rows (161 material finite inversions plus one non-finite); all 162 occur in both adjusted and unadjusted provider series. No same-session dividend/split event is recorded for these rows. There are 45 zero-volume rows and one additional volume<=1 row. All require independent venue-volume confirmation; none has been silently repaired.
- These observations are not explained by adjusted-price transformation alone: the unadjusted provider series is also invalid on the same dates. No independent XLON data is available to determine the correct bar.
- Missing expected XLON sessions in both adjusted and unadjusted files:
  - 2025-10-24
  - 2026-03-06
  - 2026-12-18
  - 2026-12-21
  These are expected-session candidates from the audit calendar and remain missing in both Yahoo-derived series; absence from one vendor is not proof that the exchange had no trades.
- The artifact records 2,522 expected-session observations for VUSA.L against 2,526 expected sessions, and 1,922 for VUAG.L against 1,926. No duplicates were found.
- Exact normalized source CSV SHA-256 values are recorded in audit.json. Raw provider payload hashes are unavailable.

### Indicator validation
- The research reference recurrence is separately implemented in `research/v64_audit_reference.py` (without pandas ewm). EMA, RSI, ATR and ADX comparisons report zero max absolute difference for populated rows across all four instruments.
- Edge fixtures are present: all gains, all losses, flat series, zero true range/denominators, overnight gaps, and FX timestamp matching.
- Explicit method differences: production ATR uses rolling SMA of true range; canonical Wilder ATR is separately reported and is not substituted. Production RSI maps zero average loss to NaN, so all-gain and flat fixtures remain NaN; all-loss fixture is 0 after the first valid change.
- This verifies formula reproducibility/edge handling on the audited data, not data provenance or strategy profitability.

### Production ledger reconciliation
- 20 instrument/segment comparisons (full, frozen train, frozen OOS, dynamic run_backtest train/test for each instrument) are present.
- All 20 report matching trade counts, per-trade net P&L order, equity curves, ending equity, max drawdown and fee arithmetic.
- Production APIs do not expose per-trade execution dates or a separate fee breakdown. The research ledger dates are mapped to production equity-curve sessions, but direct production date-by-date equality cannot be certified. This remains a gate.
- Frozen OOS trade counts in this single split: VUSA.L 63; VUAG.L 36; MSFT 32; AAPL 45. These are descriptive only and not accepted results because source data is rejected.
- The default run_backtest 70/30 dynamic split differs from the preserved frozen OOS start for all four instruments; the audit reports the dynamic split separately and does not replace the frozen date.
- Only one frozen OOS segment and the dynamic 70/30 split are supplied, not the required three chronological OOS periods. Only 0.10% per-side cost is applied; 0.25%, 0.50%, spread/slippage grid and matching-cost buy-and-hold are not complete.

## Independent-source correction: Pubmarks rejected
- [Pubmarks datasets README](https://github.com/Pubmarks/datasets/blob/main/README.md) advertises AAPL/MSFT history, but inspection of [scripts/python/yf/lib/main.py](https://github.com/Pubmarks/datasets/blob/main/scripts/python/yf/lib/main.py) shows the CLI explicitly documents a Yahoo call and invokes its `yf` fetcher. Pubmarks is therefore Yahoo-derived and is NOT an independent source. Its LFS pointer SHA values are not downloaded-payload hashes. AAPL/MSFT data from Pubmarks is rejected for the independent-source gate.
- LSE public quote pages show the 2026-12-31 close and quote currency GBP: [VUSA](https://www.londonstockexchange.com/en/quote/etps/VUSA/vanguard-funds-plc) closed 108.7575 GBP; [VUAG](https://www.londonstockexchange.com/en/quote/etps/VUAG/vanguard-funds-plc) closed 111.46 GBP. These current quote pages do not provide independently reconciled full-history OHLC or resolve historical exceptions.
- No independent full-history equity file or exact timestamp-aligned USD/GBP observation was retrieved. Daily FX bars are not acceptable proof of the exact US session-close rate.

## GitHub CI and draft PRs
- V64 workflow 51534174718 succeeded on commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`; its log confirms 25 artifact files uploaded. It is not a run on the subsequent documentation head.
- A documentation-only provenance erratum was committed to this branch as `10365e826a4b9fcae05b41bfa7a655dc4ecdec58`. No push workflow was returned for this commit; no fresh test pass is claimed.
- PR #7 remains draft at recorded head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`. Workflow 51599282649: Ubuntu, Windows and macOS all completed successfully. Jobs: macOS `162920767420`, Windows `162920769763`, Ubuntu `162920770795`. PR workflow 51599289520 and S3 integration workflow 51599289469 completed successfully. Separate workflow 51599289455 ended `startup_failure` with zero jobs; no pass is claimed for it.
- OSV pip-audit passed in the CI run. GitHub Dependabot alert state and branch protection could not be re-verified with the current connected permissions (previous main-branch protection read returned HTTP 403). No settings changed.
- AWS remains design-only; CI mocks/integration tests do not establish AWS account configuration or real restore readiness.
- PR #19 (dated fee-level ledger) and PR #18 (Wilder indicator/data reconciliation) remain draft; their independent data and production execution-date gates remain open.

## Instrument decisions
- VUSA.L: DATA REJECTED — 37 OHLC exclusions, four missing sessions, no independent history.
- VUAG.L: DATA REJECTED — 162 OHLC exclusions, 45 zero-volume + one <=1 volume, four missing sessions, no independent history.
- MSFT: DATA REJECTED — Yahoo-derived source only; no independently sourced payload or exact aligned FX.
- AAPL: DATA REJECTED — Yahoo-derived source only; no independently sourced payload or exact aligned FX.

## Final gate
**OVERALL NO-GO / NO TRADE.** Do not run profitability acceptance tests until every required independent dataset, row exception, expected session, currency scale and exact FX timestamp is accepted. Remaining execution-date API limitation and missing three-fold/multi-cost/benchmark audit also block readiness. Hosted Streamlit paper-account export remains outstanding and unapproved. Protected production state remains untouched.
