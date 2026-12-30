# SAFETRADE hourly verification — 2026-12-30 11:39 UTC

## Decision

**NO-GO / NO TRADE** for VUSA.L, VUAG.L, MSFT and AAPL. This was a discrete check. No broker request, order, deployment, merge, production configuration change, AWS access, or protected Streamlit paper-state access occurred.

## V64 artifact re-inspection

Re-downloaded and inspected the exact artifact:

- Workflow: [47863153265](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265)
- Branch/commit recorded by artifact: `v64-reproducible-market-audit` / `95a953e9bf21ccf5510dbe5825cf0d1e039d1ca1`
- Artifact: [16079447798](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/47863153265/artifacts/16079447798)
- Artifact ZIP SHA-256: `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`
- Reinspection/retrieval: 2026-12-30 11:39 UTC. This is the artifact retrieval time, **not** the original source download time.
- Declared source: Yahoo Finance via yfinance, daily, `auto_adjust=True`, actions enabled. Source download timestamp, response bytes/hash, provider revision ID, and instrument currency metadata were not present.

The single workflow job was completed/successful, and its steps completed. This confirms the workflow ran, not that the market-data or trade-readiness gates passed.

### Artifact CSV provenance

| File | Data rows | SHA-256 |
|---|---:|---|
| VUSA_L-adjusted-ohlc.csv | 2,523 | `aa31a4b150deb7627aac56f3bad73c27047801cdb64609bcdf721ab11e74c342` |
| VUAG_L-adjusted-ohlc.csv | 1,911 | `f5718f2b500b86f9fb1684eb01fa63f7583eca78b8253678c34f1a8d6c3257f3` |
| MSFT-adjusted-ohlc.csv | 2,512 | `eb07e4472c5d3ae43c71a9f14e03ca6391f111c14f47956da043906ebfbce615` |
| AAPL-adjusted-ohlc.csv | 2,512 | `0ab08ba5bb9b2e3e244e1b1014beae2603add8ad6a9a57ec08887b8e50445e47` |
| indicator-comparison.csv | 9,406 | `ebe0d39b0a1739f439699e19bce52fd7e6791e0dc282112b84e021bcb548c22a` |
| trade-by-trade-ledger.csv | 1,005 | `df9ed0e893e59266f474515f6e53b4b990a02d80ef087a6135c8c8fb4954f069` |
| equity-curves.csv | 18,804 | `c7f4eaf6ea942dfad2236b4d9dff1f5b62033d54055407e0d9b062745a854209` |

The four instrument CSVs end 2026-12-04. Each CSV has one fewer row than the audit JSON's `source_rows` value, while the JSON reports zero excluded rows. The discrepancy remains unexplained; no original download timestamp or excluded-row register exists in this artifact.

### XLON/XNAS expected-session check

Using the installed `exchange_calendars` calendar mappings and the artifact's own first/last dates:

| Instrument | Calendar | Expected sessions | Observed | Missing |
|---|---|---:|---:|---|
| VUSA.L | XLON | 2,525 | 2,523 | 2025-10-24; 2026-03-06 |
| VUAG.L | XLON | 1,913 | 1,911 | 2025-10-24; 2026-03-06 |
| MSFT | XNAS | 2,512 | 2,512 | None |
| AAPL | XNAS | 2,512 | 2,512 | None |

Both London dates remain unresolved expected-session gaps. No interpolation or synthetic bars were made.

### ETF row exceptions

- **VUSA.L:** 36 OHLC range violations. No zero-volume or volume-at-or-below-1,000 rows. Prior row review found two anomalies coincide with non-zero dividend fields; the other 34 do not. The current artifact has no raw/as-traded file or independent venue corroboration, so corporate-action/vendor adjustment behaviour is plausible but not established.
- **VUAG.L:** 161 OHLC range violations (160 close outside [low, high], one open outside); 45 zero-volume rows; 94 rows have volume at or below 1,000. None of the 161 range exceptions has a non-zero dividend field in the artifact. Some early zero-volume observations have flat OHLC; the origin cannot be established without venue data.
- Do not repair, interpolate, or discard these observations. The 197 range anomalies and the VUAG volume exceptions remain unresolved.

### Independent-source check

A fresh public-source lookup found Pubmarks/Datasets advertises long daily OHLCV histories for AAPL and MSFT. Inspection of its GitHub workflow and package metadata showed that the OHLCV backfill invokes a package explicitly described as “Yahoo Finance daily OHLCV CLI (yfinance)” with a yfinance dependency. It is therefore **not an independent provider** relative to the V64 Yahoo source. Its CSVs are Git LFS objects; only the pointer hashes/declared sizes were retrieved, not source bytes. It cannot satisfy the independent-feed gate.

