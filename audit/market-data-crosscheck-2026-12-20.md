# SAFETRADE public-market cross-check — 2026-12-20

## Purpose and limits

This is a short-window public-page comparison, not an accepted independent full-history dataset, not a hashable bulk download, and not an audit rerun. It is kept separate from the original V64 artifact. No values were written into the research OHLC files or used to generate a signal.

## Observations surfaced for 17–18 December 2026

| Instrument / date | Source | OHLC (GBP) | Volume | Notes |
|---|---|---|---:|---|
| VUSA.L 17 Dec | Yahoo historical page | 104.15 / 106.17 / 103.91 / 106.15 | 392,067 | Search-indexed public page |
| VUSA.L 17 Dec | FT historical page | 104.15 / 106.17 / 103.91 / 106.15 | 354,675 | OHLC matches Yahoo; volume differs |
| VUSA.L 17 Dec | LSE quote page | Previous close 106.15 | Total market volume 0 for 17 Dec | LSE page also labels VUSA price GBP and MIC XLON |
| VUAG.L 17 Dec | Yahoo historical page | 106.64 / 108.70 / 106.56 / 108.70 | 272,410 | Search-indexed public page |
| VUAG.L 17 Dec | Investors Chronicle | 106.64 / 108.70 / 106.56 / 108.70 | 272,410 | OHLC/volume match Yahoo for this row |
| VUAG.L 17 Dec | EODData recent EOD table | 106.6 / 108.7 / 106.6 / 108.7 | 306.7K | Rounded OHLC and differing volume |
| VUAG.L 18 Dec | LSE quote page | 108.64 / 110.68 / 108.64 / 110.68 | 195,456 | LSE instrument page identifies MIC XLON and price currency GBP |
| VUAG.L 18 Dec | Investors Chronicle | 108.64 / 110.72 / 108.56 / 110.68 | 320,460 | Different high/low and volume from LSE quote page |

Sources:
- Yahoo VUSA: https://finance.yahoo.com/quote/VUSA.L/history/
- Yahoo VUAG: https://finance.yahoo.com/quote/VUAG.L/history/
- FT VUSA: https://markets.ft.markitdigital.com/data/etfs/tearsheet/historical?s=VUSA%3ALSE%3AGBP
- LSE VUSA: https://www.londonstockexchange.com/en/quote/etps/VUSA/vanguard-funds-plc
- LSE VUAG: https://www.londonstockexchange.com/en/quote/etps/VUAG/vanguard-funds-plc
- Investors Chronicle VUAG: https://markets.investorschronicle.co.uk/data/etfs/tearsheet/historical?s=VUAG%3ALSE%3AGBP
- EODData VUAG: https://www.eoddata.com/stockquote/LSE/VUAG.htm?e=LSE&s=VUAG

## Interpretation

1. The VUSA and VUAG 17 December rows now visible on public pages demonstrate that the earlier V64 artifact's missing 17 December entry was a source-snapshot discrepancy. It must not be labelled a confirmed XLON closure or a definitive missing session. The original artifact remains unchanged and records the earlier observation.
2. Same-day VUSA volume values differ between Yahoo and FT, and LSE's page currently reports zero total market volume for 17 December. VUAG volume differs between Yahoo/Investors Chronicle and EODData. VUAG 18 December OHLC/volume also differs between LSE and Investors Chronicle. These discrepancies may reflect different trade scopes, delayed data, aggregation or vendor methodology, but the public pages do not document enough to decide. Treat as unresolved source-methodology differences, not proof of invalid exchange data.
3. Matching OHLC on a row does not prove independent upstream provenance. Yahoo and FT may share data vendors; the provider chain is not documented in the surfaced pages. Do not count these as two independent sources.
4. The pages provide recent observations only. They do not supply the complete frozen ten-year daily OHLCV history, original source bytes, documented adjustment basis or retrievable full row-level exception set needed to reconcile the 36 VUSA and 161 VUAG historical range anomalies.
5. The 24 October 2025 and 6 March 2026 disputed sessions remain unresolved. No source-level historical observations or complete official expected-session extract were obtained for those dates.

## Disposition

