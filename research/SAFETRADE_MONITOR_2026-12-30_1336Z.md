# SAFETRADE discrete verification report — 2026-12-30 13:36 UTC

## Decision

**OVERALL NO-GO / NO TRADE.** This is one discrete verification check. No orders, signal enablement, broker access, hosted paper-account export, protected `paper_state.json` access, AWS access, deployment, production changes, main-branch merges or strategy tuning occurred.

## V64 branch and archived audit

- Current research branch head at check: `956a9d47747bdeef4f135d22d40df98ea2e2f4a2` (commit time 11:41:43Z).
- No push or pull_request workflow runs were returned for that head. The last successful V64 workflow remains [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265), on commit `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`, with artifact [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265).
- Re-downloaded and inspected the eight-file artifact. ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53` (matches GitHub artifact digest). The archive was generated 2026-12-07 16:11Z; this is not proof of the original provider download time.
- Declared source: Yahoo Finance via yfinance, daily, `auto_adjust=True`, `actions=True`. It is not independent historical data.

### Archived data checks

| Instrument | CSV rows | OHLC range exceptions | Zero volume | Volume ≤1 | Volume <100 |
|---|---:|---:|---:|---:|---:|
| VUSA.L | 2,523 | 36 | 0 | 0 | 0 |
| VUAG.L | 1,911 | 161 | 45 | 46 | 56 |
| MSFT | 2,512 | 0 | 0 | 0 | 0 |
| AAPL | 2,512 | 0 | 0 | 0 | 0 |

The original `audit.json` reports source_rows one higher than each corresponding CSV count (2,524/1,912/2,513/2,513) while claiming zero excluded invalid/incomplete rows. That provenance/count discrepancy remains unresolved. The original provider response bytes, source retrieval timestamp and vendor revision ID are absent.

Row-level exception register (244 unique flagged rows; original OHLCV values preserved, no repair/drop): `SAFETRADE_V64_row_exceptions_2026-12-30.csv`; SHA-256 `758ca1c37a6a7961a6613c698379c1a748e3e56c3239c77b84cc13d2818a36ae`. It separately flags the 36/161 OHLC range exceptions, zero-volume, volume ≤1 and volume <100.

No row-by-row cause can yet be attributed to corporate action versus provider adjustment behaviour. The 36/161 range failures are invalid candle geometry in this export; adjustment behaviour is only a hypothesis pending raw/unadjusted provider data and event factors. VUAG's 45 zero-volume / 11 positive-but-below-100 rows require exchange volume corroboration. No values have been normalised or removed.

### Expected XLON sessions absent in both ETF files

- **2025-10-24 (Friday): absent** from both VUSA.L and VUAG.L.
- **2026-03-06 (Friday): absent** from both VUSA.L and VUAG.L.

Both dates are normal weekdays and are not among the LSE's published 2025/2026 full-day closures; independent XLON calendar listings classify both as open. The LSE business-days page states that trading normally operates each weekday except its listed public/bank-holiday impacts. These are therefore expected-session omissions in the archived series, not confirmed exchange holidays. Instrument suspension, source omission or other cause remains unproven. No missing candles were inserted.

## Fresh independent-source search

- [StockAnalysis VUSA](https://stockanalysis.com/quote/lon/VUSA/history/), [VUAG](https://stockanalysis.com/quote/lon/VUAG/history/), [MSFT](https://stockanalysis.com/stocks/msft/history/) and [AAPL](https://stockanalysis.com/stocks/aapl/history/) identify S&P Global Market Intelligence as the historical data source. The visible history selector is six months, not the complete 2016/2019-to-current history required; this is a recent cross-check candidate only, not a complete accepted feed.
- [Marilux AAPL](https://marilux.dev/en/data/AAPL/) and [MSFT](https://marilux.dev/en/data/MSFT/) advertise full daily history free (5,863 trading days through 2026-12-29) with split/dividend adjustment and CSV output. The download links led to a dynamic configuration page, not retrievable CSV bytes in this run. No account, trial, paid plan or API key was created/used. Therefore no raw data file, retrieval hash or row-level reconciliation is claimed. The provider's documented daily bars use US Eastern trading dates; its source and adjustment conventions still need comparison with a second provider.
- [LSE Historical Analytics Data Products](https://www.londonstockexchange.com/en/markets-products/market-data/historical-analytics-data-products) and the [LSE Data Shop](https://marketdata.londonstockexchange.com/historical-home) offer official historical products by one-off purchase or subscription. No purchase/account was made. The free LSE T+1 volume product is not a substitute for OHLC.
- No exact-timestamp USD/GBP FX observations were retrieved. Daily FX candles and hourly bar-start timestamps remain insufficient for the exact XNAS close requirement.
- Currency/scale is not yet independently reconciled across all four source files. No GBP/GBp/GBX/GBXP conversion was applied to the archived series.

## Indicator, ledger and market-screen gates

The artifact's zero-difference indicator comparison is not an independent canonical-formula test; its own reference implementation repeats the production smoothing choices. The current reference module distinguishes production rolling-SMA ATR from Wilder ATR, but all-gain, all-loss, flat, zero-denominator and gap fixtures have not been evidenced as completed on the current branch head. RSI zero-loss NaN remains unresolved as a strategy convention. The artifact does not prove three-way parity among the custom ledger, `bot._simulate_backtest` and `bot.run_backtest` for every instrument/segment, including dates, fees, ending equity and drawdown. No new backtest, three-OOS, multi-cost or matched-cost buy-and-hold run was performed.

The archived market data ends 2026-12-04. The latest completed session before this check was 2026-12-29: the archive is 15 XLON sessions stale and 16 XNAS sessions stale. Current public pages show 2026-12-29 as the latest completed close; 2026-12-30 London and US sessions were not complete at this check. No fresh signal was calculated.

## PR #7 and state-store CI

PR [#7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open, draft and unmerged; head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

- S3 integration push [51599282749](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282749): success.
- S3 integration pull_request [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): success.
- SAFETRADE PR workflow [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): success.
- Revisioned-store matrix push [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): all three jobs now completed successfully. Ubuntu job 162920770795: 26 store tests, 23 signed-manifest/S3 tests, 9 dashboard/PaperBroker tests plus 4 subtests. Windows job 162920769763: same counts, with two POSIX-only directory-fsync tests skipped. macOS job 162920767420: same counts, all passed. Windows and Ubuntu logs are dated 2026-12-24; the macOS retry log is dated 2026-12-30 00:31Z. No platform is marked passed without its completed job log.
- Separate revisioned-store pull_request run [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455) ended `startup_failure` with no job records. This remains a workflow-level blocker.
- PR #7's matrix checks cover isolated store, signature, S3 and dashboard fixtures; they do not establish a real AWS restore or production account export.

PR [#19](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/19) remains a separate draft ledger branch (`7a4308234685cc1735278caa768ab8dfe414c8fd`), not merged. Its S3 integration check passed; its Pillow upstream security workflow [51501103177](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51501103177) failed because macOS was cancelled while Ubuntu and Windows succeeded. Its ledger work is not a completed production three-way reconciliation.

## Security and protected state

- The V64 branch API reports `protected=false`; repository rulesets endpoint returned an empty list. The main-branch protection endpoint returned HTTP 403 (integration access denied), so main protection could not be freshly verified here. No repository settings were changed.
- Dependency audit in the completed PR #7 S3 integration logs reported no known vulnerabilities; this is not a complete current Dependabot/code-scanning alert inventory.
- AWS remains design-only. No AWS credentials, bucket, KMS signer, IAM policy, Object Lock, versioning or real restore were accessed or verified.
- The hosted Streamlit paper-account export remains outstanding. The protected live `paper_state.json` was not read or changed. Preserve approved risk settings: 0.5% risk/trade, 1% daily loss lock, 20% maximum position fraction, 5% max drawdown. V24 remains rejected.

## Gate result

- VUSA.L: **DATA REJECTED** — 36 OHLC range exceptions, two missing expected sessions, no accepted independent full-history OHLC and no complete currency/volume provenance.
- VUAG.L: **DATA REJECTED** — 161 OHLC range exceptions, 45 zero-volume and 11 low-positive-volume rows, two missing expected sessions, no accepted independent full-history OHLC and no complete currency/volume provenance.
- MSFT: **DATA REJECTED** — no retrieved independent full-history CSV and no exact XNAS-close USD/GBP.
- AAPL: **DATA REJECTED** — no retrieved independent full-history CSV and no exact XNAS-close USD/GBP.

**Overall NO-GO / NO TRADE.** No demo order, automatic signal or READY FOR USER REVIEW alert is justified.