- Pubmarks dataset: https://github.com/Pubmarks/datasets
- Source workflow: https://github.com/Pubmarks/datasets/blob/main/.github/workflows/stocks-history.yaml
- CLI package metadata: https://github.com/Pubmarks/datasets/blob/main/scripts/python/yf/pyproject.toml

The fresh Stooq cross-provider attempt recorded in PR #18's CI failed for all four symbols because the provider returned a JavaScript browser-verification HTML page instead of CSV. That is an access challenge, not evidence that the source data matches or differs. Full-history LSE OHLC remains unavailable from a verified no-account/no-payment public feed; LSE historical products require Data Shop access/one-off history, and the free Total Market Volume report is not a complete OHLC history. No subscription, account, trial, or paid data was obtained.

### Indicators and ledger

The V64 branch contains separate recursive reference calculations and synthetic fixtures for all-gain RSI, all-loss RSI, flat data, zero denominators, gaps, overnight true range, exact-time FX and GBP/pence handling. The reference explicitly documents:
- Production ATR is a 14-row rolling SMA of true range; canonical Wilder ATR is seeded by an SMA then recursively smoothed. They diverge after the seed.
- Production RSI replaces zero average loss with NaN, so all-gain and flat fixtures remain NaN; all-loss RSI is zero.
- These fixtures are present in the branch, but this check did not find a completed current V64 workflow log executing the updated test module. No current test pass is claimed.

The downloaded artifact contains one custom ledger and equity curves, not a complete three-way trade-by-trade comparison against both `bot._simulate_backtest` and `bot.run_backtest`. It does not prove execution-date parity and fee/drawdown reconciliation for every instrument and segment. The updated branch script writes reconciliation and provenance outputs, but the current artifact predates that complete output shape. Preserve the frozen OOS start dates; do not substitute the dynamic 70/30 split.

## CI and PR #7

PR #7 remains open and draft: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7

Head commit checked: `a71b1075aaccad6b39153c539b4cac4cbb25b1aa`.

- Push state-store run [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): completed success on **Ubuntu, Windows and macOS**. Actual logs for all three jobs confirm 26 revisioned-store tests, 23 signed-manifest/S3 tests, 9 dashboard/PaperBroker integration tests plus 4 subtests, and successful compilation.
- PR state-store run [51599289455](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289455): `startup_failure`; GitHub returned no job records. No platform pass is inferred from this run.
- PR test run [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed success; job steps all completed.
- Push S3 integration [51599282749](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282749) and PR S3 integration [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed success. Actual logs show OSV “No known vulnerabilities found”, 2 Pillow regression tests passed, and full test suite 64 passed plus 4 subtests.
- No merge or deployment occurred. The test runs use isolated fixtures/mocked AWS interactions; they do not establish real AWS bucket, KMS, IAM, versioning, Object Lock, retention or restore configuration.

## Other blockers / controls

- The latest repository metadata does not expose branch-protection or code-scanning settings through the available GitHub action. Prior recorded status was that main and feature branch protection were disabled; no settings were changed and this run cannot independently re-confirm the current settings.
- AWS remains design/research only; no AWS account access or credentials were used.
- Streamlit Community Cloud read-only export remains outstanding. Protected `paper_state.json` was not read or written. Preserve approved risk settings: 0.5% per trade, 1% daily loss, 20% max position fraction, 5% max drawdown.
- V24 remains rejected and was not tuned or rescued.
- Daily-bar stop diagnostics remain synthetic/research-only. PR #7 integration logs confirm cases for overnight gap fills, intraday stop fills, prior-close exit precedence, invalid OHLC rejection, same-session entry/stop, duplicate-candle idempotency, and cash/fee/trade-history reconciliation.

## Gate

**DATA REJECTED / NO-GO. NO TRADE.** Independent full-history feeds, 197 ETF OHLC row explanations, both missing XLON sessions, exact XNAS-close FX, currency provenance, completed V64 edge-case CI, full three-way ledger parity, and approved read-only hosted paper-account state remain unresolved. No profitability statement or READY FOR USER REVIEW alert is justified.


## Additional current checks

The artifact's last candle is 2026-12-04. Against the latest completed session date 2026-12-29, that is 15 XLON sessions stale for VUSA.L/VUAG.L and 16 XNAS sessions stale for MSFT/AAPL. It cannot support a fresh signal screen.

Related ledger work PR #19 remains a separate draft branch. Its pull-request S3 integration run [51501103235](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51501103235) completed successfully. Its Pillow upstream verification run [51501103177](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51501103177) concluded failure: Ubuntu and Windows jobs succeeded, while macOS was cancelled. This does not establish three-platform ledger parity; no production ledger reconciliation pass is inferred.
