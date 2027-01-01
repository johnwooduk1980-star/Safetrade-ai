# SAFETRADE hourly verification — 2027-01-01 04:37 UTC

## Disposition

**DATA REJECTED / NO-GO / NO TRADE.** This is one discrete verification check. No order, broker session, protected production paper-state file, AWS account, deployment, production configuration, or repository protection setting was accessed or changed.

## New independent public-source checks

### S&P Global Market Intelligence public history pages

Fresh search results from Stock Analysis identify S&P Global Market Intelligence as the historical-price source and state that past prices are adjusted for stock splits. The public pages display GBP for VUSA/VUAG and USD for MSFT/AAPL. They are a distinct provider from Yahoo Finance, but the public history view is six months/50 rows per page, not the complete frozen V64 history. No raw download was obtained, so no raw-file hash, full row count, exact download timestamp, or complete adjustment manifest is claimed.

Latest common fully completed date used for spot comparison: **2026-12-30**. The 2026-12-31 page snapshots are not accepted as complete common daily bars: VUSA and VUAG show early-day London snapshots; AAPL shows a 14:41 EST market-open snapshot. Do not treat these as final daily OHLC.

2026-12-30 public page observations:
- VUSA (GBP): O 110.21, H 110.54, L 109.51, C 109.58, volume 382,877.
- VUAG (GBP): O 112.84, H 113.16, L 112.10, C 112.22, volume 227,212.
- MSFT (USD): O 460.44, H 467.22, L 457.77, C 462.17, volume 15,205,491.
- AAPL (USD): O 342.28, H 343.18, L 338.12, C 339.98, volume 27,782,067.

Public pages also show non-zero-volume observations on both 2026-12-18 and 2026-12-21:
- VUSA 2026-12-18: O 106.12, H 108.13, L 106.04, C 108.13, volume 236,978; 2026-12-21: O 108.69, H 109.22, L 108.32, C 108.67, volume 263,686.
- VUAG 2026-12-18: O 108.64, H 110.72, L 108.56, C 110.68, volume 320,460; 2026-12-21: O 111.28, H 111.74, L 110.90, C 111.28, volume 476,596.

These observations contradict the Yahoo/yfinance artifact's missing-row flags for 2026-12-18 and 2026-12-21. Reclassify those two as **Yahoo source/export omissions**, not confirmed missing exchange sessions. They still require row-level raw-source reconciliation.

Source pages:
- https://stockanalysis.com/quote/lon/VUSA/history/
- https://stockanalysis.com/quote/lon/VUAG/history/
- https://stockanalysis.com/stocks/msft/history/
- https://stockanalysis.com/stocks/aapl/history/

### Exchange-session checks

The V64 XLON calendar reconciliation flags four absent dates for both ETFs. Current evidence:
- 2025-10-24 — LSE open (08:00–16:30 London time); Yahoo source row absent. Vendor/source omission remains unresolved.
- 2026-03-06 — LSE open (08:00–16:30 London time); Yahoo source row absent. Vendor/source omission remains unresolved.
- 2026-12-18 — non-zero-volume S&P Global page rows exist for both ETFs; Yahoo/yfinance omission candidate, not a missing exchange session.
- 2026-12-21 — non-zero-volume S&P Global page rows exist for both ETFs; Yahoo/yfinance omission candidate, not a missing exchange session.

References:
- https://marketcalendars.com/markets/lse/2025-10-24
- https://marketcalendars.com/markets/lse/2026-03-06
- https://www.londonstockexchange.com/en/resources/markets-products/business-days

### Full-history source limitations

- Market History documents no-key US daily history only for dated ranges in the latest two years, one request per address every 30 seconds. Longer full-history/bulk access requires an account/key or paid bars. The AAPL/MSFT CSV endpoint retrieval was attempted through the available web retrieval path but returned inaccessible/internal errors; no files, hashes, row counts, or source timestamps were obtained. No account or credential was requested.
  - https://getmarkethistory.com/docs/guides/download-historical-price-data
  - https://getmarkethistory.com/data/stocks/us/
- LSE Data Shop provides one-off historical datasets and subscriptions; no purchase or account was made.
  - https://marketdata.londonstockexchange.com/historical-home
- EODData's LSE bulk download requires registration and historical archives may be purchased; public pages are not a full raw-history feed.
  - https://www.eoddata.com/download.aspx?e=LSE

