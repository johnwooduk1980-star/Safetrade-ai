# SAFETRADE hourly verification monitor — 2026-12-30 02:39 UTC

## Decision

**NO-GO / NO TRADE.** This is a discrete scheduled verification check. No order, signal, production change, merge, deployment, broker connection, or access to the protected Streamlit paper account was made.

## V64 branch and artifact

- Branch: `v64-reproducible-market-audit`
- Current branch head at inspection: `431fb3edbb860038cf99589ce22471d5261a13b6`
- Latest inspected V64 workflow in the branch history: [51534174718](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51534174718), completed successfully on 2026-12-24 at commit `3e0ef3ba10217088a88f9bdef9377e4686edc098`.
- Workflow job: `reproducible-audit`, completed successfully.
- Its independent-reference test step ran **25 tests** successfully.
- Artifact: `17746058043`, 25 files, 2,942,290 bytes.
- Downloaded artifact ZIP SHA-256: `f07cae41ea6fa27562f79c71afc7db245f05177bb3f7c561c84158743e9e2efc`.
- Earlier artifact `16079447798` remains distinct; its previously verified ZIP digest was `8cd32669a87575194cc60fd6d4db5b2cf3aa6c67044f5672b2ad912297292c53`.

The 2026-12-24 artifact is a substantive evidence improvement over the earlier bundle: it preserves adjusted and unadjusted provider downloads, normalized file hashes, source-observation files, excluded-row files, an expected-session exception file, indicator comparison, trade ledger, equity curves and production reconciliation. However, it still uses Yahoo Finance via yfinance, so it is not independent of the original source and cannot pass the independent-feed gate. Raw provider HTTP payload bytes were unavailable from this acquisition path.

## Source manifest and row-level exceptions

Source retrieval was recorded on 2026-12-24 between 07:16:27 and 07:16:44 UTC. Hashes below are SHA-256 of normalized CSV serialization, not raw provider response bytes.

| Instrument | Currency | Adjusted / unadjusted rows | Adjusted CSV SHA-256 | Unadjusted CSV SHA-256 |
|---|---|---:|---|---|
| VUSA.L | GBP | 2,522 / 2,522 | `1dd641954cf638658a7e403e2ab7a47207739101041ba12dd3258e63f0720451` | `ac293d91768ebfa5be8f6916848ff01316e097a825c5d3195e53d3518f8e22e5` |
| VUAG.L | GBP | 1,922 / 1,922 | `7060bef97ded4cc0948dd3f679fedd49b74c3e53e94ed39c1d97538b2932fc51` | `914e37c96767291f68571228faf993d838a8a5228846f3eb31b3b5c65a2b8590` |
| MSFT | USD | 2,512 / 2,512 | `a734e9b658fb7775c79984796afdd4670d1fedf38a03eb56203a2eb24a1a21c6` | `b72c60a3c3abbbc2d7c2e2e05e4cf1319585f9b216556f7dbdca0b3733e5dd4a` |
| AAPL | USD | 2,512 / 2,512 | `936de7da90f8bf9e0e0545543f25a9d0567e47840c510105bc6115519b54ec74` | `75c935054f74973cdfb84e8a5731871de9319d728104349403ca21ec2c1bee3c` |

The 2026-12-24 audit's calendar reconciliation found:

- VUSA.L / XLON: 2,526 expected sessions; 2,522 observed; missing 2025-10-24, 2026-03-06, 2026-12-18 and 2026-12-21.
- VUAG.L / XLON: 1,926 expected sessions; 1,922 observed; the same four missing sessions.
- MSFT / XNAS: 2,512 expected, 2,512 observed.
- AAPL / XNAS: 2,512 expected, 2,512 observed.

The two previously requested missing XLON sessions remain unresolved. The two additional dates (18 and 21 December 2026) are newly recorded missing expected sessions in this snapshot. No interpolation or silent repair was made.

- VUSA.L: 37 excluded invalid adjusted OHLC rows, comprising 36 finite range inversions and one non-finite row. Zero volume and volume ≤1 counts were zero. The 37 finite-invalid rows were also invalid in the unadjusted provider output, so they cannot be attributed to adjusted-price transformation alone; venue and corporate-action corroboration is still needed.
- VUAG.L: 162 excluded invalid adjusted OHLC rows, comprising 161 finite range inversions and one non-finite row. 45 zero-volume rows and 46 rows with volume ≤1. All 162 were also invalid in the unadjusted provider output. Low/zero volume remains ambiguous without venue trade-volume evidence.

