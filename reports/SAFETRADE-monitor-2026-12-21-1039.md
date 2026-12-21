# SAFETRADE verification monitor — 2026-12-21 10:39 UTC

## Decision

**DATA REJECTED / OVERALL NO-GO / NO TRADE.** This is an evidence and engineering update, not a profitability assessment. No order, broker connection, deployment, merge, production configuration change, or protected paper-state access occurred.

## V64 branch and workflow evidence

- Branch: `v64-reproducible-market-audit`
- Current branch HEAD at check: `f23dd396bc7873819d0424be6c259286a6218a78`
- Latest code-bearing V64 run: [workflow 50257749856](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856), commit `912ae47f9558d5a0e1319753a4f8d1a0336e82a5`, completed successfully on 2026-12-18.
- Job `155008480301`: completed success. The actual log records **25/25 V64 indicator/reference/FX tests passed**, followed by successful compile, audit and artifact-upload steps.
- Current HEAD is 27 commits ahead of the tested code-bearing commit; the intervening changes in the comparison are report/documentation additions only. The path-filtered V64 workflow did not run on the current report-only HEAD. No fresh CI result is claimed for `f23dd396...`.
- Original user-referenced run [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265), commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`, is completed success, but its artifact 16079447798 contains only eight files and omits the later source manifests, observation/exclusion registers, missing-session file and production reconciliation output. It is not sufficient evidence by itself.
- I downloaded and inspected the later complete artifact [17209360473](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/50257749856/artifacts/17209360473). ZIP SHA-256: `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`. It contains 25 files, including adjusted and unadjusted source CSVs, row-level observations/exclusions, missing sessions, indicator comparisons, equity curves, trade ledger and production reconciliation.

## Data provenance and row-level results

The later artifact still uses **Yahoo Finance via yfinance**. Its adjusted and unadjusted downloads are two representations from one provider, not independent sources. Download completion timestamps are preserved below; these are not current data.

| Instrument | Quote currency | Adjusted rows | Adjusted download completed UTC | Adjusted SHA-256 |
|---|---|---:|---|---|
| VUSA.L | GBP | 2,524 | 2026-12-18 08:33:11.031657 | `5473d2df926c5ceafee900d529819981ba9e05a5fe15858bd8d21fc1e753fa39` |
| VUAG.L | GBP | 1,920 | 2026-12-18 08:33:13.663940 | `9dc9a055398fc50a53a891f63ba121e2f0654ed6a36f8fad5399e6bc405a0bec` |
| MSFT | USD | 2,513 | 2026-12-18 08:33:15.751212 | `c3cc95806d46526414d5f3aa6c0721bb4841f6b23d37f1c94fd45555f72e42a2` |
| AAPL | USD | 2,513 | 2026-12-18 08:33:18.469710 | `9881a51bf6e9d3a7a52a141a3e7c39a7731fcc22869e6eeb0f2ec5ae617ae3` |

Unadjusted hashes are recorded in the artifact manifest: VUSA.L `5b017abe8ff67a3a881eabb93b7dfbe55410685950757a3365bfaebded5adaa5`; VUAG.L `7551f683eba3c29d3d005e728f0a249ca96a6f7f3b75357a96a22f6814eb4d8d`; MSFT `4dc6222d00be834810fbd9e3c419ce1bdadacc9cb7ebdb5e474628c29da3ee13`; AAPL `d671b4333dcca60a3b2078de0714794dc107231f957b101615377955510a36a6`.

### London ETF exceptions

- **VUSA.L:** 36 material OHLC range inversions. All 36 also appear invalid in the same-provider unadjusted file. No zero/low-volume observations. The 36 dated exceptions are retained in `VUSA_L-excluded-rows.csv`; no repair or interpolation was made.
- **VUAG.L:** 161 material OHLC range inversions, also present in the same-provider unadjusted file; 45 zero-volume and one volume-one observation (46 rows with volume <=1). All are retained in the source-observation and exclusion registers.
- Because the range inversions occur in both adjusted and unadjusted Yahoo files, the adjustment transformation alone is not established as the cause. No causal corporate-action attribution is made; the observations remain invalid pending independent raw venue data. Zero/low volume remains unresolved between sparse/no trading and vendor volume omissions.
- Calendar reconciliation in the artifact records these XLON candidate omissions for both ETFs:
  - **2025-10-24** — expected XLON session; absent in adjusted and unadjusted Yahoo files.
  - **2026-03-06** — expected XLON session; absent in adjusted and unadjusted Yahoo files.
  - **2026-12-17** — absent in the Yahoo snapshot, but later public page cross-checks show a completed session row; classify this as a source-snapshot/vendor omission requiring refresh, not a confirmed exchange closure.
- The 2026-12-18 retrieval occurred during the London session; the incomplete session row is explicitly excluded, not treated as a completed candle. The artifact's latest eligible London session is 2026-12-16.
- MSFT and AAPL reconcile to the artifact's XNAS-requested calendar (library-resolved XNYS alias) with no missing sessions in the covered period; their latest source session is 2026-12-17. Neither has an 18 December completed candle in this artifact.

## Indicator and ledger evidence

- The 25 completed tests cover EMA/RSI/ATR/ADX reference calculations, all-gain/all-loss/flat fixtures, zero denominators, missing observations, overnight gaps, invalid OHLC, GBP/pence conversion and exact-timestamp FX rejection.
- Production ATR remains a rolling SMA of true range; Wilder ATR is separately reported and is not interchangeable. RSI remains NaN when average loss is zero (including all-gain and flat fixtures); do not fill it silently.
- The research ledger has 20 reconciliation rows (four instruments × five segments). All 20 report matching trade count, net P&L sequence, equity curve, ending equity and drawdown against `bot._simulate_backtest`; all 20 report the exposed `production_exposed_fields_match` flag true. The applicable `bot.run_backtest` full/dynamic segments reconcile; frozen segments are separately compared rather than substituted.
- **Still not independently proven:** production does not expose per-trade entry/exit execution timestamps or fee components. The ledger dates are recorded by the research implementation and checked against production equity-curve sessions, but direct production execution-date equality and independently exposed fee-component equality cannot be certified.
- Frozen OOS outputs are native quote units and are unvalidated research figures only: VUSA.L (start 2023-12-12, 63 trades, end 9,909.91 GBP, drawdown -3.820%, fees 217.59); VUAG.L (2024-09-04, 36 trades, end 9,885.67 GBP, drawdown -3.708%, fees 135.87); MSFT (2023-12-08, 32 trades, end 10,067.45 USD, drawdown -2.540%, fees 87.61); AAPL (2023-12-08, 45 trades, end 9,987.71 USD, drawdown -2.441%, fees 103.89).
- Three chronological OOS windows, 0.10%/0.25%/0.50% per-side cost matrix, documented spread/slippage and exactly matched buy-and-hold benchmarks have not been established. Do not infer profitability from the single frozen OOS output.

## Independent-source acquisition

GetMarketHistory is a candidate for **US recent-history spot validation only**: its documentation states that no-key daily US stock bars cover the latest two years; older full-history ranges and other timeframes require a key. Its terms describe raw as-traded prices and permit internal research use. It does not supply VUSA.L/VUAG.L and does not satisfy the full frozen ten-year history or exact-close FX requirement. The API download was not successfully retrieved in this check, so no source file, row count, retrieval timestamp or SHA-256 is claimed. See:
- https://getmarkethistory.com/docs/guides/download-historical-price-data/
- https://getmarkethistory.com/docs/terms

No qualifying independent full-history feed for all four instruments was obtained. No accounts, trials, subscriptions, API keys or credentials were created or requested.

## PR #7, PaperBroker and state-store CI

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains **open and draft**, head `6c9046111b04f31a73f001e560f01effb2c40e00`. No merge/deploy.

Completed runs on that head:
- Push: [47923529121](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923529121) — Ubuntu, Windows and macOS matrix all completed success.
- Pull request: [47923539109](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539109) — Ubuntu, Windows and macOS matrix all completed success.
- Push integration: [47923529127](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923529127) — completed success.
- Pull-request persistence: [47923539068](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539068) — completed success.
- Pull-request integration: [47923539230](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47923539230) — completed success.

Actual job logs confirm, on each OS matrix job, **26 revisioned JSON-store tests** and **9 PaperBroker/dashboard integration tests plus 4 subtests**; the Ubuntu log also confirms 14 S3 adapter tests and 9 signed-manifest tests. The separate PR persistence job log reports **62 tests passed plus 4 subtests**, and `pip-audit` reported **no known vulnerabilities** for the dependencies in that PR-head run. These are completed historical CI results, not evidence of live AWS setup or current main-branch security-alert status. The PaperBroker integration fixtures include risk-lock blocking, cash/position cost reconciliation, duplicate-candle idempotency, intraday stop, overnight gap, strategy-exit precedence, same-session entry/stop and invalid-OHLC fail-before-mutation.

## Security, AWS and production account

- GitHub branch metadata currently reports `protected=false` for both `main` and `v64-reproducible-market-audit`. No repository settings were changed.
- The connected GitHub read interface does not provide a reliable current code-scanning/Dependabot alert inventory; treat repository alert status as **unverified**. The PR-head `pip-audit` result above is limited to that run.
- AWS remains design/research only. No AWS credentials or account access are available; no bucket, KMS key, IAM policy, Object Lock, versioning, public-access block or real restore is claimed configured or verified.
- The Streamlit Community Cloud read-only paper-account export remains outstanding. Protected production `paper_state.json` was not read, written, reset or modified. No balance, positions, trades or account state are inferred.
- Preserve approved risk settings: `risk_per_trade=0.5%`, `daily_loss_limit=1%`, `max_position_fraction=20%`, `max_drawdown=5%`. V24 remains rejected.

## Gate disposition

**NO TRADE.** The combined data gate remains blocked by independent full-history OHLC, unresolved ETF range exceptions and two candidate XLON omissions, exact-close USD/GBP FX, direct production execution-date/fee reconciliation, and the approved read-only paper-account export. No fresh completed-candle signal is eligible for user review. No order was submitted.