- 17 December 2026: **reclassify as source-snapshot discrepancy / refresh required**, not a confirmed missing XLON session.
- 24 October 2025 and 6 March 2026: **unresolved candidate missing sessions**.
- Historical VUSA/VUAG row exceptions: **DATA REJECTED pending row-level independent source reconciliation**.
- Full four-instrument historical dataset: **DATA REJECTED**.
- Exact US-close USD/GBP FX, full OOS/cost/benchmark audit, and direct production execution-date/fee reconciliation remain blocked.
- No backtest rerun, signal generation or order submission was performed.

This report contains page observations only. No original provider download file was retrieved, so no source-file SHA-256 or provider retrieval timestamp can be claimed.


## Addendum — 2026-12-21: Pubmarks provenance resolved

The Pubmarks lead was investigated at repository-workflow level, not just from its README. Its public `.github/workflows/stocks-history.yaml` explicitly runs:

- `uv sync --project scripts/python/yf --frozen --no-dev`
- `uv run --project scripts/python/yf --frozen --no-dev -- yf ohlcv "$T"`

The workflow therefore obtains its stock OHLCV through the repository's `yf` downloader project, which is a Yahoo Finance/yfinance path. Its README's GitHub Pages CSV is a republished derivative, not an independent source. **Pubmarks AAPL/MSFT data is rejected as independent verification** and must not be counted as a second provider. The workflow also passes `ZENROWS_API_KEY` from repository secrets to its separate Macrotrends EPS step; no credentials were accessed or requested.

This closes the provenance question for that lead: it does not solve the independent US OHLC requirement. The previously surfaced FX options remain insufficient: FXCM's public historical repository documents data only through 2018; Candl Replay documents minute candle start-times, not exact market-close quote timestamps. Neither qualifies for the current exact-close FX gate.

No source CSV was downloaded in this check, so no Pubmarks source-file hash, row count, adjustment basis or timestamp is claimed. The original V64 artifact and its hashes remain unchanged.

**Disposition update:** Pubmarks is conclusively not independent. The four-instrument dataset remains **DATA REJECTED**; full audit rerun remains blocked. No data was repaired, no OOS result was recalculated, and no signal was enabled.


## Addendum — 2026-12-21: independent US consolidated-tape provider identified

A new candidate, GetMarketHistory, documents its `stocks/us` daily bars as derived from the US consolidated tape (all US exchanges together), with regular-session daily bars running 09:30–16:00 New York (13:00 on early closes). It states that daily bars are available without an account for any US ticker over the last two years, while longer full-history pulls and minute-level data require a key and paid bar balance. Raw prices are stored as traded; corporate actions are published separately. This is a materially better independent-source candidate than Pubmarks/Yahoo-derived files for recent AAPL/MSFT checks.

Provider documentation:
- US stock market data and feed provenance: https://getmarkethistory.com/docs/guides/historical-stock-market-data
- Free-download limits: https://getmarkethistory.com/docs/guides/download-historical-price-data
- Terms/data licensing and raw-price treatment: https://getmarkethistory.com/docs/terms
- Coverage catalogue: https://getmarkethistory.com/docs/coverage

**Qualification and limitation:** The documented no-key route covers only the latest two years, not the full frozen V64 history or the complete existing OOS windows. The provider does not publish the underlying consolidated-tape vendor identity in the pages reviewed, although it identifies the feed as the US consolidated tape. The API endpoint could not be retrieved through the available download/browser route during this check; therefore no CSV, row count, retrieval timestamp, SHA-256, actual coverage dates or price observations are claimed. It is a promising independent US-source candidate, not yet accepted audit data. No account, key, subscription or purchase was attempted.

This source does not cover VUSA.L or VUAG.L. Its public no-key route is daily bars only, so it does not provide the exact-timestamp USD/GBP quote required at the US session close. Consequently the four-instrument dataset remains **DATA REJECTED**, and the full frozen-period audit remains blocked.

The separate securities-js static archive was also checked. Its README says published price years are included only when they reproduce bit-for-bit from an unrestricted source (Yahoo or a legacy reference database), otherwise withheld; its index showed AAPL lastDate 2026-07-06 and MSFT lastDate 2026-06-22. It is therefore not accepted as fresh, independently attributable evidence for this audit. https://github.com/securities-js/market-data

No price data was altered, no backtest was rerun, and no signal was enabled.
