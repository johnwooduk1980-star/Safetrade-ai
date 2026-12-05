"""Fail-closed market-data validation and indicator calculations for SAFETRADE.

This module deliberately refuses to issue a signal unless the caller supplies
an independent comparison close series. A single vendor feed is not enough to
satisfy the cross-feed reconciliation requirement.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import math
import pandas as pd


class DataRejected(ValueError):
    """Raised when market data cannot safely support a trading signal."""


@dataclass(frozen=True)
class ValidationPolicy:
    minimum_candles: int = 250
    close_tolerance_pct: float = 0.25
    max_fx_age_sessions: int = 1


REQUIRED_OHLC = ("Open", "High", "Low", "Close")


def _normalise_session_index(index: pd.Index) -> pd.DatetimeIndex:
    dates = pd.DatetimeIndex(pd.to_datetime(index, errors="coerce"))
    if dates.isna().any():
        raise DataRejected("DATA REJECTED: invalid or missing trading date")
    if dates.tz is not None:
        dates = dates.tz_convert(None)
    return dates.normalize()


def validate_ohlc(
    frame: pd.DataFrame,
    ticker: str,
    *,
    minimum_candles: int = 250,
) -> pd.DataFrame:
    """Validate raw OHLC without silently dropping or repairing observations."""
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        raise DataRejected(f"DATA REJECTED: no OHLC history for {ticker}")
    missing_columns = [name for name in REQUIRED_OHLC if name not in frame.columns]
    if missing_columns:
        raise DataRejected(
            f"DATA REJECTED: {ticker} missing columns {', '.join(missing_columns)}"
        )

    data = frame.loc[:, list(REQUIRED_OHLC)].copy()
    data.index = _normalise_session_index(data.index)
    if data.index.has_duplicates:
        duplicates = data.index[data.index.duplicated()].strftime("%Y-%m-%d").tolist()
        raise DataRejected(f"DATA REJECTED: duplicate trading dates for {ticker}: {duplicates[:3]}")
    if not data.index.is_monotonic_increasing:
        raise DataRejected(f"DATA REJECTED: dates are not ascending for {ticker}")

    for column in REQUIRED_OHLC:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    if data.loc[:, list(REQUIRED_OHLC)].isna().any().any():
        raise DataRejected(f"DATA REJECTED: missing/non-numeric OHLC value for {ticker}")
    values = data.loc[:, list(REQUIRED_OHLC)]
    if not values.apply(lambda column: column.map(lambda value: math.isfinite(float(value)))).all().all():
        raise DataRejected(f"DATA REJECTED: non-finite OHLC value for {ticker}")
    if (values <= 0).any().any():
        raise DataRejected(f"DATA REJECTED: non-positive OHLC value for {ticker}")

    invalid = (
        (data["High"] < data[["Open", "Close", "Low"]].max(axis=1))
        | (data["Low"] > data[["Open", "Close", "High"]].min(axis=1))
        | (data["High"] < data["Low"])
    )
    if invalid.any():
        bad_dates = data.index[invalid].strftime("%Y-%m-%d").tolist()
        raise DataRejected(f"DATA REJECTED: impossible high/low relationship for {ticker}: {bad_dates[:3]}")

    if len(data) < minimum_candles:
        raise DataRejected(
            f"DATA REJECTED: {ticker} has {len(data)} candles; "
            f"{minimum_candles} required"
        )
    return data


def validate_market_calendar(
    frame: pd.DataFrame,
    ticker: str,
    *,
    as_of: Optional[pd.Timestamp] = None,
) -> None:
    """Require the latest candle to match the latest completed exchange session."""
    try:
        import pandas_market_calendars as mcal
    except ImportError as exc:
        raise DataRejected("DATA REJECTED: exchange calendar package unavailable") from exc

    calendar_name = "LSE" if ticker.upper().endswith(".L") else "NASDAQ"
    today = pd.Timestamp(as_of or pd.Timestamp.now(tz="UTC")).tz_localize(None).normalize()
    start = pd.Timestamp(frame.index[0]).tz_localize(None).normalize()
    calendar = mcal.get_calendar(calendar_name)
    schedule = calendar.schedule(start_date=start.date(), end_date=today.date())
    completed = schedule.index
    if len(completed) == 0:
        raise DataRejected(f"DATA REJECTED: no {calendar_name} sessions found")
    sessions = pd.DatetimeIndex(completed)
    if sessions.tz is not None:
        sessions = sessions.tz_convert(None)
    sessions = sessions.normalize()
    observed = pd.DatetimeIndex(frame.index).tz_localize(None).normalize()
    non_sessions = observed.difference(sessions)
    if len(non_sessions):
        raise DataRejected(
            f"DATA REJECTED: {ticker} contains non-trading dates: "
            f"{non_sessions.strftime('%Y-%m-%d').tolist()[:3]}"
        )
    expected = pd.Timestamp(sessions[-1])
    actual = pd.Timestamp(frame.index[-1]).tz_localize(None).normalize()
    if actual != expected:
        raise DataRejected(
            f"DATA REJECTED: {ticker} latest candle is {actual.date()}, "
            f"expected latest completed {calendar_name} session {expected.date()}"
        )
    missing_sessions = sessions.difference(observed)
    if len(missing_sessions):
        raise DataRejected(
            f"DATA REJECTED: {ticker} is missing scheduled OHLC sessions: "
            f"{missing_sessions.strftime('%Y-%m-%d').tolist()[:3]}"
        )


def reconcile_closes(
    primary: pd.Series,
    secondary: Optional[pd.Series],
    *,
    ticker: str,
    tolerance_pct: float = 0.25,
) -> None:
    """Require a separate provider's close for every primary session."""
    if secondary is None or secondary.empty:
        raise DataRejected(
            f"DATA REJECTED: independent secondary close feed unavailable for {ticker}"
        )
    left = pd.to_numeric(primary, errors="coerce").copy()
    right = pd.to_numeric(secondary, errors="coerce").copy()
    left.index = _normalise_session_index(left.index)
    right.index = _normalise_session_index(right.index)
    if left.index.has_duplicates or right.index.has_duplicates:
        raise DataRejected(f"DATA REJECTED: duplicate dates in close-feed reconciliation for {ticker}")
    aligned = pd.concat([left.rename("primary"), right.rename("secondary")], axis=1, join="inner")
    if len(aligned) != len(left) or aligned.isna().any().any():
        raise DataRejected(f"DATA REJECTED: secondary close feed incomplete for {ticker}")
    if (aligned["primary"] <= 0).any() or (aligned["secondary"] <= 0).any():
        raise DataRejected(f"DATA REJECTED: invalid close in secondary feed for {ticker}")
    discrepancy = (aligned["primary"] - aligned["secondary"]).abs() / aligned["primary"] * 100
    if (discrepancy > tolerance_pct).any():
        worst = float(discrepancy.max())
        raise DataRejected(
            f"DATA REJECTED: {ticker} close feeds differ by {worst:.3f}% "
            f"(limit {tolerance_pct:.3f}%)"
        )



