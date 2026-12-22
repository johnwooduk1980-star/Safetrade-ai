# SAFETRADE hourly engineering monitor — 2026-12-22 05:35 UTC

## Decision

**NO-GO / NO TRADE.** This was a discrete verification check. Research-only. No orders, broker access, production deployment, merge, AWS operation, production configuration change, or access to the protected Streamlit `paper_state.json`. V24 remains rejected.

## Branch and CI evidence

- Research branch: `v64-reproducible-market-audit`
- Current branch HEAD: `1a2a41938a4e033a4663a6c2b79f08c6bf1e332c`
- Latest commit message: documentation-only monitor report, 2026-12-22 03:36 UTC.
- Queried completed push and pull_request workflow runs for this exact HEAD: **none returned**. This means no fresh CI evidence exists for the current HEAD; it is not a test pass.
- The preceding report at `research/SAFETRADE_HOURLY_MONITOR_2026-12-22_0336Z.md` remains the source of the artifact-level findings. Its prior audit-code commit and completed test evidence must not be conflated with this latest documentation HEAD.

## Existing market-data findings — unchanged

The preceding audit inspected artifact 17209360473 (ZIP SHA-256 `64c7ecd479883a08a6f5fab057529d7841cfea6ff6568f399944bdd0b0d16175`), superseding requested artifact 16079447798.

| Instrument | Rows | OHLC range exceptions | Zero volume | Volume <= 1 | Excluded |
|---|---:|---:|---:|---:|---:|
| VUSA.L | 2,524 | 36 | 0 | 0 | 37 |
| VUAG.L | 1,920 | 161 | 45 | 46 | 162 |
| MSFT | 2,513 | 0 | 0 | 0 | 0 |
| AAPL | 2,513 | 0 | 0 | 0 | 0 |

Source was Yahoo Finance/yfinance. Adjusted and unadjusted files are transformations from one provider, not independent feeds. The OHLC exceptions are unresolved and remain rejected. The incomplete 2026-12-18 candle was excluded as an incomplete session observation, not silently repaired.

Candidate absent XLON sessions recorded by the preceding report:
- 2025-10-24 — unresolved.
- 2026-03-06 — unresolved.
- 2026-12-17 — source-snapshot discrepancy requiring reconciliation.

No missing bar was synthesized. VUAG low/zero-volume observations remain separately flagged; volume alone does not validate OHLC. Hashes and retrieval times for the source CSV members are recorded in the preceding report.

## Indicator, ledger and FX evidence

The preceding run reported 25 independent indicator/FX tests passing on the tested audit-code commit. It documents production ATR as rolling SMA of true range versus Wilder ATR, and production RSI NaN when average loss is zero. It reported aggregate ledger/equity/fee/drawdown agreement over 20 instrument/segment rows, but direct production execution-date and fee-component traceability remain uncertified.

USD conversion remains blocked: no timezone-aware USD/GBP quote was obtained at the exact eligible MSFT/AAPL session-close timestamp. Frozen OOS periods and three-window/multi-cost/buy-and-hold comparisons were not rerun because source acceptance remains blocked.

No strategy parameters were changed.

## PR #7 and cross-platform CI

- PR #7 remains OPEN, DRAFT, unmerged and undeployed: https://github.com/johnwooduk1980-star/Safetrade-ai/pull/7
- PR head: `6c9046111b04f31a73f001e560f01effb2c40e00`
- No new push or pull_request workflow run was returned for that head during this check.
- Historical runs 47923529121 (push) and 47923539109 (pull_request) completed successfully. These are historical 7–8 December results, not fresh current-head evidence.
- Historical platform matrix: Ubuntu, Windows and macOS each completed 26 revisioned-state-store tests; Windows had two platform-specific skips. Signed-manifest/S3 suite: 23 tests per platform. Dashboard/PaperBroker integration: 9 tests plus 4 subtests per platform.
- No new test count is claimed for this check.

PR #7 still requires independently administered signer/trusted-key provisioning, adversarial restore evidence and real AWS configuration/restore proof. AWS resources remain unconfigured/unverified.

## Repository controls and security scanning

Prior report recorded branch protection disabled for main and feature branches and an empty ruleset list. This check did not change repository settings. Dependabot and code-scanning alert status remains unverified because the available GitHub integration lacks access to those alert endpoints. No clean scan is claimed.

## Current blockers

1. No independent complete 10-year OHLC feed for VUSA.L/VUAG.L; public LSE historical data access requires paid access.
2. Full frozen-period MSFT/AAPL independent raw history not established from an accessible no-key source.
3. Disputed ETF OHLC rows, low-volume observations and XLON session gaps unresolved.
4. Exact US-close USD/GBP observations unavailable.
5. Direct production execution-date and fee-component reconciliation unavailable.
6. Complete three-period OOS, 0.10%/0.25%/0.50% per-side cost, spread/slippage and matched buy-and-hold comparisons not run.
7. Current Streamlit paper-account export remains outstanding and unapproved; protected live state was not accessed.
8. Fresh current-HEAD CI evidence absent; GitHub security alert status unverified.

All four instruments remain **DATA REJECTED** for trade-readiness. No instrument is READY FOR USER REVIEW.

Preserve approved risk limits: 0.5% risk per trade, 1% daily loss limit, 20% maximum position fraction, 5% maximum drawdown. No order was proposed or submitted.
