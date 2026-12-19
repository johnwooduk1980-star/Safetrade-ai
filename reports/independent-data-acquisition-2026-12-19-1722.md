# SAFETRADE independent market-data acquisition check — 2026-12-19 17:22 UTC

## Decision

**DATA REJECTED / NO-GO / NO TRADE.** This check did not obtain raw provider bytes for AAPL, MSFT, VUSA.L or VUAG.L. No file hash, row count, retrieval timestamp, adjustment factor or currency scale is claimed. No market-data file was substituted, repaired or silently discarded. No backtest was rerun.

## US provider candidates evaluated

### Market Data (marketdata.app)

Provider documentation says its historical US OHLCV API supports daily/intraday bars and an unauthenticated AAPL example. It describes AAPL as the no-auth example; other tickers require a free account. The free plan is 100 queries/day after registration. This makes AAPL a candidate for lawful no-account acquisition, but not a demonstrated successful download in this environment. Direct API retrieval was inaccessible through the available web retrieval route; no raw response bytes were obtained. MSFT is not eligible under the no-account constraint unless the provider documents and exposes an anonymous endpoint for it.

Documentation: https://www.marketdata.app/api/stocks/historical-stock-data-api/

Adjustment basis: not established for any actual downloaded file. The API must be queried with explicit raw/unadjusted and split-adjustment options, and response metadata must be preserved before acceptance.

### GetMarketHistory

Provider documentation advertises anonymous daily US stock bars with no account for the newest 100 rows or date ranges within the last two years, with a 30-second request interval. It states stored bars are raw/as-traded and unadjusted; optional `adjust=splits` applies split adjustments and `adjust=all` applies splits and cash dividends. The provider says corporate actions are sourced from 2016 onward.

This is insufficient for the preserved SAFETRADE out-of-sample starts in 2023 and the ten-year audit window as of this report. Direct API requests for AAPL and MSFT were inaccessible through the available retrieval route; no raw bytes or hashes were obtained.

Documentation:
- https://getmarkethistory.com/docs/quickstart
- https://getmarkethistory.com/docs/guides/historical-stock-market-data

### OHLC.io

Provider documentation advertises five years of daily history for a fixed free test-symbol list including AAPL and MSFT, but requires creating an account and generating an API key. The user explicitly prohibited creating accounts or requesting/storing keys, so this candidate was not used.

Documentation: https://ohlc.io/free-stock-data-api

### HF Market Data

The previous public service is reported as offline since 2026-09-04 in the provider's public repository. No current raw API download was possible. Do not treat its old landing-page examples as acquired data.

## London ETF source candidates

### London Stock Exchange / LSEG Data Shop

The official LSE describes historical products as direct-source, unnormalised data, including end-of-day summaries with OHLC and volume. Its factsheet says the EOD summary product starts March 2022; its catalogue offers one-off historical purchases and ongoing subscriptions. This is authoritative but not a free full-history feed, and it does not cover a ten-year history. No purchase or account creation was made.

- https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products
- https://docs.londonstockexchange.com/sites/default/files/documents/lse_data_shop_factsheet.pdf

The LSE's no-charge Total Market Volume report is not OHLC and cannot substitute for price bars.

### EODData

The public LSE download page says registration is required for access to free end-of-day services and that up to 30 years of historical data can be purchased. It therefore does not meet the no-account/no-purchase constraint for complete history.

- https://eoddata.com/download.aspx?e=LSE

### Stooq

Direct CSV URLs for AAPL, MSFT, VUSA and VUAG were inaccessible through the current retrieval route. No source bytes were obtained. Treat Stooq as unavailable until an anonymous lawful CSV download is actually received and validated.

## Exact acquisition result

| Instrument | Provider bytes received | Adjustment / currency basis | SHA-256 | Disposition |
|---|---:|---|---|---|
| AAPL | No | Not established | Not available | DATA REJECTED |
| MSFT | No | Not established | Not available | DATA REJECTED |
| VUSA.L | No | Not established | Not available | DATA REJECTED |
| VUAG.L | No | Not established | Not available | DATA REJECTED |

No two transformations from one vendor are described as independent sources.

## V64 audit and CI status

- Branch: `v64-reproducible-market-audit`
- Last observed branch head before this report: `67a4e37981d271d1e0f7b4c39701f5219da4116c`.
- V64 audit workflow file: `.github/workflows/v64-reproducible-audit.yml`.
- Workflow triggers on pushes changing the audit script, reference implementation, FX alignment module, V64 tests or workflow itself, and supports manual workflow dispatch.
- The connected GitHub actions interface available during this check exposes workflow/job inspection and reruns of failed jobs, but no workflow-dispatch operation. This report-only commit will not trigger the V64 workflow because the report path is outside its configured path filter.
- Therefore no fresh V64 workflow run or artifact for the current report commit is claimed.

The existing audit script still uses `yfinance` for its adjusted and unadjusted downloads. Those two variants are not independent providers. Do not label the existing audit independent simply because it compares adjusted and unadjusted Yahoo-derived data.

## Required next steps

1. Obtain actual raw AAPL and MSFT bytes from an anonymous, lawful provider covering the frozen OOS starts. Record provider, endpoint, instrument ID, timezone/session definition, explicit adjustment mode, currency, retrieval timestamp, row count and SHA-256.
2. If the only lawful anonymous feed is limited to a shorter period, reject it for the frozen OOS audit rather than shifting OOS boundaries.
3. Obtain actual VUSA.L and VUAG.L full-history daily OHLCV from a lawful independent provider. Official LSE EOD history is a direct-source route but the documented Data Shop product is commercial and begins March 2022; no free full-history substitute was verified.
4. Reconcile all 36 VUSA and 161 VUAG OHLC exceptions against raw provider rows and official corporate-action evidence. Preserve all row-level exceptions.
5. Reconcile XLON sessions 2025-10-24 and 2026-03-06 using an archived official calendar and venue evidence.
6. Obtain exact-close synchronized USD/GBP observations and independently validate GBP/GBp/GBX/GBXP scaling.
7. Only after all source gates pass, rerun the frozen V64 audit and inspect the fresh workflow's completed job log and artifact.

## Safety

No Trading 212 access, no broker integration, no order submission, no signal enablement, no deployment, no merge, no AWS configuration, and no access to protected production `paper_state.json`. Preserve approved risk settings: 0.5% risk/trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown. V24 remains rejected.
