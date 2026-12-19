# SAFETRADE V64 source-access and calendar follow-up — 2026-12-19 13:31 UTC

## Decision

**NO-GO / NO TRADE.** This is a documentation-only source investigation. No market-data files were downloaded in this check, no hashes or row counts are claimed for new datasets, no backtest was run, and no production or paper-account state was accessed.

## New no-account US OHLC candidate

HF Market Data publicly advertises a no-signup API for daily stock bars from 2010 onward. Its public page states a no-account allowance of 30 requests/hour, 100,000 rows/hour and up to 5,000 rows/request. Its example endpoint returns dated daily AAPL OHLCV, and the same stock endpoint pattern is shown for US equities. Public source: https://www.hfmarketdata.io/ (search result captured 2026-12-19).

This is a materially better candidate than the prior two-year Market History preview for the frozen AAPL/MSFT period. However:

- Direct API URL retrieval through the available web/runtime path failed as inaccessible; no response body was obtained.
- No raw file, provider response, download timestamp, row count or SHA-256 exists from this check.
- The public page's API examples do not by themselves establish the exact adjustment basis, corporate-action treatment, survivorship characteristics or data licence terms for SAFETRADE's intended use.
- It is therefore a **candidate only**, not accepted independent data. Do not treat the displayed example values as retrieved historical observations.

API example documented by provider:
`https://www.hfmarketdata.io/v1/bars/stock/AAPL?timeframe=1day&start=2024-06-03&end=2024-06-07&limit=5`

## London ETF full-history access

The official London Stock Exchange documentation confirms that its historical products provide straight-from-source, unnormalised data, and that one-off historical datasets can be downloaded from its Data Shop. It separately describes the End of Day Summary product as including daily price and volume statistics. The public documentation does not expose a free anonymous full-history VUSA/VUAG OHLC download. Source: https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products

The LSE documentation also identifies a no-charge Total Market Volume service, but this is volume information and does not replace OHLC history. The LSE page states that this data is available via delayed-data company pages and an issuer-services platform. It cannot resolve adjusted OHLC range anomalies by itself.

EODData's public LSE download page states that registration is free but historical data up to 30 years can be purchased. Because account creation and paid access are disallowed here, it is not accepted as a full-history source. Source: https://eoddata.com/Download.aspx?e=LSE

## Calendar follow-up

The two original XLON exceptions are both Fridays:
- 2025-10-24
- 2026-03-06

The LSE's official business-days page says its trading services generally operate each weekday, subject to England and Wales public/bank holidays. Its currently displayed holiday table does not provide a full archived 2025/2026 exchange calendar for row-by-row verification. Source: https://www.londonstockexchange.com/en/resources/markets-products/business-days

Accordingly, both dates are **expected weekdays under the general LSE operating rule**, but this is not yet an authoritative historical venue-session confirmation for the affected instruments. Retain them as unresolved until a dated official calendar or venue-level evidence is archived.

For the US calendar cross-check, Nasdaq's 2025 calendar identifies 24 October 2025 as a short-interest release date, not an exchange holiday. Its 2026 schedule lists the relevant market closures and does not identify 6 March 2026 as a holiday. Both dates are therefore expected US sessions, subject to instrument-specific listing/venue verification. Sources:
- https://www.nasdaq.net/PublicPages/assets/MyMID/Trade_Calendar_2025.pdf
- https://www.nasdaq.com/market-activity/stock-market-holiday-schedule

## Current blockers unchanged

1. Obtain and hash actual HF Market Data AAPL/MSFT responses, and establish adjustment basis and licence.
2. Obtain independent full-history VUSA/VUAG OHLC without paid access, account creation or credentials.
3. Reconcile the 36 VUSA and 161 VUAG invalid OHLC rows against independent source rows; preserve every exception.
4. Archive formal historical XLON calendar evidence and reconcile 2025-10-24 and 2026-03-06 for both ETFs.
5. Obtain exact-timestamp USD/GBP observations for the full required US sessions and verify quote direction and currency scaling.
6. Reconcile production execution dates and individual fee components.
7. Obtain fresh CI evidence for the current V64 head and current PR #7 head.
8. Keep the approved read-only Streamlit paper-account export outstanding; never access protected production `paper_state.json`.

The prior V64 artifact remains evidence-defective: its `audit.json` zero-exclusion metadata conflicts with the 36 and 161 invalid OHLC rows in its delivered ETF CSVs. No rows have been repaired, interpolated or silently dropped.

PR #7 remains draft. No orders, merges, deployments, production changes or strategy parameter changes were made. V24 remains rejected.
