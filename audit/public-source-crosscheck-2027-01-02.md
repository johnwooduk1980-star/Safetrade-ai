# SAFETRADE V64 public-source cross-check — 2027-01-02

## Scope and provenance

This is a dated public-page cross-check only. It is not a bulk data retrieval, exchange-certified tape, complete historical dataset, or audit rerun. Search/review was performed on 2027-01-02. No source bytes were downloaded, so no file hash, row count, or provider retrieval timestamp is claimed. No values were inserted into research OHLC files.

## Latest completed session

The latest displayed XLON session is 2026-12-31; 2027-01-01 was not a trading session. This monitor therefore does not treat any 2027-01-01 price-only/zero-volume display as a completed candle.

### VUSA.L — 2026-12-31

| Source | Open | High | Low | Close | Volume |
|---|---:|---:|---:|---:|---:|
| London Stock Exchange | 109.2250 | 109.2575 | 108.7700 | 108.7575 | Total market volume displayed as 0; separate on/off-book field 52,968 |
| FT historical page | 109.23 | 109.38 | 108.66 | 108.76 | 70,534 |
| StockAnalysis | 109.23 | 109.38 | 108.66 | 108.76 | 76,504 |

Sources:
- https://www.londonstockexchange.com/en/quote/etps/VUSA/vanguard-funds-plc
- https://markets.ft.markitdigital.com/data/etfs/tearsheet/historical?s=VUSA%3ALSE%3AGBP
- https://stockanalysis.com/quote/lon/VUSA/history/

The LSE page's displayed close (108.7575) is below its displayed low (108.77), a 0.0125 price-unit inversion. FT and StockAnalysis both display a low of 108.66 and close 108.76. The sources therefore disagree on the low and volume, while close values are consistent to displayed precision. This does **not** establish which feed is correct or whether differing trade scopes/aggregation/rounding explain the discrepancy. Classification: **UNRESOLVED SOURCE/MARKET-DATA DISCREPANCY**. Preserve all observations; do not repair or discard. The LSE page's volume fields are internally different (total market volume 0 versus separate on/off-book volume 52,968); scope must be clarified before treating zero as an invalid candle.

### VUAG.L — 2026-12-31

| Source | Open | High | Low | Close | Volume |
|---|---:|---:|---:|---:|---:|
| London Stock Exchange | 111.80 | 111.94 | 111.24 | 111.46 | Not independently reconciled here |
| StockAnalysis | 111.80 | 111.94 | 111.24 | 111.46 | 137,316 |
| StockQuote | 111.80 | 111.94 | 111.24 | 111.46 | 137,316 |

Sources:
- https://www.londonstockexchange.com/en/quote/etps/VUAG/vanguard-funds-plc
- https://stockanalysis.com/quote/lon/VUAG/history/
- https://www.stockquote.io/stocks/VUAG.L/history

These public pages agree on the displayed 2026-12-31 OHLC and (where shown) volume. This is a useful single-date cross-check only; it does not clear the 161 historical VUAG range exceptions, low/zero-volume rows, or the disputed missing-session dates. Provider upstream independence is not established for all page pairs.

## US-source discovery

- MSFT: StockAnalysis displays daily data and attributes its historical prices to S&P Global Market Intelligence, with last update 2026-12-31. This is a candidate independent public source for recent US daily bars, not yet a retrieved/hashable full-history dataset: https://stockanalysis.com/stocks/msft/history/?period=daily
- AAPL: Nasdaq provides an official historical-quotes page with a download facility, but no complete daily file was retrieved in this check: https://www.nasdaq.com/market-activity/stocks/aapl/historical
- Neither public-page discovery meets the complete independently sourced 2016–2026 OHLCV, raw-file hash, adjustment-basis and row-level reconciliation requirement.

## FX

A surfaced GBP/USD public page shows 4-hour candles with timestamps displayed in UTC+4. Those bar timestamps are not proof of a USD/GBP quote aligned exactly to the 2026-12-31 US regular-session close. No FX conversion is accepted:
https://fxglory.com/forex-market/currency-pairs/gbp-usd/historical-data/

## Unchanged blockers

1. VUSA.L: 36 historical OHLC range exceptions remain unresolved.
2. VUAG.L: 161 historical OHLC range exceptions remain unresolved; 45 zero-volume and 46 volume<=1 observations in the inspected earlier snapshot remain unresolved.
3. 2025-10-24 and 2026-03-06 remain candidate missing XLON sessions pending official expected-session evidence and source reconciliation.
4. MSFT/AAPL full independent daily history and source files are not yet retrieved and hashed.
5. Exact timestamp-aligned USD/GBP FX remains unavailable.
6. Currency and GBP/pence scaling still require source metadata plus independent price-scale checks.
7. Direct production execution-date and fee-by-fee reconciliation remains incomplete.
8. The required three chronological OOS periods, 0.10%/0.25%/0.50% per-side costs, spread/slippage and matching-cost buy-and-hold comparison must not be treated as complete while upstream datasets are rejected.

## Decision

**Overall DATA REJECTED / NO-GO / NO TRADE.** No full backtest was rerun, no signal was enabled, and no order was submitted. The latest completed session has not passed the independent data and execution gates. No live paper-account state or production file was accessed.
