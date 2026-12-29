# SAFETRADE source-route addendum — 2026-12-29 08:30 UTC

This addendum records a fresh public-source lookup after the 08:30 artifact inspection.

## New non-Yahoo US daily-history candidate

Marilux's current public ticker pages advertise **full daily history free** for both US instruments, with split and dividend adjustment and CSV output:

- AAPL: 5,862 trading days, 2003-09-10 through 2026-12-28; updated 2026-12-28. Page: https://marilux.dev/en/data/AAPL/
- MSFT: 5,861 trading days, 2003-09-10 through 2026-12-24; updated 2026-12-24. Page: https://marilux.dev/en/data/MSFT/

The site describes its adjustment basis: splits and dividends are applied; AAPL's 2005 2-for-1, 2014 7-for-1 and 2020 4-for-1 splits are listed, and dividend factors are applied using the prior close. It also states daily bars use the provider's daily bars, with the open as the first regular-session trade and the close as a price printed at the close/closing auction. These details are important for aligning the daily bar convention to SAFETRADE's existing data.

The free download link resolves to a download-configuration page rather than exposing the CSV bytes in the web retrieval result. **No CSV was retrieved in this check**, so no file hash, raw row count, downloaded timestamp or row-level validation is claimed. Treat Marilux as a promising independent data candidate, not accepted audit evidence. Before acceptance, retrieve the actual CSV, preserve its exact original bytes and hash, record the retrieval timestamp, confirm currency/adjustment metadata, and compare every relevant row against another independent source where possible.

The site states free daily history is available for up to five tickers and that free data is for non-commercial use only. This licensing restriction must be reviewed against the intended research use before the files are incorporated into the repository or redistributed. The source says raw data may not be resold or redistributed.

Source pages:
- AAPL details and adjustment events: https://marilux.dev/en/data/AAPL/
- MSFT details and adjustment events: https://marilux.dev/en/data/MSFT/
- Download format, session and licensing notes: https://marilux.dev/en/data?adj=qfq&f=day&from=2003-09-10&sess=ext&t=AAPL&to=2026-12-28&tz=et

## Other public candidate

Market History documents no-key US daily bars for up to the latest two years and one dated request per address every 30 seconds. It is not enough by itself for the full frozen historical period, but may provide a second-provider cross-check for recent sessions:
https://getmarkethistory.com/docs/guides/download-historical-price-data

## Decision unchanged

This source discovery does not clear the data gate. VUSA.L/VUAG.L remain blocked on independent London OHLC, corporate-action/scale metadata and row/session reconciliation. MSFT/AAPL remain DATA REJECTED until the actual independent CSVs are retrieved, hashed and reconciled and exact-close USD/GBP FX is sourced. Overall remains **NO-GO / NO TRADE**.
