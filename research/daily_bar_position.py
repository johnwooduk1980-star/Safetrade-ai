"""Research-only position decision for one completed daily session."""
from __future__ import annotations

from datetime import date
from research.daily_bar_execution import resolve_daily_exit
from research.scan_idempotency import candle_session_key, has_processed_candle


def evaluate_position_session(
    state: dict,
    ticker: str,
    session_date: str | date,
    *,
    stop_price: float,
    session_open: float,
    session_high: float,
    session_low: float,
    prior_close_strategy_exit: bool,
) -> dict:
    """Return a deterministic action without mutating account or broker state.

    Stop is the one established before this session. Any trailing-stop update
    calculated from this session's prices must only become effective next
    session; using today's high to tighten a stop and today's low to trigger it
    would assume an unknowable intraday price path.
    """
    key = candle_session_key(ticker, session_date)
    if has_processed_candle(state, ticker, session_date):
        return {"action": "skip_duplicate", "session_key": key}

    values = (stop_price, session_open, session_high, session_low)
    if any(isinstance(v, bool) for v in values):
        raise ValueError("OHLC values must be finite positive numbers.")
    try:
        opening, high, low = (float(v) for v in values)
        stop = float(stop_price)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("OHLC and stop values must be finite positive numbers.") from exc
    import math
    if not all(math.isfinite(v) and v > 0 for v in (opening, high, low, stop)):
        raise ValueError("OHLC and stop values must be finite positive numbers.")
    if high < max(opening, low):
        raise ValueError("Session high is inconsistent with open/low.")
    if low > opening:
        raise ValueError("Session low cannot be above session open.")
    exit_result = resolve_daily_exit(
        stop_price=stop,
        session_open=opening,
        session_low=low,
        prior_close_strategy_exit=prior_close_strategy_exit,
    )
    if exit_result is None:
        return {
            "action": "hold",
            "session_key": key,
            "effective_stop": stop,
            "next_session_trailing_reference": high,
        }
    return {
        "action": "exit",
        "session_key": key,
        "reason": exit_result["reason"],
        "fill_price": exit_result["fill_price"],
        "effective_stop": stop,
        "next_session_trailing_reference": high,
    }
