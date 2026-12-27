# SAFETRADE hourly verification checkpoint — 2026-12-27 05:39 UTC

## Decision
OVERALL NO-GO / NO TRADE. This is a discrete check, not continuous execution. Research-only. No orders, broker access, production account access, merge, deployment, or production configuration change.

## Fresh public-source lookups (2026-12-27)
### US historical bars
- Market History's public guide confirms a no-key daily endpoint for a requested date range within the latest two years, one dated request per IP every 30 seconds: https://getmarkethistory.com/docs/guides/download-historical-price-data
- US coverage confirms the dataset is consolidated US exchange tape; raw as-traded bars are retained, with split-only and split+dividend adjustments applied on request: https://getmarkethistory.com/docs/coverage
- Its current public sample shows AAPL daily bars through 2026-12-24 and coverage from 2016-01-01: https://getmarkethistory.com/explore/
- Full-history access beyond the no-key two-year daily range requires account/key or paid access. No account, key, trial or purchase was created.
- Attempted direct no-key AAPL download via web retrieval and Python URL retrieval. Web retrieval returned inaccessible/internal error; container request failed DNS resolution (Temporary failure in name resolution). No raw response, rows, download timestamp or SHA-256 were obtained. This is a retrieval-path failure in this run, not evidence that the provider is offline.
- This source is not sufficient by itself for the complete frozen V64 2016–2026 audit without a paid/keyed full-history route. Continue to respect the no-purchase/no-account boundary.

### FX candidate
- Dukascopy documents free historical export of bid/ask FX quotes: https://www.dukascopy.com/api/data/get/historical-data-export
- The public dukascopy-node documentation describes tick-level bid/ask with millisecond UTC timestamps and no account/key requirement for the downloader: https://www.dukascopy-node.app/downloading-tick-data
- GBPUSD ticks could be inverted to USDGBP (inverse bid = 1/GBPUSD ask; inverse ask = 1/GBPUSD bid), but no tick file was retrieved or hashed in this run. Only an observation at the exact eligible asset close timestamp can satisfy the existing production selector; a nearest-minute or daily bar is not accepted. This remains a candidate, not verified FX evidence.

### London sessions
- LSE says it generally operates each weekday except recognised English/Welsh public and bank holidays: https://www.londonstockexchange.com/en/resources/markets-products/business-days
- Exchange-calendar lookup identifies 24 October 2025 and 6 March 2026 as normal XLON sessions: https://marketcalendars.com/markets/lse/2025-10-24 and https://marketcalendars.com/markets/lse/2026-03-06
- 18 and 21 December 2026 are weekdays and are not listed as LSE holidays in the current business-day calendar. All four dates remain missing from both VUSA.L and VUAG.L vendor downloads and require instrument-level independent tape reconciliation; no bars are invented.

## V64 artifact inspection — corrected evidence
Downloaded and inspected both the original user-referenced artifact and the newer V64 artifact:
- Original workflow 47863153265 / artifact 16079447798 ZIP SHA-256: 8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53.
- Newer completed workflow 51534174718 / artifact 17746058043 ZIP SHA-256: f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc.
- Newer artifact generated 2026-12-24 07:16:44 UTC on branch v64-reproducible-market-audit, code commit 3e0ef3ba10217088a88f9bdef9377e4686edc098. Its reproducible-audit job completed successfully; all listed job steps completed successfully.
- The newer artifact adds source manifests, normalized source-file hashes, download start/completion timestamps, excluded-row detail, calendar reconciliation, missing-session CSV, native-currency segment summaries, indicator comparisons, edge-case notes and production reconciliation.

### Source manifest and normalized CSV SHA-256
Provider for all four: Yahoo Finance via yfinance, 10-year daily adjusted and unadjusted requests. These are two representations from one provider, not independent sources. Hashes below cover normalized CSV files, not original HTTP response bytes; yfinance did not expose original payload bytes.

