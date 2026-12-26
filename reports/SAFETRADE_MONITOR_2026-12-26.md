# SAFETRADE V64 verification monitor — 2026-12-26

## Disposition

**DATA REJECTED / NO-GO / NO TRADE.** This is a research-only review. No signals or orders were enabled; no production paper-state, credentials, broker, AWS account or hosted Streamlit state was accessed. No strategy settings were changed. V24 remains rejected.

## V64 audit run and artifact

- Branch: `v64-reproducible-market-audit`
- Audited commit: `3e0ef3ba10217088a88f9bdef9377e4686edc098`
- Workflow: [51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718) — completed success, Ubuntu job `159267378918`.
- Artifact: [17746058043](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718/artifacts/17746058043), SHA-256 `f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`.
- The earlier artifact `16079447798` is retained as historical evidence; it is not the latest artifact.
- The latest job log records **25 reference/FX regression tests run** and successful; the corrected historical audit and compile steps completed. This proves the workflow executed, not that the input data are fit for trading.

## Source provenance and data status

All four datasets in this audit remain **Yahoo Finance via yfinance**; adjusted and unadjusted downloads are two transformations from the same vendor, not independent sources. Download completion timestamps below are the actual recorded request times. The audit hashes normalized CSV serializations; the yfinance acquisition path does not expose original HTTP response bytes, so original provider-payload hashes are unavailable.

| Instrument | Quote currency | Adjusted rows | Adjusted download completed UTC | Normalized adjusted CSV SHA-256 | Normalized unadjusted CSV SHA-256 | Disposition |
|---|---|---:|---|---|---|---|
| VUSA.L | GBP | 2,522 | 2026-12-24 07:16:28.531137 | `1dd641954cf638658a7e403e2ab7a47207739101041ba12dd3258e63f0720451` | `ac293d91768ebfa5be8f6916848ff01316e097a825c5d3195e53d3518f8e22e5` | DATA REJECTED |
| VUAG.L | GBP | 1,922 | 2026-12-24 07:16:32.687226 | `7060bef97ded4cc0948dd3f679fedd49b74c3e53e94ed39c1d97538b2932fc51` | `914e37c96767291f68571228faf993d838a8a5228846f3eb31b3b5c65a2b8590` | DATA REJECTED |
| MSFT | USD | 2,512 | 2026-12-24 07:16:35.735758 | `a734e9b658fb7775c79984796afdd4670d1fedf38a03eb56203a2eb24a1a21c6` | `b72c60a3c3abbbc2d7c2e2e05e4cf1319585f9b216556f7dbdca0b3733e5dd4a` | DATA REJECTED |
| AAPL | USD | 2,512 | 2026-12-24 07:16:40.041970 | `936de7da90f8bf9e0e0545543f25a9d0567e47840c510105bc6115519b54ec74` | `75c935054f74973cdfb84e8a5731871de9319d728104349403ca21ec2c1bee3c` | DATA REJECTED |

The ZIP has 25 members, including adjusted/unadjusted CSVs, all-source and excluded-row registers, missing-session list, indicator comparison, equity curves, production-ledger reconciliation and audit JSON. The exact row-level exception dates and values are retained in `VUSA_L-excluded-rows.csv`, `VUAG_L-excluded-rows.csv`, and `all-excluded-rows.csv` in the artifact. No row was silently repaired or removed from the source-observation register.

### London ETF OHLC and volume exceptions

- **VUSA.L:** 37 excluded invalid adjusted OHLC rows: 36 finite range inversions (the previously identified 36) plus one non-finite OHLC row. The corresponding adjusted and unadjusted provider rows are both classified invalid by the audit; this does not establish whether the upstream cause is vendor source data or corporate-action processing. No same-session action attribution is proven. Volume flags: zero 0; volume <=1: 0.
- **VUAG.L:** 162 excluded invalid adjusted OHLC rows: 161 finite range inversions (the previously identified 161) plus one non-finite OHLC row. The audit classifies the corresponding adjusted and unadjusted rows as invalid; cause remains unresolved without a genuinely independent venue feed and authoritative corporate-action records. Volume flags: 45 zero-volume and 1 volume-one observation (46 at <=1). Zero/low volume is flagged, not independently explained.
- These are invalid observations in the provider export; they are not proof of a specific corporate-action or adjustment defect. Retain all raw and adjusted observations and exception rows. Do not interpolate, normalize or drop unresolved rows.

