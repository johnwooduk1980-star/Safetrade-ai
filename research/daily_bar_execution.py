"""Research-only daily-bar exit fill rules; no broker or account integration."""
from __future__ import annotations

import math


def resolve_daily_exit(
    *,
    stop_price: float,
    session_open: float,
    session_low: float,
    prior_close_strategy_exit: bool,
) -> dict[str, float | str] | None:
    """Resolve an exit using only information available under daily OHLC rules.

    A strategy exit confirmed on the prior completed close executes at the
    current session open and takes precedence over same-session stop triggers.
    Otherwise a stop-market exit fills at the open when the market opens at or
    below the stop, or at the stop when traded through intraday. The current
    session close is deliberately not an input.
    """
    values = (stop_price, session_open, session_low)
    if any(isinstance(value, bool) for value in values):
        raise ValueError("Daily-bar prices must be finite positive numbers.")
    try:
        stop, opening, low = (float(value) for value in values)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Daily-bar prices must be finite positive numbers.") from exc
    if not all(math.isfinite(value) and value > 0 for value in (stop, opening, low)):
        raise ValueError("Daily-bar prices must be finite positive numbers.")
    if low > opening:
        raise ValueError("Session low cannot be above session open.")
    if not isinstance(prior_close_strategy_exit, bool):
        raise ValueError("Prior-close strategy exit flag must be boolean.")

    if prior_close_strategy_exit:
        return {"reason": "prior_close_strategy_exit", "fill_price": opening}
    if opening <= stop:
        return {"reason": "gap_through_stop", "fill_price": opening}
    if low <= stop:
        return {"reason": "intraday_stop", "fill_price": stop}
    return None