def reconcile_ohlc(primary: pd.DataFrame, secondary: Optional[pd.DataFrame], *, ticker: str, tolerance_pct: float = 0.25) -> None:
    """Reconcile all four adjusted OHLC fields on every primary session."""
    if secondary is None or secondary.empty:
        raise DataRejected(f"DATA REJECTED: independent secondary OHLC feed unavailable for {ticker}")
    left = validate_ohlc(primary, ticker, minimum_candles=250)
    if not all(column in secondary.columns for column in REQUIRED_OHLC):
        raise DataRejected(f"DATA REJECTED: secondary OHLC columns incomplete for {ticker}")
    right = secondary.loc[:, list(REQUIRED_OHLC)].copy()
    right.index = _normalise_session_index(right.index)
    if right.index.has_duplicates or not right.index.is_monotonic_increasing:
        raise DataRejected(f"DATA REJECTED: secondary OHLC dates invalid for {ticker}")
    for column in REQUIRED_OHLC:
        right[column] = pd.to_numeric(right[column], errors="coerce")
    if right.isna().any().any() or not right.apply(lambda col: col.map(lambda value: math.isfinite(float(value)))).all().all():
        raise DataRejected(f"DATA REJECTED: secondary OHLC has missing/non-finite values for {ticker}")
    aligned = left.join(right, how="left", lsuffix="_primary", rsuffix="_secondary")
    secondary_cols = [f"{name}_secondary" for name in REQUIRED_OHLC]
    if aligned[secondary_cols].isna().any().any() or len(aligned) != len(right):
        raise DataRejected(f"DATA REJECTED: secondary OHLC does not cover identical sessions for {ticker}")
    for name in REQUIRED_OHLC:
        a = aligned[f"{name}_primary"].astype(float)
        b = aligned[f"{name}_secondary"].astype(float)
        if (b <= 0).any():
            raise DataRejected(f"DATA REJECTED: non-positive secondary {name} for {ticker}")
        discrepancy = (a - b).abs() / a * 100
        if (discrepancy > tolerance_pct).any():
            raise DataRejected(f"DATA REJECTED: {ticker} {name} feeds differ by {float(discrepancy.max()):.3f}% (limit {tolerance_pct:.3f}%)")



