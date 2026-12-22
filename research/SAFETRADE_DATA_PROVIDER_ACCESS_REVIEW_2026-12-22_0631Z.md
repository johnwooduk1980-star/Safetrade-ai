# SAFETRADE independent data-provider access review — 2026-12-22 06:31 UTC

## Outcome

No new market-data files were retrieved in this check. No account was created, no trial accepted, no paid data purchased, and no API key/password requested or stored. All four instruments remain DATA REJECTED and the trading decision remains NO-GO.

## Provider assessment

| Candidate | Public evidence | Decision for this audit |
|---|---|---|
| London Stock Exchange Data Shop | Official LSE factsheet describes historical datasets and one-off historical data purchases. | Not a free complete-history route; no purchase made. See https://docs.londonstockexchange.com/sites/default/files/documents/lse_data_shop_factsheet.pdf |
| EODData LSE | Public download page says free registration is required; historical data up to 30 years can be purchased. | Disallowed for this run because registration/account creation is prohibited and full history is a purchase. See https://www.eoddata.com/download.aspx?AspxAutoDetectCookieSupport=1&e=LSE |
| Alpha Vantage | Official docs support CSV and full daily series but require an API key; full outputsize is premium. | Not used: would require a user-held key and the no-key/credential boundary excludes requesting one. See https://www.alphavantage.co/documentation/ |
| Stooq | Public technical source review reports that direct daily CSV retrieval was returning a JavaScript verification page in October 2026. This is consistent with the previously recorded access failure. | Not accepted as a retrievable feed; no data file obtained. See https://pythonparatrading.com/en/python-trading-course/level-1/free-market-data-sources/ |
| London Strategic Edge | Public site advertises up to 10 years of data on a free plan but requires a free key for downloads. | Not used: requires account/key issuance, which is outside the approved workflow. See https://londonstrategicedge.com/ |
| Data in Harmony | Advertises timestamped intraday FX via REST API and historical data. | Access/pricing requires contact; no free no-account downloadable feed verified. Not used. See https://www.datainharmony.com/financial-data/forex-rates/ |
| Bank of England | Publishes dealer-derived exchange-rate data at 09:30 on the next working day. | Not suitable as evidence of USD/GBP at the exact US market close; no same-close quote can be inferred. See https://www.bankofengland.co.uk/statistics/faqs |

## Exact remaining source blockers

1. A no-account, no-key, lawfully downloadable independent full-history source for VUSA.L and VUAG.L, with explicit adjustment basis and GBP/GBp/GBX metadata.
2. An independent full-history source for MSFT and AAPL whose raw/adjusted basis and instrument identifiers can be recorded.
3. Timestamped USD/GBP observations aligned exactly to each eligible US session-close timestamp, not daily closes or hourly bar-starts.
4. Official exchange-calendar session lists and source corporate-action records sufficient to resolve every disputed row and candidate missing session.

No source was deemed independent merely because it used a different wrapper or transformation. Yahoo/yfinance adjusted and unadjusted outputs remain one vendor source.

## Safety and decision

No production state was accessed. No order or signal was enabled. No strategy parameter was tuned. No profitability claim is made. **NO-GO / NO TRADE** remains in force.