### Expected-session reconciliation

The current XLON calendar reconciliation identifies the following sessions absent from **both** adjusted and unadjusted Yahoo exports for both ETFs:

| Date | Exchange | VUSA.L | VUAG.L |
|---|---|---|---|
| 2025-10-24 | XLON | missing | missing |
| 2026-03-06 | XLON | missing | missing |
| 2026-12-18 | XLON | missing | missing |
| 2026-12-21 | XLON | missing | missing |

VUSA.L: 2,526 expected XLON sessions, 2,522 observed. VUAG.L: 1,926 expected, 1,922 observed. No duplicate dates were recorded. The dated list is also in `missing-expected-sessions.csv`. These four dates remain unexplained vendor/session omissions pending authoritative security/venue evidence.

MSFT and AAPL: the requested XNAS calendar resolves to XNYS in the calendar library; all 2,512 sessions in the observed source range reconcile to that calendar. This is only an internal calendar check on Yahoo data, not independent feed validation.

## Indicator verification

The current branch adds separately coded reference recurrences (not pandas `ewm`) and a 25-test edge/FX regression suite. The artifact reports zero numerical differences between production and the independent recurrence on the eligible rows. Edge expectations documented by the suite include all-gains RSI = NaN (production replaces zero average loss with NaN), all-loss RSI = 0 after the first valid change, flat RSI = NaN, zero true-range ATR = 0 and ADX = NaN, and overnight-gap true range including the previous-close gap.

Production ATR remains a 14-bar rolling SMA of true range. Wilder ATR is separately calculated as a seeded SMA followed by Wilder recursion and is not substituted into strategy results. The audit explicitly records this method difference. Indicator arithmetic is better evidenced, but it does not cure the market-data/FX provenance blockers.

## Trade ledger and backtest reconciliation

The artifact contains 20 reconciliation rows (five segments per instrument). On all four instruments, custom ledger versus `bot._simulate_backtest` and the exposed `bot.run_backtest` fields match for trade counts, fee-inclusive per-trade P&L order, equity curves, ending equity and maximum drawdown. Custom entry/exit fee arithmetic is recorded.

**Remaining reconciliation limitation:** the production APIs do not expose a production per-trade fee breakdown or production entry/exit execution dates. Therefore exact date-by-date production execution matching is not proven; custom-ledger dates cannot be promoted as independently matched production dates. In addition, `run_backtest` retains its dynamic 70/30 split, whose test start differs from each frozen historical OOS boundary. The frozen OOS comparison is separately performed via `_simulate_backtest`; the dynamic split must not be described as the same OOS period.

## Historical metrics — diagnostic only, not performance claims

These single frozen OOS figures are in native quote-currency units, with the existing 0.10% per-side model cost. They are not GBP-converted results for the USD assets and are not admissible profitability claims.

| Instrument | Frozen OOS start | Trades | Net P&L (native) | Ending equity (native) | Fees (native) | Max drawdown |
|---|---|---:|---:|---:|---:|---:|
| VUSA.L | 2023-12-12 | 63 | -90.0876 | 9,909.9124 | 217.5923 | -3.8203% |
| VUAG.L | 2024-09-04 | 36 | -114.3265 | 9,885.6735 | 135.8671 | -3.7075% |
| MSFT | 2023-12-08 | 32 | +67.4483 | 10,067.4483 | 87.6113 | -2.5403% |
| AAPL | 2023-12-08 | 45 | -12.2916 | 9,987.7084 | 103.8925 | -2.4407% |

The audit still has one frozen OOS segment, not three chronological OOS windows; no 0.25%/0.50% per-side reruns, documented spread/slippage or matched-cost buy-and-hold benchmark are established. Do not infer a profitability result.

## Independent provider search and access outcome

New public-source candidates were checked:

