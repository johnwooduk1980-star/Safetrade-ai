# Independent market-data retrieval status — 2026-12-09 14:40 UTC

## Scope
Research-only retrieval attempt for VUSA.L, VUAG.L, MSFT and AAPL. No API key, password, paid subscription, account creation or trial was used. No broker or production account was accessed.

## US daily data: Kibot guest API
- Provider: Kibot.
- Public documentation: https://www.kibot.com/api/api-access.html
- Request format: https://www.kibot.com/api/history-request.html
- Documented guest entitlement: daily end-of-day US stocks and ETFs; intraday, forex and adjustments endpoints are not guest entitlements.
- Candidate symbols: MSFT, AAPL.
- Candidate retrieval: HTTPS `action=history`, `interval=daily`, explicit ISO start/end dates, `unadjusted=1` for exchange-printed prices.
- Retrieval attempt: failed before HTTP response because the execution environment could not resolve the provider hostname (DNS/network failure).
- Rows received: 0. SHA-256: not applicable (no source file). Retrieval timestamp: 2026-12-09 14:38 UTC.
- Result: MSFT and AAPL DATA REJECTED pending successful retrieval, metadata verification and XNAS reconciliation.
- Important: do not infer that the guest feed supplies dividend-adjusted data. Its documented guest limits exclude the adjustments service; record the actual adjustment basis from a successful response before comparing with adjusted Yahoo history.

## XLON daily OHLC: independent source
- Provider: London Stock Exchange / LSEG Data Shop (exchange-origin historical products).
- Catalogue: https://www.londonstockexchange.com/equities-trading/market-data/historical-data-products
- Data Shop: https://marketdata.londonstockexchange.com/historical-home
- The Exchange describes its historical products as source-origin, unnormalised data and offers one-off historical downloads and ongoing subscriptions. Its End of Day Summary contains daily OHLC-related trading statistics and volume.
- Access blocker: the historical datasets are commercial one-off purchases or subscriptions. No free public bulk OHLC download for the two requested ETFs was identified. No purchase or account creation was attempted.
- The free Total Market Volume report is volume-only and cannot independently validate OHLC.
- Result: VUSA.L and VUAG.L DATA REJECTED pending lawful access to the relevant LSE historical files and confirmation of each instrument's ISIN, currency and price-unit convention.

## Instrument status
| Instrument | Candidate provider | Retrieval | Independent validation |
|---|---|---|---|
| VUSA.L | LSE/LSEG Data Shop | Not retrieved; paid access blocker | DATA REJECTED |
| VUAG.L | LSE/LSEG Data Shop | Not retrieved; paid access blocker | DATA REJECTED |
| MSFT | Kibot guest daily | DNS/network failure | DATA REJECTED |
| AAPL | Kibot guest daily | DNS/network failure | DATA REJECTED |

## FX
No exact timestamp USD/GBP observations were retrieved. Kibot guest access does not include forex. No daily FX bar or hourly bar-start time may be substituted for the exact eligible XNAS session-close timestamp. USD conversion remains rejected.

## Required next evidence
1. Retrieve raw daily CSV for MSFT and AAPL from Kibot when network DNS is available; preserve original bytes, provider metadata, request parameters, retrieval timestamp, row count and SHA-256.
2. Confirm price adjustment basis from provider documentation and response metadata; do not claim dividend-adjusted data without evidence.
3. Obtain LSE-origin historical files for VUSA.L and VUAG.L only if lawfully accessible without violating the no-purchase instruction; otherwise retain the explicit paid-access blocker.
4. Reconcile XNAS and XLON sessions, disputed rows, corporate actions, currency and GBp/GBX scaling before any indicator or backtest rerun.
5. Obtain timestamped FX at the exact XNAS session close from a lawful, independently verifiable source. Reject mismatched timestamps.

## Decision
Overall independent-data gate: **NO-GO**. No new market observations were accepted. No profitability conclusion, signal generation or order submission is authorised by this report.
