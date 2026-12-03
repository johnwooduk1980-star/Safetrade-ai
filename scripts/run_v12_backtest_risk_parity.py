from __future__ import annotations

import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bot

OUT = Path("test-results")
OUT.mkdir(exist_ok=True)


def main():
    equity, cash, entry, stop_distance, fee = 1000.0, 1000.0, 100.0, 10.0, 0.001
    expected_risk_per_share = 10.0 + 100.0 * fee + 90.0 * fee
    expected = min(
        (equity * bot.CONFIG["risk_per_trade"]) / expected_risk_per_share,
        equity * bot.CONFIG["max_position_fraction"] / entry,
        cash / (entry * (1 + fee)),
    )
    actual = bot._risk_sized_quantity(equity, cash, entry, stop_distance, fee)
    assert math.isclose(actual, expected, rel_tol=1e-12)

    # PaperBroker must use the shared sizing helper.
    state = {
        "starting_cash": equity, "cash": cash, "positions": {}, "trades": [],
        "watchlist": [], "day_start_equity": equity, "day": str(bot.date.today()),
        "peak_equity": equity, "locked": False,
    }
    broker = bot.PaperBroker(state)
    assert broker.buy("TEST", entry, stop_distance / entry)
    paper_qty = float(broker.positions["TEST"]["quantity"])
    assert math.isclose(paper_qty, expected, rel_tol=1e-12)

    # The historical simulator must use the same shared sizing helper.
    source = (ROOT / "bot.py").read_text()
    sim = source.split("def _simulate_backtest", 1)[1]
    assert "_risk_sized_quantity(" in sim
    assert "qty_risk = risk_budget / stop_distance" not in sim

    report = {
        "audit_version": "V12",
        "checks": [
            {"name": "shared_fee_aware_quantity_formula", "status": "PASS", "quantity": actual},
            {"name": "paper_broker_uses_shared_sizing", "status": "PASS", "quantity": paper_qty},
            {"name": "backtest_uses_shared_sizing", "status": "PASS"},
        ],
        "passed": 3,
        "failed": 0,
        "note": "Parity regression only; not a profitability test. No user paper_state.json is loaded or written.",
    }
    (OUT / "v12-backtest-risk-parity.json").write_text(json.dumps(report, indent=2))
    (OUT / "v12-backtest-risk-parity.md").write_text(
        "# V12 backtest/paper risk-sizing parity\n\n"
        "All three regression checks passed. Both execution paths use the same fee-aware sizing helper.\n\n"
        f"Expected and paper quantity: {actual:.10f}\n\n"
        "This verifies sizing parity only; it does not prove profitability or eliminate gap risk.\n"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