| Instrument | Quote currency | Source rows (adjusted/unadjusted) | Download completion UTC (unadjusted / adjusted) | Unadjusted SHA-256 | Adjusted SHA-256 |
|---|---|---:|---|---|---|
| VUSA.L | GBP | 2522 / 2522 | 07:16:28.366522 / 07:16:28.531137 | ac293d91768ebfa5be8f6916848ff01316e097a825c5d3195e53d3518f8e22e5 | 1dd641954cf638658a7e403e2ab7a47207739101041ba12dd3258e63f0720451 |
| VUAG.L | GBP | 1922 / 1922 | 07:16:32.583679 / 07:16:32.687226 | 914e37c96767291f68571228faf993d838a8a5228846f3eb31b3b5c65a2b8590 | 7060bef97ded4cc0948dd3f679fedd49b74c3e53e94ed39c1d97538b2932fc51 |
| MSFT | USD | 2512 / 2512 | 07:16:35.563329 / 07:16:35.735758 | b72c60a3c3abbbc2d7c2e2e05e4cf1319585f9b216556f7dbdca0b3733e5dd4a | a734e9b658fb7775c79984796afdd4670d1fedf38a03eb56203a2eb24a1a21c6 |
| AAPL | USD | 2512 / 2512 | 07:16:39.900001 / 07:16:40.041970 | 75c935054f74973cdfb84e8a5731871de9319d728104349403ca21ec2c1bee3c | 936de7da90f8bf9e0e0545543f25a9d0567e47840c510105bc6115519b54ec74 |

The audit explicitly records raw provider-response SHA-256 as unavailable. Normalized-file hashes do not substitute for raw HTTP payload hashes.

### ETF anomaly reconciliation
- VUSA.L: 2522 source rows; 2526 expected XLON sessions; four missing sessions; 37 excluded rows = 36 material OHLC range inversions plus one non-finite OHLC row. One additional machine-precision-only range inversion was flagged as rounding-only and retained under the stated tolerance. No zero/low-volume rows. The 36 material finite inversions are present in both adjusted and unadjusted source data. Two rows contain same-session dividend metadata, but their unadjusted OHLC is also invalid, so the dividend adjustment is not established as the cause. Current classification: source/vendor OHLC invalid pending independent venue data, not a proven auto-adjust transformation issue.
- VUAG.L: 1922 source rows; 1926 expected XLON sessions; four missing sessions; 162 excluded rows = 161 material OHLC range inversions plus one non-finite OHLC row. All 161 material inversions also exist in unadjusted source rows with no same-session corporate action. 45 zero-volume rows and one volume=1 row (46 rows with volume <=1) are flagged but not automatically excluded. Whether these represent genuine illiquidity or vendor volume defects remains unresolved pending exchange data.
- Missing XLON sessions for both ETFs: 2025-10-24, 2026-03-06, 2026-12-18, 2026-12-21. No duplicates are recorded in the calendar reconciliation. No interpolation or silent repair. Source-observation and excluded-row CSVs retain the raw and adjusted observations and reason fields.
- MSFT and AAPL each have 2512 source rows and zero excluded OHLC rows in this vendor artifact; they are still not independently verified.

## Indicators and edge cases
The artifact reports separate reference recurrences for EMA, RSI and ADX, with zero numerical difference across all compared rows for all four instruments. Production ATR is a simple rolling SMA of true range; canonical Wilder ATR is separately output and is not substituted into strategy results. Production RSI returns NaN when average loss is zero, so all-gain and flat fixtures remain NaN; all-loss fixture returns 0 after the first valid change. Zero true range yields ATR=0 and ADX=NaN; overnight gaps are included in true range. FX fixtures require one exact timezone-aware timestamp match.
The reference implementation is a separate implementation, but exact numerical equality alone does not prove canonical correctness; fixture coverage and the documented edge semantics remain part of the release review.

## Production ledger reconciliation
The newer audit directly compared custom ledger output with production backtest outputs for 20 instrument/segment combinations (full, frozen train, frozen OOS, dynamic train, dynamic test):
- Trade counts, per-trade net P&L sequence, ending equity and maximum drawdown match for all 20 comparisons.
- Ledger calculates entry/exit fee totals from fills and unchanged cost configuration; production bot._simulate_backtest does not expose fee breakdown or per-trade execution dates. Therefore fee arithmetic is reconciled against fee-inclusive production net P&L, but production fee totals and execution dates cannot be independently compared field-for-field.
- bot.run_backtest keeps its dynamic 70/30 split, which does not match the frozen original OOS start for VUSA.L and VUAG.L. Frozen OOS is separately run via _simulate_backtest; dynamic train/test is also separately reconciled. Do not substitute dynamic dates for frozen dates.
- USD results remain native USD, not GBP; no GBP conversion is authorized without exact timestamp FX.

