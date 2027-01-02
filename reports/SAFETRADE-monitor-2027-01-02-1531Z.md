# SAFETRADE verification monitor — 2027-01-02 15:31 UTC

## Scope

Discrete scheduled verification check. Research-only; no production paper-state access, Trading 212 access, order submission, deployment, merge, or repository settings change.

## V64 branch and audit status

Branch: `v64-reproducible-market-audit`
Head at check: `493f6d2862bfc13b14f89aa8dd71af8d68ef054c`
Commit message: Add dated public-source cross-check for V64 audit.

No push or pull_request workflow run was returned for this head SHA. The prior V64 artifact remains the Yahoo Finance/yfinance adjusted dataset; its source is not independent. The earlier audit provenance discrepancy (one source-row difference per instrument versus CSV row counts) and the 197 ETF OHLC exceptions remain unresolved.

## Fresh 2026-12-31 public-page cross-check

These are public-page observations only, not raw downloads or full-history datasets. No source file hashes, complete row counts, or retrieval-file timestamps are claimed.

### VUSA.L

- London Stock Exchange: open 109.2250, high 109.2575, low 108.7700, close 108.7575; on/off-book volume 52,968, while the separate total-market-volume field displays zero.
- StockAnalysis: open 109.23, high 109.38, low 108.66, close 108.76, volume 76,504.
- FT: open 109.23, high 109.38, low 108.66, close 108.76, volume 70,534.
- Yahoo Finance (excluded as an independent source): open 109.22, high 109.38, low 108.66, close 108.76, volume 76,503.
- SharePrices: open 109.225, high 109.2575, low 108.77, close 108.7575, volume 74,636.

LSE and SharePrices agree on the range inversion (close below low); StockAnalysis, FT and Yahoo show a different low and high. Volume values also differ. Provider feed independence and trade/volume scope are not sufficiently established to select a correct record. Preserve all observations. Classification remains unresolved source/market-data discrepancy; no corporate-action explanation is established.

Sources:
- https://www.londonstockexchange.com/en/quote/etps/VUSA/vanguard-funds-plc
- https://stockanalysis.com/quote/lon/VUSA/history/
- https://markets.ft.markitdigital.com/data/etfs/tearsheet/historical?s=VUSA%3ALSE%3AGBP
- https://shareprices.com/lse/vusa/history/
- https://uk.finance.yahoo.com/quote/VUSA.L/history/ (comparison only; not independent)

### VUAG.L

- London Stock Exchange / StockAnalysis / Yahoo: open 111.80, high 111.94, low 111.24, close 111.46.
- SharePrices: open 111.80, high 111.86, low 111.30, close 111.46.
- EODData: rounded values open 111.8, high 111.9, low 111.2, close 111.5; the page also displays zero-volume holiday/stale rows, which must not be treated as completed candles.

The OHLC disagreement is small but unresolved. Matching pages do not prove independent upstream feeds. The 161 historical VUAG exceptions and zero/low-volume rows remain open.

Sources:
- https://www.londonstockexchange.com/en/quote/etps/VUAG/vanguard-funds-plc
- https://stockanalysis.com/quote/lon/VUAG/history/
- https://shareprices.com/lse/vuag/
- https://www.eoddata.com/stockquote/LSE/VUAG.htm

## Independent US history acquisition

Market History documentation confirms free daily US stock bars without a key only for the most recent two years; broader history requires a key/account. This is insufficient for the full 2016–2026 audit window. No account, trial, paid access, credential, or API key was requested or used.

Documentation: https://getmarkethistory.com/docs/guides/download-historical-price-data

Nasdaq's AAPL historical page currently states that data is not available despite showing a download facility. No complete downloadable AAPL dataset was retrieved:
https://www.nasdaq.com/market-activity/stocks/aapl/historical

MSFT and AAPL full-history independent files, metadata, and SHA-256 hashes remain outstanding.

## FX and exchange sessions

No exact timestamp-aligned USD/GBP tick observation for the eligible US session close was retrieved. Daily or 4-hour bars are not accepted as same-time evidence.

Candidate XLON missing sessions 2025-10-24 and 2026-03-06 remain subject to official calendar and source-row reconciliation. No interpolation or silent correction performed.

## GitHub CI and branch protection

PR #7 remains open and draft. Current head:
`a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

For that head:
- Push run 51599282649: completed success.
- Push run 51599282749: completed success.
- Pull-request run 51599289469: completed success.
- Pull-request run 51599289520: completed success.
- Pull-request run 51599289455: startup_failure; zero completed jobs.

V64 head `493f6d2862bfc13b14f89aa8dd71af8d68ef054c`: no push or pull_request workflow run returned.

GitHub branch API reports `protected=false` for both main and v64-reproducible-market-audit. No protection settings were changed. Dependency/security alert inventory was not independently verified in this check.

## Decision

VUSA.L and VUAG.L remain DATA REJECTED for the historical audit. MSFT and AAPL remain DATA REJECTED for full independent-history/FX completion. Indicator edge-case validation, production execution-date and fee reconciliation, three chronological OOS periods, multi-cost benchmark comparison and full PaperBroker recovery evidence remain incomplete.

**Overall NO-GO / NO TRADE.** Do not enable signal generation or submit any demo order. Protected production `paper_state.json` remains untouched; approved risk settings remain 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction and 5% maximum drawdown.
