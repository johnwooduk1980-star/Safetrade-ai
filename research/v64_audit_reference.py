"""Independent reference calculations for the V64 historical audit.

The routines intentionally avoid pandas ewm for their smoothing recurrence.
They reproduce the production EMA/RSI/ADX recurrences while separately
reporting canonical Wilder ATR alongside production's simple rolling ATR.
"""
from __future__ import annotations

import math
import numpy as np
import pandas as pd


def recursive_ewm(values, alpha: float) -> pd.Series:
    if not 0 < float(alpha) <= 1:
        raise ValueError("alpha must be in (0, 1].")
    source = pd.Series(values, copy=False, dtype=float)
    result = np.full(len(source), np.nan, dtype=float)
    state = None
    for index, raw in enumerate(source.to_numpy(dtype=float)):
        if not math.isfinite(raw):
            continue
        state = raw if state is None else float(alpha) * raw + (1.0 - float(alpha)) * state
        result[index] = state
    return pd.Series(result, index=source.index, dtype=float)


def true_range_reference(high, low, close) -> pd.Series:
    high = pd.Series(high, dtype=float)
    low = pd.Series(low, dtype=float)
    close = pd.Series(close, dtype=float)
    previous = close.shift(1)
    ranges = pd.concat([
        (high - low).abs(),
        (high - previous).abs(),
        (low - previous).abs(),
    ], axis=1)
    return ranges.max(axis=1, skipna=True).astype(float)


def wilder_atr_reference(true_range, period: int) -> pd.Series:
    """Canonical Wilder ATR: SMA seed over n TR values, then Wilder recurrence."""
    tr = pd.Series(true_range, dtype=float)
    out = np.full(len(tr), np.nan, dtype=float)
    values = tr.to_numpy(dtype=float)
    finite = np.flatnonzero(np.isfinite(values))
    if len(finite) < period:
        return pd.Series(out, index=tr.index, dtype=float)
    seed_positions = finite[:period]
    # A gap in the initial seed is not silently bridged.
    if not np.all(np.diff(seed_positions) == 1):
        return pd.Series(out, index=tr.index, dtype=float)
    seed_end = int(seed_positions[-1])
    state = float(np.mean(values[seed_positions]))
    out[seed_end] = state
    for i in range(seed_end + 1, len(values)):
        if not math.isfinite(values[i]):
            state = float("nan")
            continue
        state = ((period - 1) * state + values[i]) / period
        out[i] = state
    return pd.Series(out, index=tr.index, dtype=float)


def reference_indicators(frame: pd.DataFrame, config: dict) -> pd.DataFrame:
    required = {"Open", "High", "Low", "Close"}
    if not required.issubset(frame.columns):
        raise ValueError("Reference indicators require complete OHLC columns.")
    close = pd.Series(frame["Close"], dtype=float)
    high = pd.Series(frame["High"], index=frame.index, dtype=float)
    low = pd.Series(frame["Low"], index=frame.index, dtype=float)
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = (-delta.clip(upper=0))
    rsi_period = int(config["rsi_period"])
    average_gain = recursive_ewm(gain, 1.0 / rsi_period)
    average_loss = recursive_ewm(loss, 1.0 / rsi_period)
    rs = average_gain / average_loss.replace(0.0, np.nan)
    rsi = 100.0 - 100.0 / (1.0 + rs)

    tr = true_range_reference(high, low, close)
    atr_period = int(config["atr_period"])
    atr_sma = tr.rolling(atr_period, min_periods=atr_period).mean()
    atr_wilder = wilder_atr_reference(tr, atr_period)

    up = high.diff()
    down = -low.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    adx_period = int(config["adx_period"])
    smoothed_tr = recursive_ewm(tr, 1.0 / adx_period)
    smoothed_plus = recursive_ewm(plus_dm, 1.0 / adx_period)
    smoothed_minus = recursive_ewm(minus_dm, 1.0 / adx_period)
    plus_di = 100.0 * smoothed_plus / smoothed_tr.replace(0.0, np.nan)
    minus_di = 100.0 * smoothed_minus / smoothed_tr.replace(0.0, np.nan)
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan)

    return pd.DataFrame({
        "ema_fast": recursive_ewm(close, 2.0 / (int(config["fast_ema"]) + 1.0)),
        "ema_slow": recursive_ewm(close, 2.0 / (int(config["slow_ema"]) + 1.0)),
        "ema_trend": recursive_ewm(close, 2.0 / (int(config["trend_ema"]) + 1.0)),
        "rsi": rsi,
        "atr": atr_sma,
        "atr_wilder": atr_wilder,
        "adx": recursive_ewm(dx, 1.0 / adx_period),
    }, index=frame.index)


def ohlc_range_violation(row) -> float:
    """Return the largest positive range inversion without changing source values."""
    try:
        opening, high, low, close = (float(row[name]) for name in ("Open", "High", "Low", "Close"))
    except (KeyError, TypeError, ValueError, OverflowError):
        return float("inf")
    if not all(math.isfinite(value) for value in (opening, high, low, close)):
        return float("inf")
    return max(0.0, max(opening, close, low) - high, low - min(opening, close, high))


def ohlc_valid_with_float_tolerance(row, relative_tolerance: float = 1e-12) -> bool:
    """Validate OHLC with a documented machine-precision-only boundary tolerance.

    No source value is modified. Material range inversions remain invalid.
    """
    try:
        values = [float(row[name]) for name in ("Open", "High", "Low", "Close")]
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
    if not all(math.isfinite(value) and value > 0 for value in values):
        return False
    tolerance = max(1e-12, max(abs(value) for value in values) * float(relative_tolerance))
    return ohlc_range_violation(row) <= tolerance
