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

## Provider integration and current boundary

Yahoo Finance remains the primary history source. `independent_market_data.py` now contains a separate OHLC.io adapter that requests `total_return` daily bars, paginates to completion, maps VUSA.L/VUAG.L/MSFT/AAPL to exchange-qualified symbols, and reads its credential only from `OHLC_API_KEY`. The dashboard requests the second full OHLC history and the shared signal engine reconciles Open, High, Low and Close for every matching session, with a 0.25% per-field tolerance. A missing key, incomplete page, missing session or discrepancy returns DATA REJECTED. The dashboard therefore cannot issue a signal when the independent feed is unavailable.

OHLC.io documents UK listing coverage and 15 years of history on Pro; its current published price is $149/month and Pro is described as internal-use only. The free plan does not cover UK ETFs. Do not purchase or activate a plan without the user's approval. The application adapter is implemented, but actual 250+ candle reconciliation remains unverified until a valid Pro credential is configured in repository/hosted secrets.

USD-to-GBP conversion now requests the exact historical date from the independent Frankfurter/ECB reference-rate service. It never carries a prior day's rate forward; if no exact dated rate exists, conversion is rejected. LSE pence quotes are converted to pounds by dividing by 100; GBP quotes are unchanged. The ECB reference rate is not an executable FX quote and may be unavailable on some US trading sessions, which must remain an explicit rejection rather than a guessed rate.

## Tests

The independent adapter and reconciliation tests use mocked provider responses. They verify symbol mapping, secret handling, pagination, all-four-field OHLC reconciliation, missing-session rejection, exact-date FX rejection, and no-forward-fill historical FX behaviour. They do not establish live provider access or prove that current market prices reconcile.

After configuring `OHLC_API_KEY`, run `python scripts/live_data_audit.py` to retrieve both providers' live 2-year histories, reconcile every OHLC field, calculate the latest EMA20/50/200, Wilder RSI14 and Wilder ATR14 values, and audit dated FX coverage for every US trading session. The script is read-only and never modifies the paper account state.

Run locally:

```bash
python -m pip install -r requirements.txt
python -m compileall -q .
python -m unittest discover -s tests -v
```

GitHub Actions runs compile and the complete discovered unit-test suite on this branch. A green mocked adapter test does not establish that a second live data provider is available, that all four actual instruments reconcile, or that deployment has been approved.

## Safety boundary

This branch is research/validation work. It does not connect to Trading 212, place real orders, alter the existing paper account file, or deploy itself. Do not merge until the independent feed adapter, real-market-calendar coverage, dated FX integration, and dashboard-to-shared-engine tests have passed.