The earlier counts of 36 and 161 described finite range violations; the newer 37 and 162 exclude one additional non-finite observation per instrument. No observations were silently discarded: the artifact contains explicit source-observation and excluded-row files.

## Indicator verification

The 25-test reference suite passed in the recorded workflow. It separately exercises recursive EMA/RSI/ADX calculations, all-gain RSI NaN, all-loss RSI zero, flat-series NaN RSI/zero ATR/NaN ADX, overnight-gap true range, zero denominators, machine-precision OHLC tolerance, and missing-observation/gap behavior. The reference implementation does not simply call pandas ewm for EMA, RSI and ADX.

Production ATR remains a 14-period simple moving average of true range. Wilder ATR is separately calculated as a reference and is not substituted into the strategy. Production RSI keeps zero-average-loss as NaN; all-gain and flat RSI are therefore NaN. These behaviors are documented, but no strategy parameter tuning was performed.

## Production ledger reconciliation

The artifact records parity between the custom ledger and `bot._simulate_backtest` for trade counts, ordered net trade P&L, equity curves, ending equity and maximum drawdown across the full, frozen-train and frozen-OOS segments. It also records parity against `bot.run_backtest` for its dynamic train/test split segments.

Fee arithmetic is reconciled against ledger entry/exit fees and fee-inclusive production net P&L, but production does not expose a separate fee breakdown. Crucially, production does not expose per-trade execution dates: the audit can establish that ledger event dates map to production equity-curve sessions, not direct per-trade execution-date parity. Therefore the exact production execution-date gate remains open.

## External-source investigation

- Marilux's public download page advertises full-history daily US stock/ETF CSV exports and provides split/dividend-adjusted and unadjusted settings. Its page states free files are for non-commercial use only. No AAPL/MSFT CSV bytes were retrieved in this check, so no Marilux data hash, row count or retrieval timestamp is claimed. It remains a candidate subject to terms-of-use confirmation and actual raw-file acquisition.
- The London Stock Exchange describes its historical products as straight-from-source, unnormalised datasets available via one-off history or subscription through its Data Shop. No purchase or account was made. The free Total Market Volume product is volume corroboration only, not a substitute for OHLC history.
- Dukascopy documentation describes timestamped bid/ask FX tick downloads with millisecond UTC timestamps. No GBP/USD or USD/GBP tick observations were retrieved in this check; same-close FX remains unproven.

## Remaining gates

1. Independent, complete and lawfully retrievable OHLCV for all four instruments.
2. Row-level reconciliation of all ETF anomalies and all four missing XLON dates, with independent corporate-action and venue-volume evidence.
3. Exact US session-close FX observations for every USD conversion.
4. Direct production per-trade execution-date trace.
5. Three chronological OOS folds and 0.10%, 0.25% and 0.50% per-side cost runs, documented spread/slippage and matched-date/matched-cost buy-and-hold comparison. Do not run these as decision evidence until the source and FX gates pass.
6. Approved read-only Streamlit paper-account export remains outstanding.
7. Deeper PaperBroker recovery and state-store evidence beyond the isolated CI fixtures remains outstanding.

## CI and PR status

- State-store workflow [51599282649](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599282649): Ubuntu, Windows and macOS jobs completed successfully.
- PR #7 workflow [51599289520](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289520): completed successfully on the draft branch. PR remains open and unmerged.
- S3 integration workflow [51599289469](https://github.com/johnwooduk1980-star/Safetrade-ai/actions/runs/51599289469): completed successfully; this is mocked/integration CI, not real AWS configuration or restore evidence.
- V64 branch protection is disabled in the branch metadata. Main branch protection endpoint returned 403 (resource not accessible by the current GitHub integration); do not infer current main-branch protection from this check.
- The current V64 head has no combined status checks returned by the connected GitHub status endpoint. The successful V64 workflow above ran against an earlier commit, not the current head.

## Trading decision

**DATA REJECTED / NO-GO / NO TRADE for VUSA.L, VUAG.L, MSFT and AAPL.** No signal is enabled and no demo order is submitted. The protected Streamlit paper account remains untouched. Preserve approved risk settings: 0.5% risk per trade, 1% daily loss lock, 20% maximum position fraction and 5% maximum drawdown. V24 remains rejected.
