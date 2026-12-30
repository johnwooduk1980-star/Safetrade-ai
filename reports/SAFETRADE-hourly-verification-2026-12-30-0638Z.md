# SAFETRADE hourly verification — 2026-12-30 06:38 UTC

## Decision

**NO-GO / NO TRADE.** This is one discrete verification pass. No order was submitted, no broker or Trading 212 account was accessed, no production paper state was read or written, no AWS account was accessed, and no merge or deployment was made.

## Fresh public historical-data source investigation

### AAPL and MSFT candidates

- [Pubmarks Datasets repository](https://github.com/Pubmarks/Datasets) lists daily OHLCV CSVs for AAPL (1980–2026) and MSFT (1986–2026), with public GitHub Pages download paths. Its README documents a workflow that invokes a `macrotrends` binary to build historical datasets and publishes the outputs via GitHub Pages. This is a potentially independent non-Yahoo candidate, but the reviewed public README does not establish the exact underlying market-data vendor, adjustment basis, source timestamps, licensing, or raw source provenance. Direct CSV retrieval attempts for both AAPL and MSFT failed in this run. No bytes, row counts, retrieval timestamps, or SHA-256 hashes are claimed. **Not accepted as verified data.**
- [Market History documentation](https://getmarkethistory.com/docs/guides/download-historical-price-data) documents a no-key daily OHLCV endpoint for US stocks covering the latest two years. The documentation also says full-range/bulk requests and intraday requests require an account/key. Direct endpoint retrieval was attempted for AAPL and MSFT but the web retrieval path returned an inaccessible/internal error. No raw bytes or hashes were obtained. Even if accessible, its documented no-key window does not cover the full frozen historical period and it does not provide the two London ETFs.
- [MarketParquet](https://marketparquet.com/) advertises split-adjusted US stock and ETF OHLCV. The public page exposes a free daily sample and states that the complete archive costs $79; the free sample is insufficient for the required full-history audit. No paid archive, account, or trial was obtained. Its stated US coverage does not resolve VUSA.L/VUAG.L.
- [Alpha Vantage documentation](https://www.alphavantage.co/documentation/) describes full daily history as premium and requires an API key. No key/account was requested or used.

The download attempts in this run did not produce source bytes. Therefore there are no new source-data hashes or validated rows to report. Do not treat a public documentation page or sample row as a retrieved historical dataset.

### London ETF and FX data

No independent full-history VUSA.L/VUAG.L provider with verified public downloadable OHLCV and currency/adjustment metadata was established in this pass. No exact US-session-close timestamp USD/GBP bid/ask/mid observation was retrieved. No daily/hourly FX substitute was accepted.

## V64 branch and audit status

- Branch: `v64-reproducible-market-audit`.
- Last branch head evidenced by the prior report: `64d1303ba3ba47d23b92e0ebb257d7127f2fb837`.
- The prior report commit `272632898139f671471d8c6c0f08820768a827b5` returned no push workflow runs in this pass.
- The evidenced branch head returned no combined status entries and no push workflow runs. This is **not a CI pass**; current-head CI evidence remains absent.
- Original workflow [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) and artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798) remain the reviewed baseline. No new market data was substituted and no audit rerun was performed.

Unresolved baseline findings remain: VUSA.L 36 OHLC range inversions; VUAG.L 161; 45 VUAG.L zero-volume rows and 46 rows with volume ≤1; candidate missing XLON sessions 2025-10-24 and 2026-03-06; source manifest/CSV row-count mismatch; zero excluded-row claim inconsistent with the observed exceptions. These remain unclassified until independent raw venue data, corporate-action data, and an authoritative exchange calendar are reconciled.

Indicator validation remains incomplete: numerical reproduction is not an independent oracle; production ATR SMA versus Wilder ATR needs explicit independent fixtures; RSI zero-loss NaN remains fail-closed. Custom trade-ledger parity against both production backtest entry points, including execution dates, fees and drawdown, remains outstanding. Three chronological OOS periods, all three per-side cost levels (0.10%, 0.25%, 0.50%), spread/slippage and matched-cost buy-and-hold remain unrun.

## PR #7 and CI evidence recheck

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open and draft. The latest evidenced head SHA is `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`; it has not been merged.

- Push workflow [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): Ubuntu, Windows and macOS jobs all completed successfully. Logs individually show 26 revisioned-state-store tests, 23 signature/S3 tests, and 9 dashboard/PaperBroker integration tests with 4 subtests on each platform. The macOS run log is dated 2026-12-30; Windows and Ubuntu logs are dated 2026-12-24.
- Push workflow [51599282749](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282749): completed successfully; full suite 64 passed, 4 subtests passed; OSV pip-audit reported no known vulnerabilities for that run's dependency set.
- PR workflow [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed successfully; single test job.
- PR workflow [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed successfully; logs show 26 state-store tests, 2 persistence tests, 14 S3 tests, 9 signed-manifest tests and 9 dashboard/PaperBroker integration tests (4 subtests).
- PR workflow [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455): startup_failure with no job records; no platform pass can be inferred from this run.

The successful CI is evidence for the commits/workflows above only. It does not prove current V64 branch CI or AWS production configuration. AWS remains design-only; no bucket policy, versioning, encryption, Object Lock, IAM/KMS, retention, or real restore has been configured or verified.

## Repository security / branch protection

The connected repository metadata confirms the repository is public and the linked GitHub integration has repository admin/push permissions. However, this pass did not obtain a successful branch-protection or code-scanning configuration read. Prior protection-read 403 remains unresolved; do not claim main protection is enabled or disabled and do not change repository settings without explicit approval.

## PaperBroker and stop-loss testing

The PR #7 CI logs continue to show synthetic tests for duplicate-candle idempotency, gap-through-stop at open, intraday stop at stop price, prior-close strategy exit precedence, invalid OHLC rejection, same-session entry/stop, cash/fee/trade-history reconciliation, and revisioned-store crash/restart tests. The latest successful matrix proves the named tests passed, but deeper uncertain-commit/process-restart PaperBroker coverage and full historical execution-ledger reconciliation remain incomplete.

The protected Streamlit Community Cloud paper-account export remains outstanding. Do not access `paper_state.json`. Preserve approved settings: risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%. V24 remains rejected.

## Gate result

**NO TRADE** for VUSA.L, VUAG.L, MSFT and AAPL. The independent full-history feeds, London exception/session reconciliation, exact-close FX, currency-scale provenance, independent indicator edge cases, exact production ledger/fee/execution-date reconciliation, complete OOS/cost/benchmark audit, deeper PaperBroker recovery evidence, and approved read-only paper-account state remain unresolved. No profitability claim or readiness alert is justified.
