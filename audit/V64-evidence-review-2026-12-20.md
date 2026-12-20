# SAFETRADE V64 evidence review — 2026-12-20

## Scope and disposition

This is a review of the existing V64 artifact, not a new backtest and not a claim that the market-data or strategy gates have passed. Research only. The artifact is from workflow run **47863153265**, branch `v64-reproducible-market-audit`, head commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`, artifact **16079447798**. GitHub reports the run completed successfully; that establishes workflow completion, not data validity.

**Disposition: DATA REJECTED for the four-instrument historical audit; overall NO-GO. No signal or order.**

## Artifact provenance and integrity

- Provider recorded in `audit.json`: Yahoo Finance via yfinance, daily interval, `auto_adjust=True`, actions enabled.
- Audit generated: `2026-12-07T16:11:09.372865Z`.
- Artifact uploaded: `2026-12-07T16:11:10Z`; artifact ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
- The audit does **not** record a distinct provider download/retrieval timestamp, provider revision identifier, or independently sourced raw file. Generated time must not be represented as download time.
- SHA-256 values below are for the CSV members extracted from the ZIP (not the original provider download bytes).

| Artifact member | Rows in CSV | SHA-256 |
|---|---:|---|
| `VUSA_L-adjusted-ohlc.csv` | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| `VUAG_L-adjusted-ohlc.csv` | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| `MSFT-adjusted-ohlc.csv` | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| `AAPL-adjusted-ohlc.csv` | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| `audit.json` | — | `298016135031bcb5ee1d63488339eef1d39937fec5cd844b7d5267623f150e5c` |
| `indicator-comparison.csv` | 9,406 | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| `trade-by-trade-ledger.csv` | 1,005 | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |
| `equity-curves.csv` | 18,804 | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |

The JSON reports source-row counts one greater than the corresponding CSV row counts for all four instruments, while reporting zero excluded rows. That is an unresolved accounting inconsistency: the missing row/exclusion reason must be identified from the extraction pipeline, not inferred or silently accepted.

## London ETF row exceptions

A range exception here means at least one of: Low > High, Open outside [Low, High], or Close outside [Low, High]. These are mechanical checks, not a diagnosis of root cause.

| Instrument | Range exceptions | Zero volume | Volume <= 1 | Duplicate dates | Null fields |
|---|---:|---:|---:|---:|---:|
| VUSA.L | 36 | 0 | 0 | 0 | 0 |
| VUAG.L | 161 | 45 | 46 | 0 | 0 |

- **VUSA.L:** all 36 exceptions are close/open outside the recorded high-low interval; none were excluded. No zero/one-volume observations in this artifact.
- **VUAG.L:** 161 range exceptions; 45 zero-volume and 1 one-unit-volume observations. The first zero-volume observations are concentrated at launch in May 2019, with repeated unchanged OHLC values on multiple sessions. They are retained in the artifact, not excluded.
- These patterns could reflect vendor adjustment/rounding, stale or sparse trading, or bad OHLC construction. The current single-vendor adjusted file cannot distinguish those causes. No corporate-action attribution is made without an independent raw/unadjusted series and issuer action records.
- The 36 and 161 exception dates remain unresolved and must be retained as row-level exceptions. Do not normalize OHLC or drop rows.

## Expected-session exceptions

The supplied CSVs contain no row for either requested date:
- **2025-10-24 (Friday):** missing from VUSA.L and VUAG.L.
- **2026-03-06 (Friday):** missing from VUSA.L and VUAG.L.

Both are weekdays; neither date is among the standard England/Wales bank holidays listed by LSE. They are therefore candidate missing XLON sessions, pending a reproducible official XLON calendar extract and source-level check. Do not insert synthetic candles. A complete dated expected-session reconciliation for the entire history has not yet been produced. The CSVs end on 2026-12-04, so they also do not provide a fresh completed candle for 2026-12-18.

## Indicator evidence

The audit's own limitations state that the independent implementation deliberately uses the same stated formulas. It is therefore a numerical reproduction, not an independent reference-formula validation. The report does not provide the requested edge-case fixtures.

Required next checks:
- EMA: independently specify seed/warm-up convention and compare to a separately implemented reference.
- RSI: explicitly test all-gain, all-loss, and flat series; production zero-loss NaN behaviour is not a usable trading value and must be handled as a fail-closed case, not silently filled.
- ATR: production uses a rolling simple moving average of true range; Wilder ATR uses Wilder's recursive smoothing and is not equivalent. Document and test the difference; do not change parameters to improve results.
- ADX: independently test directional-movement ties, zero denominators, flat series, gaps, and warm-up alignment.

## Ledger and backtest evidence

The artifact contains 1,005 custom-ledger rows and equity curves, but it does not show a row-by-row reconciliation against both `bot._simulate_backtest` and `bot.run_backtest`. Trade counts, ending equity, fees, drawdown and execution dates are therefore not independently proven to reconcile.

The existing run uses one chronological 70/30 split and 0.10% per-side cost. It does not provide three chronological OOS windows, the 0.25% and 0.50% cost cases, documented spread/slippage, or a matching-cost buy-and-hold benchmark. Those requested tests must not be inferred from the current figures.

The recorded single OOS segment metrics (historical research output only; not validated performance claims) are:
- VUSA.L: 63 trades, net P&L -£90.09, ending equity £9,909.91, max drawdown -3.82%.
- VUAG.L: 36 trades, net P&L -£114.33, ending equity £9,885.67, max drawdown -3.71%.
- MSFT: 33 trades, net P&L +£38.86, ending equity £10,038.86, max drawdown -2.54%.
- AAPL: 45 trades, net P&L -£12.29, ending equity £9,987.71, max drawdown -2.44%.

These numbers are not accepted as evidence of profitability or trade readiness because the input data, FX alignment and ledger reconciliation gates remain open.

## Independent feed and FX blockers

The artifact uses Yahoo Finance only. No lawful independent full-history daily OHLC file for all four instruments is included. Public Vanguard product pages expose some historical VUAG prices, and public market pages expose limited historical rows, but this does not establish a complete independent OHLC history for both London ETFs. No verified full-history independent MSFT/AAPL feed or timestamped USD/GBP observation at each exact US session close is attached. Currency/scale provenance must be captured explicitly (GBP versus GBp/GBX/GBXP) before any conversion.

## Next engineering actions

1. Obtain two genuinely independent lawful historical sources where possible; preserve original bytes, provider metadata, retrieval time and hashes. A second transformation of Yahoo data is not independent.
2. Reconcile every exception and every expected XLON/XNAS session, including 2025-10-24 and 2026-03-06; publish a complete missing-session list and exclusion register.
3. Add independently coded indicator reference tests and edge-case fixtures, including production ATR SMA versus Wilder ATR and RSI zero-loss NaN handling.
4. Reconcile custom ledger versus both production backtest entry points by instrument and segment, including every execution date, fee, cash/equity transition and drawdown.
5. Only after data gates pass, run the unchanged strategy over the preserved period with three chronological OOS windows, all three per-side costs, explicit spread/slippage and exactly matched buy-and-hold benchmarks.

## Safety

No production paper-state file, Streamlit account, broker, credential, AWS resource or live configuration was accessed. No orders were submitted. PR #7 remains draft. Keep the approved risk settings unchanged: 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction and 5% max drawdown. V24 remains rejected.


## Follow-up evidence: workflow 50257749856 (reviewed 2026-12-20)

This section records the later completed V64 workflow and its actual uploaded artifact. It supersedes neither the rejected disposition above nor the unresolved independent-feed gate.

- Workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856
- Audited code head: `912ae47f9558d5a0e1319753a4f8d1a0336e82a5` (the branch subsequently advanced to `779c9584f9846f6fa87bd83e9817f833d84c446e`; this run is not CI evidence for that later head).
- Completed Ubuntu job: `155008480301`; all workflow steps completed successfully.
- Artifact: `17209360473`; ZIP SHA-256: `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`; [download artifact](https://github.com/johnwoodukuk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473).
- The independent reference/FX unittest module ran **25 tests**, all passed; compileall and the corrected historical-audit step also completed successfully.
- The audit was generated at `2026-12-18T08:33:21.085761Z`. These timestamps are distinct from the original provider download-completion timestamps below.

### Source provenance and hashes in the later artifact

Provider remains Yahoo Finance via yfinance, daily 10-year requests, with separate adjusted and unadjusted downloads. These are not independent vendors. Quote-currency metadata returned GBP for both ETFs and USD for MSFT/AAPL.

| Instrument | Adjusted download completed UTC | Adjusted rows | Adjusted CSV SHA-256 | Calendar | Expected / observed sessions |
|---|---|---:|---|---|---:|
| VUSA.L | 2026-12-18 08:33:11.031657 | 2,524 | `5473d2df926c5ceafee900d529819981ba9e05a5fe15858bd8d21fc1e753fa39` | XLON | 2,527 / 2,524 |
| VUAG.L | 2026-12-18 08:33:13.663940 | 1,920 | `9dc9a055398fc50a53a891f63ba121e2f0654ed6a36f8fad5399e6bc405a0bec` | XLON | 1,923 / 1,920 |
| MSFT | 2026-12-18 08:33:15.751212 | 2,513 | `c3cc95806d46526414d5f3aa6c0721bb4841f6b23d37f1c94fd45555f72e42a2` | XNAS requested / XNYS resolved | 2,513 / 2,513 |
| AAPL | 2026-12-18 08:33:18.469710 | 2,513 | `9881a51bf6e9d3a7a52a141a3e7c39a7731fcc22869a7e6eeb0f2ec5ae617ae3` | XNAS requested / XNYS resolved | 2,513 / 2,513 |

The artifact includes separate raw/unadjusted and adjusted CSVs, row-level source-observation and exclusion registers, and the missing-session CSV. It therefore resolves the earlier source-row-versus-exported-row accounting discrepancy for this later run: the source manifest's row counts match the source CSVs. It does not provide independent provider provenance.

### Reconciled London exceptions

Both adjusted and unadjusted Yahoo downloads contain the same material range inversions on the same sessions:

- VUSA.L: 36 invalid OHLC rows; all 36 also invalid in unadjusted source data. No same-session dividend/split event is recorded for these rows. The audit labels them source/vendor OHLC invalid pending independent venue data; it does not attribute them to the adjustment transform.
- VUAG.L: 161 invalid OHLC rows; all 161 also invalid in unadjusted source data. No same-session dividend/split event is recorded for these rows. Same source/vendor-invalid classification applies.
- VUAG.L also has 45 zero-volume and 1 one-unit-volume session. These are flagged and retained in source observations; their cause cannot be determined without independent exchange/tape data.
- No duplicate session dates or nonfinite OHLC values were recorded for either ETF.
- The row-level dates and all source values are preserved in `VUSA_L-excluded-rows.csv`, `VUAG_L-excluded-rows.csv`, and corresponding source-observation files in the artifact. They are not reproduced as an incomplete hand-selected list here.

The complete XLON missing-session list in this run is **2025-10-24, 2026-03-06, and 2026-12-17** for both ETFs. All three dates are absent from adjusted and unadjusted downloads. The 18 December 2026 download occurred during the session, so that day's partial candle is excluded as incomplete; it is not classified as a missing completed session. MSFT and AAPL each reconcile to the resolved XNYS calendar with no missing sessions or duplicates in this run.

### Indicator evidence

The 25-test suite passed on the audited commit. The job log reports zero maximum and mean absolute differences for EMA fast/slow/trend, RSI, production SMA ATR, and ADX over 2,500 compared rows per instrument in the recorded comparison. Fixtures explicitly cover all-gains RSI NaN, all-loss RSI zero, flat-series RSI/ADX NaN and zero ATR, overnight-gap true range, and SMA ATR versus Wilder ATR divergence. Exact timestamp FX and currency conversion rejection cases are also tested.

Limitations remain: the all-gain RSI NaN is the existing production zero-average-loss behaviour, not a conventional RSI=100 result. The reference implementation reproduces the production recurrence independently in code but is not a third-party market-data/indicator vendor oracle. The workflow does not independently prove every requested directional-movement tie and missing-OHLC gap edge case.

### Ledger reconciliation evidence

The artifact's `production-ledger-reconciliation.csv` has **20 rows** (four instruments × five segments: full, frozen train, frozen OOS, dynamic train, dynamic test). All 20 rows report matching custom versus `bot._simulate_backtest` trade counts, per-trade net P&L sequence, equity curves, ending equity and maximum drawdown. All 20 also report matching `bot.run_backtest` trade counts, ending equity and drawdown. Fee arithmetic and fee-inclusive net P&L match the research ledger in all rows.

This is not a complete execution-date/fee proof against the production API: the production functions expose neither per-trade entry/exit timestamps nor a separate fee breakdown. The ledger records its own dates and checks that events map to production equity-curve sessions, but direct production execution-date matching remains unproven. The dynamic 70/30 split differs from the frozen OOS start for VUSA.L and VUAG.L; the audit keeps both segment definitions separate rather than substituting one for the other.

### Remaining hard blockers

1. The four instruments still have only one provider (Yahoo Finance); adjusted/unadjusted downloads from that provider are not independent sources.
2. Exact-time USD/GBP market observations for every eligible US close are not supplied by this artifact. USD quote conversion remains blocked for any signal or GBP-denominated strategy comparison.
3. The complete requested three chronological OOS periods, 0.10%/0.25%/0.50% per-side cost matrix, documented spread/slippage and matching-cost buy-and-hold comparison are not established by this run.
4. Production per-trade execution dates and separately exposed fees remain unavailable for direct ledger comparison.
5. This successful workflow is on commit `912ae47...`, not the current branch head `779c958...`; fresh CI evidence for current HEAD is outstanding.

**Disposition remains DATA REJECTED / overall NO-GO. No trade signal, demo order, production paper-state access, merge or deployment.**


## Independent-provider access review — 2026-12-20

Stooq remains unavailable to this scheduled research environment: the previously tested direct CSV requests returned browser-verification HTML rather than OHLCV CSV. Current public documentation and provider reports describe CAPTCHA/JavaScript gating and an API-key requirement for scripted use. No CAPTCHA bypass, account creation, or API-key request was attempted. Stooq is therefore not an accepted feed for this audit.

Alternative provider review:

- **London Stock Exchange Data Shop / LSEG:** the official source offers historical analytics, tick/time-and-sales, best-price and historical pricing products, including one-off history purchases or subscriptions. It is authoritative but not a free public bulk daily-OHLC download; purchasing is outside the approved constraints. Official product information: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products and https://marketdata.londonstockexchange.com/historical-home.
- **EODData:** its LSE download page advertises free registration and membership levels, but says historical data up to 30 years can be purchased. No account was created and no subscription purchased. It is not a usable no-account full-history alternative under the current constraints: https://www.eoddata.com/download.aspx?e=LSE.
- **London Strategic Edge:** public documentation advertises a free tier and UK/US daily bars, but its API requires a free API key/account. Account creation and key acquisition are expressly out of scope, so it was not accessed: https://londonstrategicedge.com/free-market-data-api/ and https://www.londonstrategicedge.com/faq/.
- **EODHD / OHLC.io:** free access requires an API key; the surfaced free history limits are insufficient for the frozen ten-year ETF history and/or four-symbol requirement. No account or key was requested: https://eodhd.com/lp/historical-eod-api and https://ohlc.io/free-stock-data-api.
- **Vanguard official product page:** it exposes a historical-price table for VUAG, with 1,959 observations in the indexed page, but this is not a complete independent OHLCV series and does not supply the corresponding full VUSA series. It cannot replace the required independent daily OHLC feed: https://www.vanguard.co.uk/professional/product/etf/equity/9694/main.fafd37a76ef6915c.js.

**Provider resolution:** no genuinely independent, lawful, no-account, no-key, no-payment source was found that supplies complete daily OHLC for all four required instruments. The blocker is specifically full-history London ETF OHLC; US-only free/demo endpoints do not resolve it, and same-provider transformations are not independent. Continue to reject the combined four-instrument dataset until a compliant source is available.

The report-only update does not trigger the V64 workflow's path-filtered CI. The latest code-bearing successful run remains 50257749856 on `912ae47...`; the branch head after this report update is `02a50a0d8d904b1c7b824b5ba601d2c4effbdef6`. No test result is attributed to that documentation-only commit.


## Additional public London ETF cross-check review — 2026-12-20

A further public-source search surfaced Morningstar's London listings and Investors Chronicle's LSE historical pages:

- Morningstar VUSA XLON: https://www.morningstar.com/etfs/xlon/vusa/historical-data
- Morningstar VUAG XLON: https://www.morningstar.com/etfs/xlon/vuag/historical-data
- Investors Chronicle VUSA LSE/GBP: https://markets.investorschronicle.co.uk/data/etfs/tearsheet/historical?s=VUSA%3ALSE%3AGBP
- Investors Chronicle VUAG LSE/GBP: https://markets.investorschronicle.co.uk/data/etfs/tearsheet/historical?s=VUAG%3ALSE%3AGBP

The surfaced Morningstar pages expose approximately one month of daily OHLC and volume, not the frozen full-history range. The Investors Chronicle pages also expose a short recent daily table; their charts offer longer display ranges, but no downloadable, complete daily OHLCV file with documented provider provenance was obtained in this check. No source bytes, complete retrieval, or reproducible bulk download was available to hash.

The recent public tables provide useful spot cross-checks only. For example, Morningstar's VUAG XLON page shows 18 December 2026 OHLC 108.64/110.72/108.56/110.68 and volume 320,460; its 17 December row is 106.64/108.70/106.56/108.70 and volume 272,410. The Yahoo VUAG values in the V64 artifact for 17 December match that OHLC row, but that single matching observation does not prove independent underlying sourcing or resolve the 161 historical invalid rows. The Morningstar VUSA XLON table shows 10 December OHLC 105.14/106.45/104.44/104.57, volume 284,641; Investors Chronicle's VUSA page shows recent observations but a different displayed volume for some sessions. Those differences require row-level source and volume methodology investigation, not an assumption of a clean independent feed.

No exact observations for the disputed 24 October 2025 and 6 March 2026 sessions were surfaced. No complete expected-session reconciliation, adjustment policy, corporate-action provenance, or downloadable source-file hashes were established.

**Disposition:** these pages are potential short-window comparison references only. They do not satisfy the independent full-history OHLC requirement, and no previously rejected row or missing session is reclassified. Combined dataset remains DATA REJECTED / overall NO-GO.


### Important 17 December 2026 snapshot discrepancy

The current public Yahoo historical-page search results now display a 17 December 2026 daily bar for both VUSA.L and VUAG.L, and Morningstar's VUAG XLON page also displays a 17 December bar. This differs from the 18 December 08:33 UTC V64 artifact, which recorded 17 December as absent. References:
- Yahoo VUSA history: https://finance.yahoo.com/quote/VUSA.L/history/
- Yahoo VUAG history: https://finance.yahoo.com/quote/VUAG.L/history/
- Morningstar VUAG XLON history: https://www.morningstar.com/etfs/xlon/vuag/historical-data

Therefore, 17 December must now be treated as a **source-snapshot discrepancy requiring refresh**, not asserted as a confirmed exchange-session omission. The exact original artifact remains immutable evidence of what that download contained. A fresh, reproducible download with original bytes, retrieval timestamp and hashes is required to determine whether the row was omitted by the original request, subsequently backfilled by the vendor, or absent from a different adjusted/unadjusted response. The older disputed 24 October 2025 and 6 March 2026 dates remain unresolved; no fresh full-history source rows were obtained for either date. No existing exception has been silently removed or overwritten.