def dated_fx_rate(
    fx_frame: pd.DataFrame,
    *,
    required_session: pd.Timestamp,
    ticker: str,
) -> float:
    """Return only an FX close dated on the same session as the instrument close."""
    if fx_frame is None or fx_frame.empty or "Close" not in fx_frame:
        raise DataRejected(f"DATA REJECTED: dated FX rate unavailable for {ticker}")
    fx = fx_frame[["Close"]].copy()
    fx.index = _normalise_session_index(fx.index)
    session = pd.Timestamp(required_session).tz_localize(None).normalize()
    if fx.index.has_duplicates or session not in fx.index:
        raise DataRejected(f"DATA REJECTED: no unique same-session FX close for {ticker}")
    rate = pd.to_numeric(fx.loc[session, "Close"], errors="coerce")
    if isinstance(rate, pd.Series) or pd.isna(rate) or not math.isfinite(float(rate)) or float(rate) <= 0:
        raise DataRejected(f"DATA REJECTED: invalid same-session FX close for {ticker}")
    return float(rate)


def _wilder_smooth(values: pd.Series, period: int) -> pd.Series:
    """Wilder recursive smoothing seeded by the first full-period arithmetic mean."""
    result = pd.Series(float("nan"), index=values.index, dtype="float64")
    valid = values.dropna()
    if len(valid) < period:
        return result
    seed_end = valid.index[period - 1]
    seed = float(valid.iloc[:period].mean())
    result.loc[seed_end] = seed
    previous = seed
    started = False
    for index, value in values.items():
        if index == seed_end:
            started = True
            continue
        if started and pd.notna(value):
            previous = ((previous * (period - 1)) + float(value)) / period
            result.loc[index] = previous
    return result


def calculate_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    """Calculate shared EMA20/50/200, Wilder RSI14 and Wilder ATR14."""
    x = frame.copy()
    close = x["Close"].astype(float)
    # Shared EMA convention: adjust=False, alpha=2/(period+1), first close seed.
    for period in (20, 50, 200):
        x[f"ema_{period}"] = close.ewm(span=period, adjust=False, min_periods=period).mean()

    delta = close.diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)
    avg_gain = _wilder_smooth(gains, 14)
    avg_loss = _wilder_smooth(losses, 14)
    rs = avg_gain / avg_loss.replace(0, float("nan"))
    rsi = 100 - (100 / (1 + rs))
    rsi = rsi.mask((avg_loss == 0) & (avg_gain > 0), 100.0)
    rsi = rsi.mask((avg_loss == 0) & (avg_gain == 0), 50.0)
    x["rsi_14"] = rsi

    previous_close = close.shift(1)
    true_range = pd.concat(
        [
            x["High"].astype(float) - x["Low"].astype(float),
            (x["High"].astype(float) - previous_close).abs(),
            (x["Low"].astype(float) - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    x["atr_14"] = _wilder_smooth(true_range, 14)
    x["atr_pct"] = x["atr_14"] / close
    return x


def build_signal(
    frame: pd.DataFrame,
    *,
    ticker: str,
    secondary_close: Optional[pd.Series] = None,
    secondary_ohlc: Optional[pd.DataFrame] = None,
    as_of: Optional[pd.Timestamp] = None,
) -> dict:
    """Return DATA REJECTED unless all required validations pass."""
    try:
        data = validate_ohlc(frame, ticker)
        validate_market_calendar(data, ticker, as_of=as_of)
        if secondary_ohlc is not None:
            reconcile_ohlc(data, secondary_ohlc, ticker=ticker)
        else:
            reconcile_closes(data["Close"], secondary_close, ticker=ticker)
        calculated = calculate_indicators(data)
        last = calculated.iloc[-1]
        required = ["ema_20", "ema_50", "ema_200", "rsi_14", "atr_14"]
        if any(pd.isna(last[name]) for name in required):
            raise DataRejected(f"DATA REJECTED: one or more indicators unavailable for {ticker}")
        bullish = (
            last["ema_20"] > last["ema_50"] > last["ema_200"]
            and last["Close"] > last["ema_200"]
        )
        exit_condition = (
            last["ema_20"] < last["ema_50"]
            or last["Close"] < last["ema_50"]
            or last["rsi_14"] < 40
        )
        if exit_condition:
            signal, reason = "SELL", "EMA/slow-EMA price or RSI exit condition"
        elif bullish and 45 <= last["rsi_14"] <= 68:
            signal, reason = "BUY", "Bullish 20/50/200 EMA alignment and RSI entry confirmation"
        else:
            signal, reason = "HOLD", "Validated data; entry conditions not met"
        return {
            "status": "VALID",
            "signal": signal,
            "reason": reason,
            "close": float(last["Close"]),
            "ema_20": float(last["ema_20"]),
            "ema_50": float(last["ema_50"]),
            "ema_200": float(last["ema_200"]),
            "rsi_14": float(last["rsi_14"]),
            "atr_14": float(last["atr_14"]),
            "initial_stop_distance": 2.5 * float(last["atr_14"]),
            "trailing_stop_distance": 3.0 * float(last["atr_14"]),
        }
    except DataRejected as exc:
        return {"status": "DATA REJECTED", "signal": "DATA REJECTED", "reason": str(exc)}
