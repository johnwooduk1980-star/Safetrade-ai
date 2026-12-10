# SAFETRADE V64 evidence review — 2026-12-09

## Scope and disposition

Reviewed the actual GitHub Actions artifact from run **47863153265**, artifact **16079447798**, generated from branch `v64-reproducible-market-audit`, commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`.

Artifact ZIP SHA-256 (verified after download): `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.
Artifact created: `2026-12-07T16:11:10Z`. Audit metadata says generated at `2026-12-07T16:11:09.372865+00:00`.
Provider: Yahoo Finance via yfinance; daily interval; `auto_adjust=True`; actions enabled. These are **not independent-source data**.

This review does not repair, interpolate, delete, or reclassify source observations. The disputed UK ETF datasets remain **DATA REJECTED for signal use**. Overall decision remains **NO-GO / NO TRADE**.

## Extracted source-file provenance

The artifact contains adjusted OHLCV CSVs only; no raw/unadjusted source files or provider revision IDs are included in the ZIP. The artifact itself and the extracted file hashes are recorded below. CSV row counts are data rows excluding the header.

| File | Rows | SHA-256 |
|---|---:|---|
| VUSA_L-adjusted-ohlc.csv | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| VUAG_L-adjusted-ohlc.csv | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| MSFT-adjusted-ohlc.csv | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| AAPL-adjusted-ohlc.csv | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| audit.json | 1 | `298016135031bcb5ee1d63488339eef1d39937fec5cd844b7d5267623f150e5c` |
| indicator-comparison.csv | 9,406 | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| trade-by-trade-ledger.csv | 1,005 | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |
| equity-curves.csv | 18,804 | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |

The ZIP manifest reports source download at artifact generation time but does not preserve a provider request ID, vendor revision ID, explicit adjustment-factor series, or separately archived raw OHLC. That limits attribution of the anomalies.

## OHLC and volume exceptions

The VUSA adjusted CSV has **36** rows violating OHLC range constraints (at least one of high < low, high < open/close, or low > open/close). No VUSA rows have volume <= 1.

The VUAG adjusted CSV has **161** OHLC-range violations and **46** rows with volume <= 1 (including zero volume). These are retained in the source CSV; this review does not remove them. The audit's previous count of 45 zero-volume rows is narrower than the <=1 count reported here.

The anomalies cannot safely be attributed solely to corporate actions. The artifact uses Yahoo's auto-adjusted OHLC and carries dividend/action columns, but does not preserve the adjustment-factor history or independent exchange prints. Some range anomalies coincide with non-zero dividend entries; many do not. Therefore:
- vendor/adjustment transformation behaviour is a plausible explanation to investigate;
- corporate-action handling is not established as the cause;
- individual observations remain unresolved invalid OHLC until an independent feed or issuer/exchange evidence confirms them.

Do not use the adjusted rows to calculate signals or backtests until each disputed row is independently reconciled. Do not use the matching adjusted/unadjusted downloads from Yahoo as independent feeds.

## Expected-session reconciliation

The artifact's London ETF series both omit the following expected XLON sessions:

- **2025-10-24**
- **2026-03-06**

These are present in the XLON session calendar used in the audit, but absent from both VUSA and VUAG date indexes. Since both instruments share the same gaps, a common vendor/download omission is possible; it is not proof of a market-wide halt or fund-specific suspension. No independent venue source was available in this run to determine which. Both missing sessions remain unresolved and the datasets remain DATA REJECTED.

## Indicator evidence and limitations

The artifact compares EMA, RSI, ATR and ADX outputs against a second implementation and reports zero maximum absolute difference for the compared non-missing values. This establishes reproducibility under the chosen formulas, not independent correctness against an authoritative canonical implementation.

The report itself notes:
- production ATR uses a rolling simple moving average of true range, not Wilder's recursive smoothing; the two are not interchangeable;
- RSI returns NaN when average loss is zero, rather than treating the all-gains case as RSI 100;
- the independent implementation deliberately mirrors the stated formula choices, so formula agreement does not resolve these design semantics.

The artifact includes some missing-reference/independent counts (notably initial ATR/ADX warm-up and RSI zero-loss NaNs). It does not provide a sufficiently explicit, independently sourced fixture report for every requested case (all gains, all losses, flat series, zero denominators and gaps). Those edge-case acceptance tests remain incomplete.

## Backtest and ledger evidence

The artifact preserves separate full, training and out-of-sample segments for each instrument, with a 70/30 chronological split and a preceding signal row for OOS simulation. It records:
- VUSA.L OOS: 63 trades, net P&L **-£90.09**, ending equity **£9,909.91**, maximum drawdown **3.82%**.
- VUAG.L OOS: 36 trades, net P&L **-£114.33**, ending equity **£9,885.67**, maximum drawdown **3.71%**.
- MSFT OOS: 33 trades, net P&L **+£38.86**, ending equity **£10,038.86**, maximum drawdown **2.54%**.
- AAPL OOS: 45 trades, net P&L **-£12.29**, ending equity **£9,987.71**, maximum drawdown **2.44%**.