### FX candidate

Dukascopy's free tick-data documentation describes GBP/USD bid/ask ticks with Unix millisecond UTC timestamps. This is a possible exact-time research feed, but no tick file was downloaded. Any USD/GBP conversion must invert the GBP/USD quote correctly (USD/GBP bid = reciprocal GBP/USD ask; USD/GBP ask = reciprocal GBP/USD bid) and match the eligible asset timestamp exactly. No FX authorization is claimed.
- https://www.dukascopy-node.app/download-free-forex-tick-data
- https://www.dukascopy-node.app/downloading-tick-data
- https://www.dukascopy-node.app/output-formats

## V64 audit artifact review

Latest code-bearing completed V64 workflow inspected:
- Workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718
- Commit: `3e0ef3ba10217088a88f9bdef9377e4686edc098`
- Job: `159267378918`
- Artifact: `17746058043`
- Artifact ZIP SHA-256: `f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`
- Completed: 2026-12-24 07:16 UTC.
- The latest monitor documentation commit visible is `acedb398993926f9c1320a5b9abec528a321fcdd`; no push workflow was returned for it. It is not fresh code-bearing CI evidence.

The artifact's provider is **Yahoo Finance via yfinance**. The following hashes cover normalized CSV serializations created from parsed provider DataFrames, not the original HTTP response bytes. Raw provider-payload hashes are explicitly unavailable:

| Instrument | Rows per adjusted/unadjusted file | Unadjusted normalized CSV SHA-256 | Adjusted normalized CSV SHA-256 |
|---|---:|---|---|
| VUSA.L | 2,522 | `ac293d91768ebfa5be8f6916848ff01316e097a825c5d3195e53d3518f8e22e5` | `1dd641954cf638658a7e403e2ab7a47207739101041ba12dd3258e63f0720451` |
| VUAG.L | 1,922 | `914e37c96767291f68571228faf993d838a8a5228846f3eb31b3b5c65a2b8590` | `7060bef97ded4cc0948dd3f679fedd49b74c3e53e94ed39c1d97538b2932fc51` |
| MSFT | 2,512 | `b72c60a3c3abbbc2d7c2e2e05e4cf1319585f9b216556f7dbdca0b3733e5dd4a` | `a734e9b658fb7775c79984796afdd4670d1fedf38a03eb56203a2eb24a1a21c6` |
| AAPL | 2,512 | `75c935054f74973cdfb84e8a5731871de9319d728104349403ca21ec2c1bee3c` | `936de7da90f8bf9e0e0545543f25a9d0567e47840c510105bc6115519b54ec74` |

Download timestamps (UTC):
- VUSA.L unadjusted 07:16:27.988–07:16:28.366; adjusted 07:16:28.366–07:16:28.531.
- VUAG.L unadjusted 07:16:32.403–07:16:32.583; adjusted 07:16:32.583–07:16:32.687.
- MSFT unadjusted 07:16:35.365–07:16:35.563; adjusted 07:16:35.563–07:16:35.735.
- AAPL unadjusted 07:16:39.671–07:16:39.900; adjusted 07:16:39.900–07:16:40.041.

### ETF row-level anomaly counts

- VUSA.L: 36 finite material OHLC range inversions plus one non-finite 2026-12-23 row. The exported excluded-row file has 37 rows. No zero/low-volume rows were recorded. The JSON manifest's `finite_ohlc_range_inversion_rows=37` is inconsistent with the 36 finite rows plus one non-finite row in the excluded CSV; this is an audit-report counting defect to correct.
- VUAG.L: 161 finite material OHLC range inversions plus one non-finite 2026-12-23 row; 162 excluded rows. There are 45 zero-volume rows and 46 rows with volume <= 1 (the extra row is volume 1 on 2019-05-16).
- Every finite excluded anomaly is classified in the artifact as invalid in both adjusted and unadjusted Yahoo downloads. VUSA has 2 same-session corporate-action flags among its 37 excluded rows; VUAG has none. Because the unadjusted values are also invalid, corporate actions are not established as the cause. Do not blame adjustment processing or repair rows without independent venue data.
- The 45 VUAG zero-volume rows show flat OHLC values. They may be no-trade/vendor carry-forward observations, but their semantics remain unresolved. They were flagged, not silently discarded.

