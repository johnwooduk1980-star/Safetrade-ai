# SAFETRADE hourly monitor — 2027-01-01 10:37 UTC

Scope: discrete verification check only. Research/paper-only. No production state, broker, live paper_state.json, AWS account, or Trading 212 access.

## V64 branch and CI
- Branch: `v64-reproducible-market-audit`
- Current branch head at check: `92566a4bd919157e31fb4e9c83fe340583f62b94`
- Latest successful V64 audit run observed: [51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`, completed 2026-12-24. Job `reproducible-audit` and all 11 reported steps completed successfully, including independent reference/FX regressions and corrected historical audit. This does not establish source-data independence or clear the outstanding row-level exceptions.
- Original V64 run [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265) completed successfully on 2026-12-07; its one job and all reported steps completed.
- The current head `92566a4...` has not yet been associated with a fresh V64 workflow run in this check.

## New public data-source research
- [Pubmarks/Datasets README](https://github.com/Pubmarks/datasets/blob/main/README.md) documents daily OHLCV series for AAPL (1980–2026) and MSFT (1986–2026), with per-symbol CSVs and a GitHub Pages CDN.
- **PROVENANCE ERRATUM (2027-01-01 11:33 UTC): Pubmarks is NOT an independent equity source.** Inspection of [scripts/python/yf/lib/main.py](https://github.com/Pubmarks/datasets/blob/main/scripts/python/yf/lib/main.py) shows the command help explicitly describes a Yahoo call and the implementation invokes `fetch_daily_ohlcv` from its `yf` package. The AAPL/MSFT datasets must therefore be rejected for this project’s independent-source requirement. They are another packaging/transformation of Yahoo-derived data, not a second provider. Do not count them as independent evidence.
- Git LFS pointer metadata (not payload hashes) was inspected:
  - AAPL `data/stocks/AAPL/ohlcv.csv`: LFS SHA-256 `39361282af353ec4b8b9f377bf8b368757b0160234f243a7c4998251f8a183ff`, declared size 529,135 bytes.
  - MSFT `data/stocks/MSFT/ohlcv.csv`: LFS SHA-256 `88959c5b65f6112e868e5c285f64216b10967a11b4df31c648017aa14000dc69`, declared size 459,636 bytes.
- These are pointer metadata hashes, not locally downloaded-file hashes. The actual CSV payloads were not retrieved. Neither instrument is independently verified.
- [Market History public-download documentation](https://getmarkethistory.com/docs/guides/download-historical-price-data) describes a recent two-year US daily-bar public route, but no payload was retrieved in this check. No API key/account was created.
- For VUSA.L/VUAG.L, [LSE Data Shop](https://marketdata.londonstockexchange.com/historical-home) offers one-off historical datasets and subscriptions; no free full-history OHLC download was verified. [EODData LSE downloads](https://eoddata.com/download.aspx?e=LSE) require registration and paid historical access. No account, subscription, or trial was started.

## Exchange-session check
The two previously flagged dates are Fridays and are not listed as Nasdaq 2025/2026 holidays in the official [Nasdaq holiday schedule](https://www.nasdaq.com/market-activity/stock-market-holiday-schedule?display=b2b) or [2025 calendar PDF](https://www.nasdaq.net/PublicPages/assets/MyMID/Trade_Calendar_2025.pdf). LSE's official [business-day guidance](https://www.londonstockexchange.com/en/resources/markets-products/business-days) states weekday operation subject to English/Welsh public holidays; neither date is an identified UK bank holiday. Treat 2025-10-24 and 2026-03-06 as expected-session candidates pending a full XLON calendar reconciliation, not as finally proven missing bars.

## Current blockers and decisions
- VUSA.L: DATA REJECTED pending independent full-history source, currency denomination evidence, all 36 disputed OHLC rows, volume anomalies, and XLON session reconciliation.
- VUAG.L: DATA REJECTED pending same, including 161 disputed OHLC rows and 45 zero-volume rows previously reported.
- MSFT/AAPL: DATA REJECTED pending actual independent payload retrieval, upstream provenance/adjustment validation, expected-session checks, and exact US-close USD/GBP observations.
- No backtest/OOS/profitability rerun is valid until all required instruments and FX evidence pass.
- Indicators, execution ledger, PaperBroker and live paper-account approval remain separate gates. No signal/order generated.
- AWS remains design-only. No AWS resources or credentials were accessed.
- Main-branch protection read returned HTTP 403 (integration permission unavailable); status not re-verified in this check. Do not change settings.
- Dependabot alerts endpoint was unavailable through the connected GitHub integration; OSV pip-audit checks completed successfully in the latest PR CI, but this is not proof that GitHub security alerts are clear.

## PR #7 / revisioned JSON state-store CI
PR #7 remains open and draft at head `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.
- PR event [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed success; state-store, persistence/fail-closed writes, S3 adapter, signed-manifest/restore, dashboard/PaperBroker reconciliation, compile steps all succeeded.
- PR event [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed success; OSV pip-audit, Pillow CVE regression, compile and full pytest command succeeded.
- PR event [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455): startup_failure, zero jobs; no platform result can be claimed from this run.
- Push event [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): Ubuntu, Windows and macOS jobs all completed successfully. Each ran revisioned JSON store multiprocessing/crash tests, ECDSA and isolated restore adversarial tests, dashboard/PaperBroker accounting reconciliation, and compilation.
- Push S3 integration [51599282749](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282749): completed success; OSV audit, Pillow regression, compile and pytest commands succeeded.
- No merge/deploy. AWS configuration is not established by mocked/integration CI.

## Safety
Preserve approved risk settings (0.5% risk/trade, 1% daily loss limit, 20% max position fraction, 5% max drawdown). Do not read or write protected production `paper_state.json`. No live/demo order. Overall status: **NO-GO / NO TRADE**.