These are outputs of the historical Yahoo-derived dataset and the one 0.10% per-side cost setting. They are not validated performance results. The artifact does not report profit factor for all periods, three separate OOS periods, the required 0.25% and 0.50% cost cases, documented spread/slippage, or a matching-date/cost buy-and-hold comparison. It also does not expose a full independent reconciliation of execution dates and fees against both `bot._simulate_backtest` and `bot.run_backtest`. Consequently, the requested acceptance gates cannot be assessed as passed.

## Independent-feed research blocker

Public web research on 2026-12-09 found:
- Stooq's historic CSV route is reported to be gated by a browser challenge / key since 2026; unattended retrieval is not reliably public.
- OHLC.io describes a free tier for selected US tickers including MSFT and AAPL, but UK ETF coverage is on paid tiers and it requires an account/API credential. No account was created and no key requested.
- Other UK market data services surfaced also require an API key/account for historical bars.

A direct Stooq CSV attempt from the isolated runtime failed at DNS/network resolution. No alternative source files were retrieved in this run. No subscription, account, trial or credential was obtained. The independent-feed blocker remains for all four instruments.

## Current gate

- VUSA.L: **DATA REJECTED** — 36 unresolved OHLC rows; two missing XLON sessions; no independent source.
- VUAG.L: **DATA REJECTED** — 161 unresolved OHLC rows; 46 volume <= 1 rows; same two missing XLON sessions; no independent source.
- MSFT: **DATA REJECTED for trade gate** — no independent daily feed or exact-close synchronized USD/GBP proof.
- AAPL: **DATA REJECTED for trade gate** — no independent daily feed or exact-close synchronized USD/GBP proof.
- Overall: **NO-GO / NO TRADE**.

No production paper-account state was accessed. No broker request, order, merge, deployment, AWS operation or production configuration change was made. V24 remains rejected. The approved risk settings remain unchanged.


## 2026-12-10 04:38 UTC — code-level missing-observation review

This addendum is a static inspection of the reference implementation at the current branch head; it is **not** a new numerical audit or a passing test run.

The existing reference helper has materially different missing-value behaviour across indicators:

- `recursive_ewm` emits NaN at a non-finite input but retains its prior finite state. The next finite input resumes from that pre-gap state. Thus a missing observation is not a reset, and later values can carry smoothing state across an unobserved session.
- The RSI gain/loss series inherit NaN from `close.diff()` at a missing close. Because `recursive_ewm` skips non-finite inputs without clearing state, RSI resumes using pre-gap average gain/loss state. This is a carry-forward recurrence, not an independently specified gap policy.
- ADX's smoothed true range and directional-movement recurrences use the same helper, so they also resume from pre-gap state after a non-finite input.
- `wilder_atr_reference` refuses a non-contiguous initial seed. After a later non-finite true-range value it sets its internal state to NaN; the current recurrence then remains NaN for all subsequent finite values. This is fail-closed but has no documented reseeding/recovery rule.
- Production ATR uses a rolling SMA with `min_periods=period`; missing values can suppress outputs until a full valid window is present again. This is not equivalent to the reference Wilder ATR gap behaviour.
- `true_range_reference` uses row-wise maximum with `skipna=True`; when previous close is missing, it can still return high-low for that row. The policy for a missing prior close must be explicit before treating this as a complete true-range observation.

These behaviours demonstrate why “overnight price gap” fixtures alone are insufficient. The audit must separately test (1) a valid session with a large overnight price gap, (2) an absent expected session/row, (3) a row with missing close but otherwise present OHLC, and (4) recovery after one or multiple missing observations. Each test must assert the intended reset, carry, reseed or rejection policy for EMA, RSI, ATR and ADX. Do not change production semantics as part of this documentation review.

### Required follow-up before numerical acceptance

1. Add deterministic fixtures for a single missing close, an entirely missing expected session, consecutive missing observations, and recovery after the gap.
2. Assert production and reference output masks as well as numeric values; compare NaN locations explicitly.
3. Specify whether each indicator resets, carries state, reseeds after a complete warm-up, or rejects the segment. Do not infer the policy from library defaults.
4. Re-run the V64 workflow on the then-current branch head and inspect the completed job log and artifact. A successful run on an earlier SHA does not validate a later documentation or code commit.
5. Keep all historical price, exchange-calendar, corporate-action and FX blockers in force. No strategy or trading acceptance conclusion follows from these code-level observations.

