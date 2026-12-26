# SAFETRADE hourly verification — 2026-12-26 21:34 UTC

## Decision
**NO-GO / NO TRADE.** No signal was generated and no order was submitted. The protected Streamlit Community Cloud `paper_state.json` was not read or modified. This is one discrete verification check.

## V64 audit artifact inspection
- Research branch: `v64-reproducible-market-audit`; current head observed: `a79fd7254a3817024d8dc82d18a5c7657e82301d`.
- Latest comprehensive audit run inspected: [workflow 51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`, completed successfully on 2026-12-24. Artifact 17746058043, GitHub artifact digest `sha256:f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`.
- The originally cited [workflow 47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) completed successfully on 2026-12-07; its single Ubuntu job succeeded. It is historical evidence only, not a fresh-data validation.
- Inspected the downloaded 2026-12-24 artifact. The CSV hashes in `audit.json` are hashes of normalized CSV serializations, **not raw provider response hashes**. The report explicitly says yfinance does not expose original HTTP response bytes in this acquisition path. Provider download timestamps are recorded. No independent provider was used: all four feeds are Yahoo Finance via yfinance.
- Calendar reconciliation in that artifact:
  - VUSA.L: 2,522 observed / 2,526 expected XLON sessions; missing 2025-10-24, 2026-03-06, 2026-12-18 and 2026-12-21. 37 adjusted OHLC invalid rows (37 finite range inversions, plus one additional non-finite row counted in the invalid total); zero zero-volume/volume<=1 rows.
  - VUAG.L: 1,922 observed / 1,926 expected XLON sessions; same four missing dates. 162 adjusted OHLC invalid rows (161 finite range inversions plus one non-finite row); 45 zero-volume rows and one volume=1 row.
  - MSFT and AAPL each reconciled to the XNAS calendar in that Yahoo-derived dataset, with no flagged OHLC range anomalies. They are still not independently sourced.
  - The two adjusted/unadjusted Yahoo transformations are not independent providers. Similar anomalies in both transformations do not establish whether the cause is exchange data, vendor processing, or corporate-action handling.
- `missing-expected-sessions.csv` records the eight instrument/date gaps above. They remain candidate feed gaps; this audit does not prove the instrument itself did not trade.
- The audit documents EMA/RSI/ADX separate recurrences and ATR SMA versus Wilder ATR. Its fixtures expect RSI NaN for all-gain and flat series because production maps zero average loss to NaN; all-loss RSI is 0; zero true range gives ATR 0 and ADX NaN; overnight gaps contribute to true range.
- Ledger comparison against `bot._simulate_backtest` matches trade counts, fee-inclusive net P&L sequence, equity curve, ending equity and drawdown for the tested segments. However production does not expose per-trade entry/exit dates or a separate fee breakdown, so exact production execution-date/fee reconciliation is **not independently certifiable**. `bot.run_backtest` uses its default 70/30 split and does not align with the frozen OOS start dates; the audit instead uses `_simulate_backtest` for frozen OOS segments.
- The audit is not a profitability validation. No fresh multi-cost/three-period OOS audit was run because the source and FX gates remain blocked.

## Current lawful public-source check
- [LSE's VUSA instrument page](https://www.londonstockexchange.com/en/quote/etps/VUSA/vanguard-funds-plc) confirms the listing identifier, XLON MIC, ISIN IE00B3XXRP09, GBP trading price and current quote metadata. This is a current instrument/quote page, not a full historical OHLCV download.
- [Vanguard's VUSA product page](https://www.vanguard.co.uk/professional/product/etf/equity/9503/sp-500-ucits-etf-usd-distributing) confirms the GBP LSE listing and separately identifies the USD LSE line as VUSD.L. Currency/listing identity must not be inferred from the fund's USD base currency.
- [LSE Data Shop](https://marketdata.londonstockexchange.com/historical-home) advertises one-off and subscription historical datasets. Its no-charge Total Market Volume product is volume-only and cannot provide the required full OHLC series.
- [EODData LSE download page](https://www.eoddata.com/download.aspx?e=LSE) requires registration for its download workflow; long history is purchasable. No account was created and no data was purchased.
- No lawfully accessible, complete, independently sourced daily OHLC history was obtained for the four-instrument set. No exact US-session-close USD/GBP observations were obtained. **All four datasets remain DATA REJECTED for the requested audit.**

## PR #7 and CI
- [PR #7](https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7) remains open, draft and unmerged at head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.
- Its current diff includes strategy changes (EMA200 alignment, ADX entry filter, exit threshold changes and ATR stop/trailing rules) as well as backup code. This is not infrastructure-only. No strategy changes were accepted, and no merge/deployment was performed.
- [Revisioned-store matrix run 51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455): Ubuntu and Windows jobs completed successfully; macOS was cancelled. Overall workflow therefore failed. The cancelled macOS job is not counted as passed; no completed rerun evidence was visible in this check.
- [S3 integration run 51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed successfully; OSV pip-audit, Pillow regression, compile and full test suite steps all succeeded.
- [PR persistence run 51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed successfully; state-store, persistence, S3 adapter, signed-manifest, dashboard/PaperBroker and compile steps succeeded.
- The prior repository verification report recorded Ubuntu 26 state-store tests, Windows 26 (with two POSIX-only tests skipped), 23 signed-manifest/S3 tests and 9 dashboard/PaperBroker tests plus four subtests on each successful matrix platform. These counts belong to that prior log capture, not the cancelled macOS leg of run 51599289455.
- [V64 branch settings](https://github.com/johnwooduk1980-star/Safetrade-ai/tree/v64-reproducible-market-audit) are unprotected per GitHub's branch response. Main was also returned as `protected: false` in the branch response during this check. No settings were changed.
- OSV scan success is evidence only for the dependency snapshot scanned; no broader claim about all GitHub security alerts is made.

## Outstanding blockers / preserved boundaries
1. Independent full-history data for VUSA.L, VUAG.L, MSFT and AAPL; row-level attribution for all 37/162 adjusted ETF invalid rows; official instrument-level confirmation for all four candidate missing sessions.
2. Exact timestamp-aligned USD/GBP market observations for every eligible US close; daily FX is insufficient.
3. Provider-backed GBP/GBp/GBX/GBXP currency metadata and scale verification for each source.
4. Production per-trade execution-date and fee trace; run_backtest frozen-split parity.
5. Complete independent PaperBroker uncertain-commit/restart/duplicate-candle and ledger tests.
6. macOS revisioned-store CI completion.
7. PR #7 signer service/trust-key provisioning remains absent. AWS resources, KMS, IAM, bucket policies, versioning, Object Lock, lifecycle, public-access blocking, TLS-only policy and a real restore have not been configured or verified.
8. The live paper-account export remains outstanding and has not been accessed. Approved settings remain risk_per_trade 0.5%, daily_loss_limit 1%, max_position_fraction 20%, max_drawdown 5%.
9. V24 remains rejected. No production settings, live account state, broker connection, deployment or main-branch merge was touched.

**Overall status: NO-GO / NO TRADE.** No order may be proposed until all user-defined independent-data, indicator, FX, ledger, account-export and PaperBroker gates are evidenced.