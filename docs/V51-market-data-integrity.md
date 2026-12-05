# V51 market-data integrity gate

## Purpose

V51 introduces a fail-closed market-data boundary for the balanced-growth scanner. It is isolated on `v51-market-data-integrity`; it does not alter the existing `main` branch or deployed application.

## Required acceptance checks

- At least 250 completed daily OHLC candles before an EMA200 signal.
- Reject missing/non-numeric/non-finite/non-positive OHLC values. Do not drop or repair rows.
- Reject duplicate or non-ascending session dates.
- Reject impossible candle relationships: High must be at least Open, Close and Low; Low must be no greater than Open, Close and High.
- Validate every observed date and the latest completed candle against the instrument's exchange calendar (LSE for `.L` tickers, NASDAQ for MSFT/AAPL).
- Require a complete independent secondary close series. Maximum permitted close discrepancy is 0.25%; missing secondary data means DATA REJECTED.
- Require an FX close on the exact same session as the US instrument candle. No undated/latest-available FX fallback.
- Use one EMA convention for every instrument: `ewm(span=n, adjust=False, min_periods=n)`.
- Calculate RSI(14) and ATR(14) with Wilder smoothing, seeded by the first full-period arithmetic mean.
- Entry: EMA20 > EMA50 > EMA200, close > EMA200, and RSI 45–68.
- Exit: EMA20 < EMA50, or close < EMA50, or RSI < 40.
- Initial stop distance: 2.5 × ATR(14). Trailing stop distance: 3 × ATR(14).
- Missing or rejected data must be reported as DATA REJECTED, never converted to BUY or HOLD.

## Current integration boundary

Yahoo Finance is currently the primary history source. A second independent OHLC provider has not yet been wired into the application. The scanner deliberately passes no secondary close series until that adapter exists, so it will report DATA REJECTED and will not open or close paper positions from an unverified signal. This is intentional fail-closed behaviour, not a successful market scan.

Dated FX conversion is required for USD quotes. LSE pence quotes are converted to pounds by dividing by 100; GBP quotes are unchanged.

## Tests

Run locally:

```bash
python -m pip install -r requirements.txt
python -m compileall -q .
python -m unittest discover -s tests -v
```

GitHub Actions runs the same compile and unit-test checks on this branch. A green unit-test run does not establish that a second live data provider is available or that deployment has been approved.

## Safety boundary

This branch is research/validation work. It does not connect to Trading 212, place real orders, alter the existing paper account file, or deploy itself. Do not merge until the independent feed adapter, real-market-calendar coverage, dated FX integration, and dashboard-to-shared-engine tests have passed.
