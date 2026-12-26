# SAFETRADE hourly verification — 2026-12-26 14:37 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** This is a research-only status report. No source strategy, production configuration, broker, Trading 212 account, Streamlit Community Cloud paper account, or live `paper_state.json` was accessed or changed. No order or signal was enabled. No live market-data feed was successfully retrieved in this check.

## V64 audit artifact: current inspection

- Prior V64 workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265 (completed success 2026-12-07; artifact 16079447798).
- Newer V64 run: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718 (completed success 2026-12-24 07:16 UTC; audited commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`; job `reproducible-audit` succeeded).
- Newer artifact: ID `17746058043`, 2,942,290 bytes, created 2026-12-24 07:16:45 UTC. GitHub digest and downloaded ZIP SHA-256 both `f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`.
- The ZIP was downloaded and inspected in this run. It contains 25 files including source observations, adjusted/unadjusted CSVs, excluded-row CSVs, `audit.json`, calendar exceptions, indicator comparisons, production ledger reconciliation, and segment summary.
- Current branch head at inspection: `574787c845a281b4e8a501f215fbab7e6f012ccc` (reporting commit dated 2026-12-26 13:34:28 UTC). No push or pull_request workflow was returned for this exact head; the successful V64 workflow above is for its earlier code commit. No code changes or CI rerun were made in this check.

## Provenance and data integrity

The V64 artifact still sources all four instruments from **Yahoo Finance via yfinance**. Its per-file SHA-256 hashes are hashes of normalized CSV serialisations, not original provider response bytes. The manifest explicitly records raw provider payload hashes as unavailable. Therefore these are useful reproducibility hashes, but not independent-source evidence.

| Instrument | Provider rows | Quote currency | Normalized adjusted CSV SHA-256 | Normalized unadjusted CSV SHA-256 |
|---|---:|---|---|---|
| VUSA.L | 2,522 | GBP | `1dd641954cf638658a7e403e2ab7a47207739101041ba12dd3258e63f0720451` | `ac293d91768ebfa5be8f6916848ff01316e097a825c5d3195e53d3518f8e22e5` |
| VUAG.L | 1,922 | GBP | `7060bef97ded4cc0948dd3f679fedd49b74c3e53e94ed39c1d97538b2932fc51` | `914e37c96767291f68571228faf993d838a8a5228846f3eb31b3b5c65a2b8590` |
| MSFT | 2,512 | USD | `a734e9b658fb7775c79984796afdd4670d1fedf38a03eb56203a2eb24a1a21c6` | `b72c60a3c3abbbc2d7c2e2e05e4cf1319585f9b216556f7dbdca0b3733e5dd4a` |
| AAPL | 2,512 | USD | `936de7da90f8bf9e0e0545543f25a9d0567e47840c510105bc6115519b54ec74` | `75c935054f74973cdfb84e8a5731871de9319d728104349403ca21ec2c1bee3c` |

Retrieval timestamps recorded in the artifact are 2026-12-24 UTC. Raw provider payload hashes remain null; do not represent normalized CSV hashes as provider-response hashes.

## XLON session and OHLC exceptions

The artifact's XLON calendar reconciliation identifies these dates absent from both adjusted and unadjusted Yahoo-derived ETF datasets:

- 2025-10-24
- 2026-03-06
- 2026-12-18
- 2026-12-21

They are **vendor-source absences on dates the audit calendar marks as expected sessions**, not independently proven exchange-wide missing sessions. The first two were previously disputed; the latter two are newly included. Exchange primary-source trade/official data is still needed to decide whether any are vendor omissions or actual instrument non-trading days.

- **VUSA.L:** 37 excluded rows: 36 material finite OHLC range inversions plus one non-finite/missing OHLC row dated 2026-12-23. All material inversion rows are invalid in both adjusted and unadjusted provider downloads. Two rows have a same-session corporate-action field, but the unadjusted bars are also invalid; that does not establish corporate action as the cause. The remaining material rows have no same-session action recorded. One separate machine-precision-only range-rounding observation is retained unchanged under the documented tolerance. No zero/low-volume flags.
- **VUAG.L:** 162 excluded rows: 161 material finite OHLC range inversions plus one non-finite/missing OHLC row dated 2026-12-23. The 161 material rows are invalid in both adjusted and unadjusted provider downloads; no same-session action is recorded as the cause. In addition, 46 observations have volume <= 1 (45 zero, one volume 1); these remain flagged, not automatically excluded. Venue-level volume corroboration is outstanding.
- The row-level exceptions and reason fields are preserved in `VUSA_L-excluded-rows.csv` and `VUAG_L-excluded-rows.csv` inside artifact 17746058043. No values were interpolated or repaired.
- MSFT and AAPL each have 2,512 observed expected sessions in the XNAS calendar used by the audit, no duplicates or OHLC exclusions in this provider dataset. This does not establish independent sourcing.

## Indicator verification

The 2026-12-24 V64 job ran the reference indicator/FX regression step successfully. `research/v64_audit_reference.py` implements EMA, RSI and ADX recurrences separately from pandas `ewm`; the artifact reports zero maximum absolute difference on valid overlapping rows for EMA fast/slow/trend, RSI, ATR and ADX across all four symbols. This is same-data formula verification, not independent market-data verification.

Edge-case contract recorded by the artifact:
- All-gain RSI remains NaN because production maps zero average loss to NaN.
- All-loss RSI becomes 0 after the first valid change.
- Flat-series RSI remains NaN because both smoothed gain and loss are zero.
- Zero true range produces ATR 0 and ADX NaN.
- Overnight gap is included in true range via previous close.
- Production ATR is a rolling SMA of true range; canonical Wilder ATR is calculated separately and is not substituted into the strategy.
- FX requires exactly one timezone-aware observation at the same asset timestamp.

The fixture suite is present and its regression step completed successfully, but this does not clear the overall indicator gate while the market data remains Yahoo-derived and the intended NaN edge behaviour is not independently approved as a trading convention.

## Trade-ledger reconciliation

The artifact reports 20 instrument/segment rows (full, frozen train, frozen OOS, and dynamic `run_backtest` train/test for each instrument). In all 20 rows, custom-ledger and production trade counts, fee-inclusive net trade P&L sequence, equity curve/ending equity and maximum drawdown match within the audit's checks. Fee totals are independently reconstructed from ledger fills and unchanged configuration.

Important limitation: `bot._simulate_backtest` / production API does not expose per-trade execution dates or a separate production fee breakdown. The audit verifies ledger event dates are production equity-curve sessions, but cannot certify direct per-trade execution-date parity against a production trace. Therefore the full detailed ledger gate remains **partially unresolved**, despite the matching aggregate and per-trade P&L checks.

Frozen OOS starts remain unchanged: VUSA.L 2023-12-12; VUAG.L 2024-09-04; MSFT 2023-12-08; AAPL 2023-12-08. The artifact also records the default dynamic 70/30 `run_backtest` splits separately; those do not replace the frozen OOS periods.

## FX and currency

VUSA.L and VUAG.L metadata reports GBP. MSFT and AAPL metadata reports USD. The production FX selector now requires exactly one timezone-aware FX timestamp equal to the asset timestamp and rejects prior-session, future, duplicate, or naive observations. The available 10-year daily FX bars do not independently establish exact eligible US market-close timestamps. MSFT/AAPL GBP conversion is therefore blocked. Do not infer FX synchronisation from daily candles or hourly bar-start labels.

No independent provider metadata was obtained to establish GBP/GBp/GBX/GBXP scale across a second source. Do not apply any pence scaling to the current source files without authoritative metadata.

## Current independent data-provider check

- HF Market Data currently advertises keyless access and daily stock/ETF/FX data, with example AAPL daily-bar endpoints: https://www.hfmarketdata.io/ . However, the live API URL and site open both failed in this run, and direct container retrieval failed DNS resolution. No OHLC payload, retrieval timestamp, row count, or SHA-256 was produced.
- The official LSE Data Shop catalogue states that source historical datasets (including EOD summaries with OHLC and volume) are available by one-off purchase or subscription. Its free T+1 total-market-volume report is volume corroboration, not complete daily OHLC: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products and https://marketdata.londonstockexchange.com/historical-home . No account, trial, or purchase was made.
- No synchronised timestamped USD/GBP observations were retrieved.

Consequently, **all four independent instrument datasets remain DATA REJECTED** for the requested four-instrument verification. The current Yahoo-derived V64 results are not a substitute.

## PR #7, CI and security scan

PR #7 remains open, draft, not merged. Head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7

Latest inspected runs for that head:
- Push matrix run 51599282649: Ubuntu and Windows jobs completed successfully; macOS job was **cancelled**, so the matrix conclusion is failure and macOS is not passed.
- Pull-request matrix run 51599289455: Ubuntu and Windows completed successfully; macOS was **cancelled**.
- S3 integration push 51599282749 and pull_request 51599289469 completed successfully.
- PR persistence/backup workflow 51599289520 completed successfully. Its log reports 9 dashboard/PaperBroker tests passed, including duplicate-candle idempotency, intraday stop fill, overnight gap fill, prior-close exit precedence, invalid OHLC rejection, same-session entry/stop, cash/fee and ledger reconciliation.
- The Ubuntu matrix log reports 26 revisioned JSON store tests passed, 23 signed-manifest/S3 tests passed, and 9 dashboard/PaperBroker tests passed (4 subtests). Windows shows successful completion of those same test steps. macOS has no completed test evidence.
- The S3 integration log reports `pip-audit -r requirements.txt --vulnerability-service osv`: “No known vulnerabilities found”; Pillow CVE regression 2 passed; full suite 64 passed, 4 subtests passed. This is the result of that specific 2026-12-24 run, not a guarantee of ongoing security.

PR #7's own description says the S3 integration remains opt-in; AWS bucket policy, versioning, encryption, IAM, lifecycle/Object Lock, automated schedule, and real restore have not been configured or verified. No AWS credentials or account access were used.

## Repository controls and protected state

- A fresh branch-protection API read returned HTTP 403 (the connected GitHub integration lacks access to the administration endpoint). The prior inspection recorded protection disabled; this run cannot independently refresh that state. No settings were changed.
- Main/feature branch protection therefore remains a governance blocker; no claim is made that it is enabled.
- The Streamlit Community Cloud export remains outstanding. No live `paper_state.json` was read, reset, overwritten, or modified.
- Keep approved risk settings unchanged: 0.5% risk/trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown. V24 remains rejected.

## Final gate

VUSA.L, VUAG.L, MSFT and AAPL: **DATA REJECTED** for independent verification. Outstanding blockers are independent lawful OHLC feeds, row-level external confirmation of ETF anomalies and missing XLON sessions, exact timestamp USD/GBP, independent currency scale confirmation, and direct production execution-date trace. The required 0.10% / 0.25% / 0.50% per-side and matching buy-and-hold audit was not authorised by the data gate and was not run.

**NO-GO / NO TRADE.** No READY FOR USER REVIEW alert is permitted. Preserve all paper-only restrictions; do not submit any order.
