# SAFETRADE V64 independent evidence review — 2026-12-19

## Decision

**Overall: NO-GO / NO TRADE.** This is a data-quality and reproducibility review only. No profitability claim is made, no signal generation is enabled, and no paper/live account state was accessed.

## Evidence reviewed

- Audit workflow: https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856
- Workflow commit: `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`
- Job: `reproducible-audit`, completed successfully; all 8 substantive workflow steps completed successfully.
- Artifact: `safetrade-v64-reproducible-audit`, ID `17209360473`, 2,934,478 bytes, created 2026-12-18T08:33:23Z.
- Artifact SHA-256: `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`.
- Review branch head before this report: `218b3572827e1a540285b1325d76531f01bece9e`.
- Artifact contains 25 files, including source CSVs, excluded rows, missing-session list, indicator comparisons, ledger, equity curves and reconciliation CSVs.

## Provenance and freshness

All four historical series in this artifact come from **one provider only: Yahoo Finance via yfinance**. Adjusted and unadjusted requests are separate transformations/requests from the same provider, not independent data sources.

Download window: 2026-12-18 08:33:10Z to 08:33:18Z. These requests occurred before the London and US sessions on 18 December had completed. Accordingly, the 18 December ETF observations are explicitly excluded as incomplete; the newest eligible ETF candles in this artifact are 16 December. The newest eligible MSFT/AAPL candles are 17 December, also stale relative to the latest completed US session by the time of this review.

The audit includes source file SHA-256 hashes, request start/completion timestamps, provider, currency metadata, row counts and calendar reconciliation. Selected hashes:

| Instrument | Unadjusted SHA-256 | Adjusted SHA-256 |
|---|---|---|
| VUSA.L | `5b017abe8ff67a3a881eabb93b7dfbe55410685950757a3365bfaebded5adaa5` | `5473d2df926c5ceafee900d529819981ba9e05a5fe15858bd8d21fc1e753fa39` |
| VUAG.L | `7551f683eba3c29d3d005e728f0a249ca96a6f7f3b75357a96a22f6814eb4d8d` | `9dc9a055398fc50a53a891f63ba121e2f0654ed6a36f8fad5399e6bc405a0bec` |
| MSFT | `4dc6222d00be834810fbd9e3c419ce1bdadacc9cb7ebdb5e474628c29da3ee13` | `c3cc95806d46526414d5f3aa6c0721bb4841f6b23d37f1c94fd45555f72e42a2` |
| AAPL | `d671b4333dcca60a3b2078de0714794dc107231f957b101615377955510a36a6` | `9881a51bf6e9d3a7a52a141a3e7c39a7731fcc22869a7e6eeb0f2ec5ae617ae3` |

## XLON exceptions

The calendar reconciliation records these sessions missing from **both** adjusted and unadjusted Yahoo downloads for each ETF:

- 2025-10-24
- 2026-03-06
- 2026-12-17

18 December 2026 is present in the downloaded ETF files but was not a completed candle at retrieval time (08:33Z); it is separately excluded as incomplete. Do not conflate that partial row with a missing session.

## OHLC and volume findings

- VUSA.L: 36 material adjusted OHLC range inversions; all 36 are also invalid in the unadjusted Yahoo source. None are machine-precision-only. 36 excluded for invalid OHLC plus the incomplete 18 December row (37 total).
- VUAG.L: 161 material adjusted OHLC range inversions; all 161 are also invalid in the unadjusted Yahoo source. None are machine-precision-only. 161 excluded for invalid OHLC plus the incomplete 18 December row (162 total).
- VUAG.L has 45 zero-volume rows and one volume-one row. These are flagged, not silently removed; the low-volume row is also one of the OHLC-invalid observations.
- VUSA.L has no zero/low-volume flags in this dataset.

The shared adjusted/unadjusted OHLC inversions mean the adjustment transform is **not established as the cause**. The audit marks these as source/vendor OHLC invalid pending independent venue evidence. Some rows coincide with corporate-action fields, but those fields do not explain the invalid unadjusted OHLC, so corporate action is not established as causal. They remain unresolved invalid observations, not repaired data.

## Calendar implementation issue to resolve

The audit requested `XNAS` but the calendar library resolved the US sessions to `XNYS`. XNYS is the relevant NYSE calendar for the US market schedule and often shares the same sessions, but the report must not claim XNAS validation from a resolver result of XNYS. Explicitly resolve/document the intended Nasdaq calendar (or justify an exchange-calendar equivalence check) in a future audit revision.

## Indicators

The artifact reports 0 maximum absolute difference between the production indicator outputs and the separately implemented references for all compared rows:
- VUSA.L: 2,474 rows per indicator
- VUAG.L: 1,745 rows per indicator
- MSFT: 2,500 rows per indicator
- AAPL: 2,500 rows per indicator

The edge-case fixture documentation records all-gains RSI as NaN (zero average loss), all-loss RSI as 0 after the first valid change, flat-series RSI as NaN, zero true range yielding ATR 0 and ADX NaN, and overnight gap inclusion in true range. Production ATR remains a simple rolling SMA; canonical Wilder ATR is separately reported and is not substituted into strategy results. These software checks do not validate the underlying OHLC feed.

## Backtest/ledger reconciliation limits

The audit reconciles custom-ledger trade counts, fee-inclusive net trade P&L, equity curve, ending equity and max drawdown against `bot._simulate_backtest`; it also records `bot.run_backtest`'s separate dynamic 70/30 split. The original frozen OOS starts remain:
- VUSA.L: 2023-12-12
- VUAG.L: 2024-09-04
- MSFT: 2023-12-08
- AAPL: 2023-12-08