The missing-session CSV in the artifact listed 2025-10-24, 2026-03-06, 2026-12-18 and 2026-12-21 for both ETFs. Based on the fresh S&P Global page evidence, the final two should be reclassified as source omissions; the first two remain unresolved source omissions on exchange-open dates.

## Indicator validation

The V64 job log confirms **25 tests passed**. Independently implemented EMA, RSI, ATR and ADX comparisons against production show zero maximum absolute difference for the available rows across all four instruments:
- VUSA.L: 2,472 rows per indicator.
- VUAG.L: 1,747 rows per indicator.
- MSFT: 2,499 rows per indicator.
- AAPL: 2,499 rows per indicator.

Edge fixtures cover all gains, all losses, flat series, zero denominators, overnight gaps, missing observations and OHLC rounding. Production ATR is a rolling SMA of true range; canonical Wilder ATR is separately reported and not substituted. Production RSI returns NaN when average loss is zero, including all-gain and flat cases. This indicator evidence is not independent market-data provenance.

## Trade-ledger reconciliation

The artifact contains 20 instrument/segment reconciliation rows:
- Custom ledger vs `bot._simulate_backtest`: trade counts, ordered net trade P&L, equity curves, ending equity and maximum drawdown match in all 20 rows.
- `bot.run_backtest`: dynamic train/test comparisons are available for 12 rows and match those summary metrics. The 8 frozen train/OOS rows are not directly exposed by the current run_backtest split API.
- `run_backtest` dynamic OOS starts differ from the frozen V64 OOS starts for every instrument (VUSA 2024-01-15 vs 2023-12-12; VUAG 2024-11-20 vs 2024-09-04; MSFT/AAPL 2023-12-28 vs 2023-12-08).
- Production API does not expose per-trade execution dates or separately itemised fees. Ledger-derived fee arithmetic and net P&L match, but exact three-way production fee and date parity is not independently certified.

The frozen single OOS segment outputs in the artifact are not accepted performance results. The required three chronological OOS periods, 0.10%/0.25%/0.50% per-side cost matrix, spread/slippage and matched-cost buy-and-hold comparison have not been completed. No profitability claim is made.

## PaperBroker and state-store CI

Workflow https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649 completed with Ubuntu, Windows and macOS jobs successful. Actual logs inspected:
- 26 revisioned JSON-store tests passed on each platform.
- 23 signed-manifest/backup-restore tests passed on each platform.
- 9 dashboard/PaperBroker tests and 4 subtests passed on each platform.
- Coverage includes crash/restart boundaries, atomic replace, concurrency/stale writes, ECDSA mocked/isolated signing and restore, duplicate-candle idempotency, risk locks, fee/cash reconciliation, overnight gap stops, intraday stops and same-session entry/stop handling.

This is isolated CI evidence, not production-account recovery or a real AWS restore.

## PR #7 and security

- PR #7 remains open, draft and unmerged: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7
- Successful PR run 51599289520 and S3 integration run 51599289469 remain the latest inspected successes.
- Run 51599289455 ended `startup_failure` with no jobs created; no later retry was found.
- AWS remains design-only; no bucket, IAM, KMS, Object Lock, versioning, encryption or restore is configured or verified.
- Fresh branch-protection endpoint access returned HTTP 403; current protection state is not verified. No setting was changed.
- Complete current Dependabot/code-scanning alert inventory remains unavailable through the connected integration.
- Hosted Streamlit paper-account export remains outstanding; protected production `paper_state.json` was not accessed.
- Preserve risk settings: 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction, 5% maximum drawdown. V24 remains rejected.

## Instrument readiness

- VUSA.L: **DATA REJECTED** — no complete independent full-history raw feed; 36 finite invalid rows plus one non-finite row remain unresolved.
- VUAG.L: **DATA REJECTED** — no complete independent full-history raw feed; 161 finite invalid rows plus one non-finite row and 45 zero-volume observations remain unresolved.
- MSFT: **DATA REJECTED** — no complete independent full-history data and no exact US-close USD/GBP tick series.
- AAPL: **DATA REJECTED** — same independent-history and exact-time FX blockers.

**Overall: NO-GO / NO TRADE.** Do not enable signal generation or submit any order. Do not access or modify the protected production paper account.
