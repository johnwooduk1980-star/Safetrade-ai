"""Shared research-only daily-bar execution path used by the Streamlit dashboard."""
from __future__ import annotations

from copy import deepcopy

from research.daily_bar_position import evaluate_position_session
from research.scan_idempotency import has_processed_candle, mark_candle_processed


def process_dashboard_session(broker, state, ticker, session_date, ohlc_gbp, prior_signal):
    """Apply one completed session using prior-close signals and session OHLC.

    The caller must supply the signal calculated from candles strictly before
    session_date, and the current session's GBP-converted OHLC. Account changes
    remain paper-only and the candle marker is written into the same in-memory
    snapshot that the dashboard persists through its revisioned state adapter.
    """
    if has_processed_candle(state, ticker, session_date):
        return {"action": "skip_duplicate", "signal": prior_signal["signal"]}

    required = ("open", "high", "low", "close")
    if not isinstance(ohlc_gbp, dict) or any(key not in ohlc_gbp for key in required):
        raise ValueError("GBP session OHLC must contain open, high, low and close.")
    opening, high, low, close = (float(ohlc_gbp[key]) for key in required)
    if not all(value > 0 for value in (opening, high, low, close)):
        raise ValueError("GBP session OHLC values must be positive.")
    if high < max(opening, low, close) or low > min(opening, high, close):
        raise ValueError("GBP session OHLC geometry is inconsistent.")

    before_state = deepcopy(state)
    before_positions = deepcopy(broker.positions)
    before_cash = broker.cash
    action = "No action"
    reason = prior_signal.get("reason", "No prior-close signal")
    try:
        if ticker in broker.positions:
            held = broker.positions[ticker]
            decision = evaluate_position_session(
                state,
                ticker,
                session_date,
                stop_price=float(held["stop"]),
                session_open=opening,
                session_high=high,
                session_low=low,
                prior_close_strategy_exit=prior_signal["signal"] == "SELL",
            )
            if decision["action"] == "exit":
                sold = broker.sell(ticker, decision["fill_price"], decision["reason"])
                action = ("Paper sell — " + decision["reason"]) if sold else "Paper sell rejected — position unchanged"
                reason = decision["reason"]
            else:
                new_stop = broker.update_trailing_stop(
                    ticker, decision["next_session_trailing_reference"], prior_signal["atr_pct"]
                )
                if new_stop is None:
                    raise RuntimeError("Trailing-stop update rejected; candle will remain unprocessed.")
                action = f"Holding; next-session stop £{new_stop:,.2f}"
                reason = "No exit; trailing reference recorded for next session"
        elif prior_signal["signal"] == "BUY":
            opened = broker.buy(ticker, opening, prior_signal["stop_pct"])
            if not opened:
                action = "Buy blocked by risk/cash limits"
                reason = prior_signal.get("reason", reason)
            else:
                # The initial stop is active immediately after the opening fill.
                # Today's low can therefore stop out a same-session entry.
                held = broker.positions[ticker]
                decision = evaluate_position_session(
                    state,
                    ticker,
                    session_date,
                    stop_price=float(held["stop"]),
                    session_open=opening,
                    session_high=high,
                    session_low=low,
                    prior_close_strategy_exit=False,
                )
                if decision["action"] == "exit":
                    sold = broker.sell(ticker, decision["fill_price"], decision["reason"])
                    action = ("Paper entry and same-session stop exit") if sold else "Same-session stop sell rejected"
                    reason = decision["reason"]
                else:
                    new_stop = broker.update_trailing_stop(
                        ticker, decision["next_session_trailing_reference"], prior_signal["atr_pct"]
                    )
                    if new_stop is None:
                        raise RuntimeError("Entry trailing-stop update rejected; paper entry rolled back.")
                    action = f"Paper buy opened; next-session stop £{new_stop:,.2f}"
                    reason = "Entry filled at session open; trailing reference applies next session"
    
            mark_candle_processed(state, ticker, session_date)
        return {
            "action": action,
            "reason": reason,
            "signal": prior_signal["signal"],
            "price_gbp": close,
            "session_open_gbp": opening,
        }
    except Exception:
        state.clear()
        state.update(before_state)
        broker.cash = before_cash
        broker.positions.clear()
        broker.positions.update(before_positions)
        if hasattr(broker, "state"):
            broker.state = state
        if hasattr(broker, "positions") and "positions" in state:
            broker.positions = state["positions"]
        raise
