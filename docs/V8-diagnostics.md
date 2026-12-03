# SAFETRADE AI V8 strategy diagnostics

V8 is a research-only diagnostic workflow. It compares a small, pre-declared set of entry/exit parameter variants on the first 70% of the available history. Candidate selection uses only an internal chronological validation split inside that development segment. The final 30% is held back and evaluated once for the selected candidate.

The workflow:
- Runs on pushes to main, manual dispatch, and weekdays at 08:45 UTC.
- Evaluates VUSA.L, VUAG.L, MSFT, and AAPL using five years of daily Yahoo Finance history.
- Includes the existing simulated per-side transaction cost assumption.
- Uploads Markdown and JSON reports as a 30-day artifact.
- Never connects to Trading 212, places live orders, or modifies the paper account.

A historical holdout pass is not proof of future profitability and does not authorise live trading. Any candidate that looks promising still requires forward paper testing and independent review.