- [Market History free daily bars](https://getmarkethistory.com/docs/guides/download-historical-price-data/) documents no-key US daily OHLCV for up to two years. Its [US dataset description](https://getmarkethistory.com/docs/guides/historical-stock-market-data) describes consolidated-tape data and raw/split/dividend adjustment options. This is a useful independent cross-check candidate for recent MSFT/AAPL rows, but it does not provide the required full 10-year history without a key/billed query. A no-key CSV retrieval was attempted in this environment but could not be completed because the runtime could not resolve the provider host; no downloaded file or hash is claimed.
- [Pubmarks public datasets](https://github.com/Pubmarks/datasets) advertises long daily OHLCV series for AAPL and MSFT, but the retrieved README does not identify the upstream data vendor or adjustment methodology. It is not accepted as independent evidence until its provenance and adjustment basis can be established.
- [LSE Data Shop / historical products](https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products) offers source exchange history and one-off historical purchases. The public product information does not provide the complete required no-cost downloadable 10-year VUSA/VUAG OHLCV history; no purchase or account creation was attempted.
- [Morningstar VUSA historical page](https://www.morningstar.com/etfs/xlon/vusa/historical-data) displays only a limited recent daily window in the public page, not the complete history needed for the preserved test period.
- [Alpha Vantage documentation](https://www.alphavantage.co/documentation/) requires a user API key; full daily history is a premium feature. No key, account or trial was requested.

No independent complete four-instrument dataset has been downloaded and accepted. The free US provider is only a partial-window candidate, and no comparable no-account independent London ETF full-history feed has been verified.

## USD/GBP, currency and execution blockers

- VUSA.L/VUAG.L metadata reports GBP, so no FX conversion is applied to those native GBP backtests. This does not independently prove quote currency scale across all historical rows; GBP versus GBp/GBX/GBXP still requires source metadata and price-scale verification.
- MSFT/AAPL are marked USD by Yahoo metadata. The daily FX candles in the audit do not prove a USD/GBP quote at the exact eligible US session-close timestamp. The production selector correctly requires one timezone-aware exact timestamp match; no eligible USD-to-GBP backtest/signal is authorised.
- The no-key Market History docs show raw US daily bars, but no exact-close FX sample was retrieved and timestamp-verified. Hourly candle start times or daily closes are not accepted as exact close quotes.

## CI and operational evidence checked this run

- V64 run `51534174718`: completed success; one Ubuntu job; 25 reference/FX tests run; audit generated and artifact uploaded.
- PR #7 [run 51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed success; PR remains open and draft at head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`. Its log shows revisioned-store 26 tests run, state persistence 2 passed, S3 adapter 14 passed, dashboard/PaperBroker 9 passed plus 4 subtests, and compile step succeeded.
- S3 integration [run 51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed success; OSV `pip-audit` reported “No known vulnerabilities found”; Pillow regression 2 passed; full test suite 64 passed plus 4 subtests.
- Revisioned-store matrix [run 51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455): Ubuntu 23 tests passed; Windows 23 tests passed; macOS job was cancelled and has no completed successful log. A previous matrix run `51599282649` has the same macOS-cancelled outcome. **macOS remains unverified.**
- GitHub rulesets endpoint returned an empty list. The branch-protection endpoint returned 403 “Resource not accessible by integration”; current branch-protection state could not be re-read in this run. No repository settings were changed.
- AWS is design-only: no credentials, IAM/KMS signing authority, bucket policy, versioning, Object Lock, TLS/public-access configuration or real restore evidence. PR #7 remains draft and explicitly documents these as unconfigured.

## Outstanding gates / next work

1. Obtain complete, independently attributable daily OHLC for VUSA.L, VUAG.L, MSFT and AAPL; capture raw source bytes, provider IDs, timestamps, quote currency, adjustment basis and SHA-256.
2. Resolve every 36/161 finite London ETF range inversion plus the additional non-finite row per ETF; reconcile the 45 zero-volume and one volume-one VUAG observations against an independent venue feed and corporate-action records.
3. Obtain authoritative XLON security-session evidence for the four missing dates listed above.
4. Obtain exact US session-close USD/GBP quotes for every relevant session and verify GBP/pence scaling before any GBP-denominated backtest.
5. Expose production per-trade execution dates and fee breakdown (or otherwise produce an independently traceable production fill ledger) and align `run_backtest` to the frozen OOS boundaries without changing strategy parameters.
6. Add three chronological OOS windows, 0.10% / 0.25% / 0.50% per-side costs, documented spread/slippage and matched-date/matched-cost buy-and-hold benchmarks only after all data gates pass.
7. Complete macOS CI with actual successful logs; recheck branch protection when the GitHub integration has the required read permission.
8. Keep PaperBroker testing isolated; keep the hosted paper-account export outstanding until an explicitly approved read-only route is available. Preserve approved risk settings: 0.5% risk/trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown.

**Trade decision: NO TRADE.** The data, FX, production execution-date/fee, multi-period research and hosted paper-account gates remain unresolved. No demo order is proposed or submitted.