The production API does not expose per-trade execution dates or fee breakdown. Thus the report's statement that ledger event dates lie on production curve sessions is not a date-by-date independent production execution trace. Exact production execution-date and individual fee-component reconciliation remains open.

Frozen OOS summaries (native quote currency; 0.10% per-side model; not GBP-normalised for USD tickers):

| Instrument | Trades | Net P&L | Max drawdown | Fees |
|---|---:|---:|---:|---:|
| VUSA.L | 63 | -90.09 GBP | -3.82% | 217.59 GBP |
| VUAG.L | 36 | -114.33 GBP | -3.71% | 135.87 GBP |
| MSFT | 32 | +67.45 USD | -2.54% | 87.61 USD |
| AAPL | 45 | -12.29 USD | -2.44% | 103.89 USD |

These are descriptive outputs from a Yahoo-only dataset with unresolved exceptions, not validated performance or profitability claims. The required three chronological OOS periods, 0.10%/0.25%/0.50% cost matrix, documented spread/slippage and matched-cost buy-and-hold comparison have not been established.

## FX and currency

VUSA.L and VUAG.L are reported as GBP-native by provider metadata; no conversion is applied. The USD tickers are explicitly blocked for GBP results: daily FX OHLC does not prove an FX observation at the exact timezone-aware US market-close timestamp. Exact timestamp matching remains mandatory. Do not use a daily FX candle or hourly bar-start timestamp as a substitute. GBp/GBX/GBXP scale must be proven from provider metadata and independent scale checks before any pence conversion is accepted.

## Instrument status

- **VUSA.L — DATA REJECTED:** 36 invalid OHLC rows, missing XLON sessions, incomplete/stale latest candle, and no independent history.
- **VUAG.L — DATA REJECTED:** 161 invalid OHLC rows, 45 zero-volume rows plus one volume-one row, missing XLON sessions, incomplete/stale latest candle, and no independent history.
- **MSFT — DATA REJECTED for GBP/signals:** Yahoo-only daily data; exact-close USD/GBP alignment not established; newest completed candle in this artifact is stale.
- **AAPL — DATA REJECTED for GBP/signals:** Yahoo-only daily data; exact-close USD/GBP alignment not established; newest completed candle in this artifact is stale.

## Next required evidence

1. Obtain a genuinely independent, lawful OHLC history for all four instruments; retain provider IDs, currency, adjustment basis, timestamps, row counts and hashes.
2. Resolve every disputed ETF row and all three missing XLON sessions against venue-quality records; retain exceptions without interpolation or silent exclusion.
3. Correct the XNAS calendar resolver evidence.
4. Obtain synchronized USD/GBP observations at the exact eligible US close timestamps; prove currency scale.
5. Add production execution tracing or otherwise independently reconcile each execution date and fee component.
6. Only after every data gate passes, run the unchanged strategy on the frozen periods, three chronological OOS periods, all requested per-side cost cases and matching-cost buy-and-hold benchmarks.

No AWS resources were configured or tested. PR #7 remains draft. The Streamlit Community Cloud export remains outstanding; protected production `paper_state.json` was not accessed or changed. Approved risk settings remain unchanged: 0.5% risk/trade, 1% daily loss limit, 20% max position allocation, 5% max drawdown. V24 remains rejected.


## Follow-up source-access review — 2026-12-19

### Lawful no-account candidates

- Market History documents a no-key daily OHLCV preview for US stocks with up to two years of dated history, including AAPL/MSFT. This is a promising lawful candidate for the US equity leg, but it is limited to a rolling two-year window and was not downloaded or hash-verified in this review. It does not yet prove complete coverage of the frozen research period. Documentation: https://getmarkethistory.com/docs/guides/download-historical-price-data/ and https://getmarkethistory.com/docs/quickstart.
- The same provider documents London listings in its `stocks/global` dataset priced in GBX, but its no-key dated-range preview is explicitly limited to `stocks/us` and crypto; other datasets return only the newest 100 daily rows without a key. Therefore this does not meet the full-history requirement for VUSA/VUAG. Documentation: https://getmarkethistory.com/docs/coverage/ and https://getmarkethistory.com/docs/api/reference.
- The Market History documentation requires an account/key for broader ranges and intraday/bulk access. No account or key will be created or requested. Its public sample endpoints are fixed samples (up to 100 rows), not a full historical feed.
- Publicly described FX products with millisecond/tick timestamps are available from commercial providers (for example Tick Data); these are not established as free no-account downloads. TraderMade describes free limited hourly history but the surfaced API examples require a key and hourly bars do not prove an exact US-close observation. These are not accepted as exact-close FX evidence. References: https://www.tickdata.com/product/historical-forex-data/ and https://www.tradermade.com/blog/how-to-get-forex-historical-data.

### Result

No full four-instrument independent dataset has been retrieved in this follow-up. AAPL/MSFT have a credible no-key two-year daily-data candidate to test in a controlled download, but it must still be retrieved, hashed, calendar-reconciled and compared row-by-row with the existing source. VUSA/VUAG full history remains blocked by the no-key range restriction found in the public documentation. Exact timestamped USD/GBP tick evidence remains outstanding. No row has been repaired, interpolated or silently discarded; no backtest was rerun.

### Next implementation steps

1. Test the no-key AAPL/MSFT daily endpoint as a raw source retrieval, preserve response bytes, request URL, UTC retrieval time, row count and SHA-256, then independently validate all bars and calendars.
2. Search for a lawful no-account full-history LSE ETF OHLC source; do not use transformed Yahoo outputs or fixed 100-row previews as independent history.
3. Find a no-account timestamped USD/GBP tick source with coverage of the full OOS date range; only exact timestamp matches to the US regular-session close may be used.
4. Keep production execution dates and fee-component reconciliation open until the production ledger exposes or exports the individual execution events through an approved non-production route.
