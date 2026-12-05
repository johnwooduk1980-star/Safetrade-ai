# SAFETRADE V50 — Independent Release-Readiness Audit

Audit branch: v50-independent-release-readiness
Baseline: V49 commit 347592a7d776bbd8b7a798de34986fcae4432de8
Baseline verification: workflow 47495861198 completed successfully on 5 December 2026.

## Release decision

NOT APPROVED FOR RELEASE OR LIVE TRADING. V49 synthetic engineering verification is a useful baseline, not proof of live-market execution, operational security, or strategy profitability. V50 is audit-only. Do not merge it, connect a live broker, enable live orders, or alter the protected paper account.

## 1. Independent review of V49 evidence

The completed V49 workflow reports 7/7 jobs successful: Ubuntu, Windows and macOS regressions; independent clean-runner recovery/accounting/stop audit; native calendar and FX audit; dashboard 30/90/180-day stress; independent 365-day soak; repeated uncertain-commit and three 32-session races; and dashboard compilation.

Retrieved job logs independently show: 6 independent restart/stop/race tests passed; 3 tests in the 180-day audit passed, including depleted-cash/fee-boundary and eight-loss lock recovery; 1 repeated recovery/race test passed; 10 dashboard integration/uncertainty/recovery tests passed; the 365-day soak passed in 236.850 seconds. Cross-platform logs include 113 PaperBroker sandbox tests, 26 revisioned-store tests and 8 session-adapter tests per platform.

The first V49 365-day attempt failed because the test expected 30 trades while its schedule produced 60. The expected count was corrected on the isolated V49 branch and the corrected run passed. This correction is disclosed. CI proves assertions passed on clean runners; it does not prove all test assumptions, market-data quality, or live execution.

## 2. Accounting and fee reconciliation

Source review: cost_per_side is 0.001 (0.10%). Entry cash debit includes entry notional plus fee; exit proceeds deduct the exit fee; trade P&L is rounded to two decimals in history. Existing tests reconcile five fresh-process round trips, 180-day ledger state, cash, open-position cost, realized P&L and fees.

Remaining limitations: trade-history P&L is rounded while cash retains floating-point precision; tests do not model broker minimum commissions, spread, FX conversion spread, stamp duty, withholding tax, partial fills or broker rejects. This is not broker-reconciled accounting.

## 3. Historical stop-loss gaps

V49 tested synthetic severe gaps. V50 adds documented SPY daily OHLC fixtures for three actual March 2020 sessions. Yahoo Finance historical rows are used for raw Open/High/Low/Close; opening-gap percentages are cross-checked against an independent gap-day summary:

- 9 March 2020: prior close 297.46, open 275.30, gap about -7.45%.
- 12 March 2020: prior close 274.36, open 256.00, gap about -6.69%.
- 16 March 2020: prior close 269.32, open 241.18, gap about -10.45%.

For a pre-existing stop above each open, the daily-bar stop-market model must fill at the worse executable session open, not at the stop or later intraday low.

Sources: https://finance.yahoo.com/quote/SPY/history/?period1=1577836800&period2=1609372800 and https://index.dinsightlab.com/sp500-gap-days/

Limitation: daily bars are not tick/order-book data. These fixtures validate event ordering and gap-open assumptions only; they do not establish actual broker fills, bid/ask execution, intraday path, market impact, or GBP FX translation.

## 4. Security, configuration and state-file protection

Positive controls observed: paper_state.json and .env are in .gitignore; the V49 tree does not contain paper_state.json; .env.example has blank API key/secret values; the app declares paper mode and inspected app/broker source has no Trading 212 order endpoint or HTTP order-post connector. The revisioned store uses an OS file lock, compare-and-swap revision, temporary-file write, file fsync, atomic replacement and POSIX parent-directory fsync. Stale browser writes fail closed.

Release blockers and limitations:

1. bot.CONFIG differs from the previously approved paper settings: current code is 0.5% risk per trade and 1% daily-loss lock; previously agreed values were 1% and 2%. Maximum position allocation (20%) and drawdown lock (5%) match. V50 does not change settings; confirm intended values before release.
2. .gitignore reduces accidental commits but does not enforce OS permissions, encryption at rest, secure backups, host isolation or deployed-state access control.
3. GitHub branch-protection settings could not be independently inspected with available permissions. Do not assume V50 is protected.
4. Workflow actions use version tags (e.g. checkout@v4) rather than immutable SHAs; dependencies use version ranges and there is no lockfile.
5. Windows does not receive the POSIX parent-directory fsync guarantee; atomic replacement is tested, but durability differs by OS.

## 5. Paper-only deployment and monitoring

The repository describes a local, button-triggered Streamlit scanner, not a continuously running service. No production deployment, persistent-host hardening, uptime monitor, alert routing, backup/restore drill or incident-response runbook was evidenced by the reviewed V49 workflow.

Before hosted paper deployment require explicit host/persistent-volume confirmation; state-file permission and secret-store verification; health checks and scan freshness/stale-price/FX-age/failed-commit alerts; a backup/restore drill with revision and ledger reconciliation; a kill switch and recovery procedure; and proof that no live credentials or order endpoint are in the deployed artifact.

## V50 status

| Workstream | Initial finding | Status |
|---|---|---|
| V49 evidence review | 7/7 jobs passed; first soak failure and correction disclosed | Reviewed; assumptions still need challenge |
| Cash, P&L and fees | Existing multi-process tests pass; V50 adds fee-focused checks | In progress |
| Historical market gaps | Three documented SPY sessions added as fixtures | In progress |
| Security/config/state | State file absent from tree; config drift identified | Blocked pending config decision and host controls |
| Paper deployment/monitoring | No production deployment or monitoring evidence found | Not demonstrated |

## Safety boundary

All V50 tests use temporary directories and synthetic/in-memory paper state. Do not read or write the protected paper_state.json, change the £50 paper account, add broker credentials, connect Trading 212, place orders, or merge to main. A green V50 CI run is not authorization for live trading.