# SAFETRADE independent historical-data investigation — 2026-12-26 06:32 UTC

## Decision

**NO-GO / NO TRADE. No new market-data file was downloaded in this check.** No source file hashes, retrieval timestamps, or row counts are claimed for new data. No accounts, trials, paid subscriptions, API keys, or passwords were obtained or used. No production or paper-account state was accessed.

## Repository state

- Research branch: `v64-reproducible-market-audit`
- Branch head inspected before this report: `9bd4895d1497a05be1b0f8745f2c998fd6a1f9b8`
- Branch protection: disabled (read-only branch metadata).
- No push-triggered workflow run was returned for that commit at inspection time.

## Provider investigation

### Pubmarks public datasets — rejected as independent

The public Pubmarks datasets repository advertises full daily AAPL and MSFT OHLCV history and a public GitHub Pages CDN. However, its own source file `scripts/python/yf/lib/ohlcv_fetch.py` imports `yfinance` and calls `yf.download`. Its daily OHLCV workflow invokes that fetcher. It is therefore Yahoo Finance-derived, not independent of the current V64 source, and must not be counted as a second provider.

Evidence:
- https://github.com/Pubmarks/datasets
- https://github.com/Pubmarks/datasets/blob/main/scripts/python/yf/lib/ohlcv_fetch.py
- https://github.com/Pubmarks/datasets/blob/main/.github/workflows/stocks-ohlcv-daily.yaml

### HF Market Data — promising but not retrieved

HF Market Data publicly advertises keyless daily bars for stocks, ETFs and FX, with coverage described as beginning in 2010. Its published example uses `/v1/bars/stock/AAPL`. This is a candidate for MSFT/AAPL and potentially ETF research, but provider instrument mapping, exact VUSA/VUAG listing coverage, adjustment basis, exchange identifiers, currency metadata and raw payload provenance have not been independently established.

Direct API retrieval was attempted against:
- https://www.hfmarketdata.io/openapi.json
- https://www.hfmarketdata.io/v1/status
- https://www.hfmarketdata.io/v1/bars/etf/VUSA.L?timeframe=1day&start=2025-01-01&end=2025-01-10&limit=10
- https://www.hfmarketdata.io/v1/bars/stock/AAPL?timeframe=1day&start=2025-01-01&end=2025-01-10&limit=10

The runtime could not resolve the provider hostname (DNS/network unavailable), and the web retrieval path returned inaccessible errors. No response payload was obtained. Do not treat the endpoint's advertised coverage as a downloaded or validated dataset.

Provider references:
- https://www.hfmarketdata.io/
- https://git.spboucher.ai/hfmarketdata/blob/main/README.md

### London Stock Exchange — authoritative identity/quote metadata, not a full history download

Official LSE quote pages confirm:
- VUSA: ISIN IE00B3XXRP09, MIC XLON, quoted in GBP; LSEG page shows 24 December 2026 close 109.595 GBP.
- VUAG: ISIN IE00BFMXXD54, MIC XLON, quoted in GBP; LSEG page shows 24 December 2026 close 112.22 GBP.

These are useful instrument identity and price-scale cross-checks only. They do not provide the required complete historical daily OHLC dataset or resolve old disputed rows.

References:
- https://www.londonstockexchange.com/en/quote/etps/VUSA/vanguard-funds-plc
- https://www.londonstockexchange.com/en/quote/etps/VUAG/vanguard-funds-plc

LSE's historical analytics catalogue states that customers can subscribe to daily updates or purchase one-off historical datasets. The Total Market Volume report is described as having no subscription charge, but it is volume corroboration, not OHLC replacement.
- https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products
- https://marketdata.londonstockexchange.com/historical-home

No paid dataset was purchased and no account was created.

## Consequences for V64

The existing V64 artifact remains Yahoo Finance via yfinance with `auto_adjust=True`. The prior exact artifact review identified:
- VUSA.L: 36 impossible OHLC rows.
- VUAG.L: 161 impossible OHLC rows, including 45 zero-volume and one volume-one row.
- Missing candidate XLON sessions: 24 October 2025 and 6 March 2026.
- Unexplained source_rows versus CSV row-count discrepancy of one row per instrument.
- No source download timestamp or original response hash in the artifact.
- Indicator numerical comparison was not independent enough to close the formula/edge-case gate.
- Full trade-count reconciliation has one-trade train+OOS versus full-period differences for VUSA.L, VUAG.L and AAPL; exact execution-date/fee parity against both production backtest paths is not established.

No values were repaired, interpolated or dropped. No strategy parameters were changed.

## Required next steps

1. Reattempt HF Market Data retrieval when network resolution is available; first resolve exact ETF symbols/identifiers and obtain the OpenAPI schema and provider methodology.
2. For MSFT/AAPL, preserve raw provider responses, adjustment basis, instrument IDs, currency, timestamp semantics, retrieval UTC timestamp, row counts and SHA-256 hashes; independently compare corporate actions and XNAS sessions.
3. For VUSA/VUAG, obtain independent LSE-listed instrument history with explicit GBP currency and raw/adjusted basis. Current LSE quote pages are not substitutes for history.
4. Obtain same-timestamp USD/GBP observations for every eligible US close; daily FX bars are not sufficient.
5. Resolve all 36/161 OHLC violations, low/zero volumes, and missing XLON sessions individually against source records and corporate actions.
6. Only after data gates pass, complete V64 indicator edge cases, three-way ledger/equity/fees/drawdown/execution-date parity and the preserved out-of-sample audit.

## Trading decision

All four instruments remain DATA REJECTED for the complete audit. No signal generation or order submission is authorised. Preserve the approved risk settings and the protected hosted £50 paper account. V24 remains rejected.
