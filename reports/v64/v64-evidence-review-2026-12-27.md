# V64 audit evidence review — 2026-12-27

Reviewed artifact `safetrade-v64-reproducible-audit` (ID `16079447798`) from workflow `47863153265`, branch `v64-reproducible-market-audit`, commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`. Workflow/job succeeded on 2026-12-07. Artifact ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.

## Provenance and counts

Source is Yahoo Finance via yfinance, `auto_adjust=True`, daily bars, actions enabled. Artifact generated `2026-12-07T16:11:09.372865Z`; this is not a separately recorded download timestamp. No vendor revision ID, source response timestamps, raw/unadjusted files, currency metadata, or exact request URL/parameters were preserved.

| Instrument | CSV rows | source_rows in JSON | valid_completed_bars | excluded count | SHA-256 of artifact CSV |
|---|---:|---:|---:|---:|---|
| VUSA.L | 2,523 | 2,524 | 2,523 | 0 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| VUAG.L | 1,911 | 1,912 | 1,911 | 0 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| MSFT | 2,512 | 2,513 | 2,512 | 0 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| AAPL | 2,512 | 2,513 | 2,512 | 0 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |

Each instrument has a one-row difference between source_rows and valid_completed_bars while excluded_incomplete_or_invalid_rows is reported as zero. The missing source rows are not identified. CSVs contain only valid_completed_bars.

## Exchange-session reconciliation

Using exchange_calendars 4.13.1:
- VUSA.L / XLON: 2,525 expected, 2,523 observed; missing 2025-10-24 and 2026-03-06.
- VUAG.L / XLON: 1,913 expected, 1,911 observed; missing 2025-10-24 and 2026-03-06.
- MSFT / XNAS: 2,512 expected, 2,512 observed; no missing sessions in range.
- AAPL / XNAS: 2,512 expected, 2,512 observed; no missing sessions in range.

Both disputed London dates are XLON sessions. No interpolation or synthetic bars were made. London datasets remain DATA REJECTED.

## London ETF exceptions

- VUSA.L: 36 bars have Close outside [Low, High]; 0 zero-volume and 0 volume-below-1,000 bars. Two range exceptions coincide with non-zero dividend metadata (2017-06-22 and 2018-09-27); the other 34 do not. This is consistent with vendor adjusted-OHLC/corporate-action transformation behaviour, but cannot be proven without raw OHLC, action history and vendor revision data. All 36 remain unresolved.
- VUAG.L: 161 range exceptions (160 Close outside [Low, High], one Open outside); 45 zero-volume bars; 94 bars have volume below 1,000 (including zero-volume). None of the 161 range exceptions has non-zero dividend metadata. Some early zero-volume rows repeat flat OHLC; others have non-flat prices. Vendor/venue volume coverage versus invalid observations cannot be distinguished. All remain unresolved.

Full row/date/value exceptions were calculated during this review; no observations were silently repaired or dropped. The downloadable companion CSV is supplied with this monitor report.

## Independent issuer reference — currency and price history

The official Vanguard product pages identify VUSA (ISIN IE00B3XXRP09) and VUAG (ISIN IE00BFMXXD54) as GBP-listed London Stock Exchange lines, while the share-class base currency is USD. Vanguard's official historical price section displays both NAV in USD and market price in GBP. This confirms that the LSE traded-price series is GBP-denominated; it does not require USD/GBP conversion when using that GBP market-price series. It does not establish the currency metadata of the Yahoo CSV itself, nor provide daily OHLC/volume. The official issuer history is therefore a useful close/scale cross-check, not a replacement OHLC feed. VUSA and VUAG must not be confused with their separate USD-traded LSE lines (VUSD / VUAA). See the official product references: VUSA and VUAG.

## Indicator review

The artifact reports exact numerical equality between its independent columns and production outputs, but explicitly says the independent implementation deliberately uses the same formulas. This is numerical reproducibility, not independent canonical-method validation. Branch bot.py uses EMA via ewm(span, adjust=False), RSI via exponentially smoothed gains/losses with zero-loss replaced by NaN, ATR via 14-row simple rolling mean of true range, and ADX via exponentially smoothed directional movement/true range. ATR SMA differs from Wilder ATR/RMA; the artifact does not quantify that difference. All-gain RSI therefore remains NaN rather than 100. Flat, all-loss, zero-denominator, gap and warm-up fixtures are not evidenced. These tests remain outstanding; do not tune parameters.

## Ledger review and OOS snapshot

The 1,005-row supplied ledger records entry/exit dates, quantities, fees and net P&L. Its grouped counts, net P&L sums, ending equity and drawdown agree with the artifact JSON/equity curve at displayed precision across all instruments and full/train/OOS segments. This is internal consistency only; no independent execution output or per-trade comparison against separately executed current bot._simulate_backtest and bot.run_backtest is included.

| Instrument | OOS start | Trades | Reported net P&L | Ending equity | Max DD |
|---|---|---:|---:|---:|---:|
| VUSA.L | 2023-12-12 | 63 | -90.090376 | 9,909.909624 | -3.820260% |
| VUAG.L | 2024-09-04 | 36 | -114.326483 | 9,885.673517 | -3.707522% |
| MSFT | 2023-12-08 | 33 | +38.861810 | 10,038.861810 | -2.540312% |
| AAPL | 2023-12-08 | 45 | -12.292658 | 9,987.707342 | -2.440706% |

This is one 70/30 split at 0.10% per-side cost, not three chronological OOS folds or the requested 0.10/0.25/0.50% cost matrix. Currency metadata and synchronized USD/GBP observations are absent; GBP denomination of MSFT/AAPL P&L is not substantiated. These figures are not profitability evidence.

## Blockers

1. Independent complete OHLC is still required for all four instruments. HF Market Data advertises no-signup US stock/ETF daily bars since 2010, but endpoint retrieval from this runtime failed due DNS/network resolution. Exact adjustment basis still needs endpoint metadata. No unauthenticated independent London ETF history was verified. LSE historical products are accessed via Data Shop and one-off purchase/subscription; no account or purchase was made.
2. Reconcile the 36 VUSA and 161 VUAG range anomalies, 45 zero-volume and 94 low-volume VUAG observations against raw OHLC, a second provider, corporate actions and venue data.
3. Obtain USD/GBP observations timestamp-aligned to each exact XNAS close; daily FX candles are insufficient.
4. Verify GBP/GBp/GBX/GBXP metadata and scale; the artifact has no currency metadata.
5. Add source download timestamps, provider/instrument IDs, source timestamps, hashes, row counts, excluded-row detail and expected-session reconciliation to the generated report.
6. Independently test EMA/RSI/ATR/ADX all-gain, all-loss, flat, zero-denominator, gap and warm-up fixtures; document ATR SMA versus Wilder RMA and RSI zero-loss NaN.
7. Reconcile current production functions against the ledger trade-by-trade, preserving current OOS windows; add the required three folds, cost matrix and matched buy-and-hold only after data gates pass.

**Disposition: DATA REJECTED for all four instruments for decision-making pending independent source and currency/FX verification; overall NO-GO. No signals enabled, no order submitted, no broker or production account accessed.**
