"""Shared research-only daily-bar execution path used by the Streamlit dashboard."""
from __future__ import annotations

from copy import deepcopy

from research.daily_bar_position import evaluate_position_session
from research.scan_idempotency import has_processed_candle, mark_candle_processed


def process_dashboard_session(broker, state, ticker, session_date, ohlc_gbp, prior_signal):
    """Apply one completed session using prior-close signals and session OHLC."""
    if has_processed_candle(state, ticker, session_date):
        # Duplicate sessions must remain harmless even if the newly supplied
        # signal payload is malformed or unavailable; no execution is needed.
        signal = prior_signal.get("signal") if isinstance(prior_signal, dict) else None
        return {"action": "skip_duplicate", "signal": signal}

    # Validate the complete signal before the broker can mutate account/risk
    # state. A malformed signal is a data error, not a risk-blocked trade.
    import math
    if not isinstance(prior_signal, dict):
        raise ValueError("Prior-close signal must be a dictionary.")
    if prior_signal.get("signal") not in {"BUY", "SELL", "HOLD"}:
        raise ValueError("Prior-close signal must be BUY, SELL or HOLD.")
    for field in ("stop_pct", "atr_pct"):
        raw = prior_signal.get(field)
        if isinstance(raw, bool):
            raise ValueError(f"Prior-close {field} must be a finite positive number.")
        try:
            value = float(raw)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"Prior-close {field} must be a finite positive number.") from exc
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"Prior-close {field} must be a finite positive number.")
    if float(prior_signal["stop_pct"]) >= 1:
        raise ValueError("Prior-close stop_pct must be less than 1.")

    required = ("open", "high", "low", "close")
    if not isinstance(ohlc_gbp, dict) or any(key not in ohlc_gbp for key in required):
        raise ValueError("GBP session OHLC must contain open, high, low and close.")
    import math
    raw_ohlc = [ohlc_gbp[key] for key in required]
    if any(isinstance(value, bool) for value in raw_ohlc):
        raise ValueError("GBP session OHLC values must be finite positive numbers.")
    try:
        opening, high, low, close = (float(value) for value in raw_ohlc)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("GBP session OHLC values must be finite positive numbers.") from exc
    if not all(math.isfinite(value) and value > 0 for value in (opening, high, low, close)):
        raise ValueError("GBP session OHLC values must be finite positive numbers.")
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
                state, ticker, session_date,
                stop_price=float(held["stop"]),
                session_open=opening, session_high=high, session_low=low,
                prior_close_strategy_exit=prior_signal["signal"] == "SELL",
            )
            if decision["action"] == "exit":
                sold = broker.sell(ticker, decision["fill_price"], decision["reason"], execution_date=session_date)
                if not sold:
                    raise RuntimeError("Paper sell rejected; candle remains unprocessed.")
                action = "Paper sell — " + decision["reason"]
                reason = decision["reason"]
            else:
                new_stop = broker.update_trailing_stop(
                    ticker, decision["next_session_trailing_reference"], prior_signal["atr_pct"]
                )
                if new_stop is None:
                    raise RuntimeError("Trailing-stop update rejected; candle remains unprocessed.")
                action = f"Holding; next-session stop £{new_stop:,.2f}"
                reason = "No exit; trailing reference recorded for next session"

        elif prior_signal["signal"] == "BUY":
            opened = broker.buy(ticker, opening, prior_signal["stop_pct"], execution_date=session_date)
            if not opened:
                action = "Buy blocked by risk/cash limits"
                reason = prior_signal.get("reason", reason)
            else:
                # The initial stop is active immediately after the opening fill.
                decision = evaluate_position_session(
                    state, ticker, session_date,
                    stop_price=float(broker.positions[ticker]["stop"]),
                    session_open=opening, session_high=high, session_low=low,
                    prior_close_strategy_exit=False,
                )
                if decision["action"] == "exit":
                    sold = broker.sell(ticker, decision["fill_price"], decision["reason"], execution_date=session_date)
                    if not sold:
                        raise RuntimeError("Same-session stop sell rejected; entry rolled back.")
                    action = "Paper entry and same-session stop exit"
                    reason = decision["reason"]
                else:
                    new_stop = broker.update_trailing_stop(
                        ticker, decision["next_session_trailing_reference"], prior_signal["atr_pct"]
                    )
                    if new_stop is None:
                        raise RuntimeError("Entry trailing-stop update rejected; entry rolled back.")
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
    except BaseException:
        # Restore both account and broker views even for interruption/control-flow exceptions.
        # Otherwise a trade can remain in memory without its idempotency marker.
        state.clear()
        state.update(before_state)
        broker.cash = before_cash
        broker.positions.clear()
        broker.positions.update(before_positions)
        if hasattr(broker, "state"):
            broker.state = state
        if "positions" in state:
            broker.positions = state["positions"]
        raise