## Separate instrument statuses
| Instrument | Frozen OOS start | Frozen OOS trade count | Data status |
|---|---|---:|---|
| VUSA.L | 2023-12-12 | 63 | DATA REJECTED — vendor OHLC anomalies and missing sessions |
| VUAG.L | 2024-09-04 | 36 | DATA REJECTED — vendor OHLC anomalies, zero/low volume and missing sessions |
| MSFT | 2023-12-08 | 32 | DATA REJECTED for full audit — no independent full-history source or exact-close FX |
| AAPL | 2023-12-08 | 45 | DATA REJECTED for full audit — no independent full-history source or exact-close FX |

These are research run counts only, not profitability findings. The artifact uses 0.10% per-side cost only. Three chronological OOS folds, 0.25% and 0.50% costs, documented spread/slippage, and matched-cost buy-and-hold comparisons have not been completed because the data/FX gates remain unresolved.

## GitHub CI and PR state
- V64 workflow 51534174718: completed success; reproducible-audit job ID 159267378918; artifact 17746058043.
- PR #7: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7 — open, draft, unmerged; head a71b1075aaccad6b39153c539b4cac4cbb25b1aa.
- PR #7 pull_request workflow 51599289520: completed success. Actual log: revisioned-store 26 tests; state-persistence 2 passed; S3 adapter 14 passed; signed-manifest 9 passed; dashboard/PaperBroker 9 tests and 4 subtests passed; compile succeeded.
- PR #7 push workflow 51599282649: overall failure because macOS matrix job was cancelled; Ubuntu and Windows jobs completed success. Separate S3 integration workflow 51599282749 completed success.
- PR #7 S3 integration pull_request workflow 51599289469: OSV pip-audit reported no known vulnerabilities; Pillow CVE fixture 2 passed; full suite 64 passed and 4 subtests passed; compilation succeeded.
- Revisioned state-store matrix 51599289455: Ubuntu job 160881853809 passed (26 revisioned-store tests; 23 signed-manifest/S3 tests; 9 dashboard/PaperBroker tests, 4 subtests); Windows job 160881855136 passed (26 revisioned-store tests, 2 skipped; 23 signed-manifest/S3 tests; 9 dashboard/PaperBroker tests, 4 subtests); macOS job 160881852864 cancelled — NOT PASSED.
- No V64 workflow was triggered by the prior documentation-only commit 7972a42b365bb84983a97161ef5654ef051aea29. No code changes or reruns were made in this check.
- Main/feature branch protection was previously reported disabled; this run's connected repository metadata does not expose protection state, so it was not independently reverified. Dependabot/code-scanning alert status likewise remains unverified; OSV scan above is limited to that PR workflow.

## Remaining blockers
1. Independent full-period AAPL/MSFT OHLC payload retrieval and hashes; no-key Market History only permits two years, and DNS retrieval failed in this run.
2. Independent full-history VUSA.L/VUAG.L OHLC; official LSE historical datasets are available through one-off purchase/subscription or ongoing subscription, neither acquired.
3. Every disputed ETF OHLC row, zero/low volume interpretation and missing session must be reconciled against independent venue data.
4. Exact eligible US-close USD/GBP quote observations and currency conversion; Dukascopy tick history is a candidate but has not been downloaded or aligned.
5. Production fee breakdown and execution dates are not exposed by the current simulation API for direct field-for-field comparison.
6. Complete three-fold OOS/multi-cost/spread-slippage/buy-and-hold audit remains blocked.
7. macOS CI cancelled.
8. Protected Streamlit Community Cloud paper-account export remains outstanding; do not read or write live paper_state.json.
9. AWS bucket controls, separate roles, signing key custody, retention and real restore remain design-only; no AWS resources or credentials used.

## Safety
- No orders, broker integration, live trading, deployment, merge, production config change, or paper-account access.
- Protected £50 paper account and live paper_state.json untouched.
- Approved risk settings unchanged: 0.5% risk/trade, 1% daily loss limit, 20% max position, 5% max drawdown.
- V24 remains rejected; strategy parameters unchanged.
- Overall DATA REJECTED / NO-GO / NO TRADE. Never submit any order autonomously.
