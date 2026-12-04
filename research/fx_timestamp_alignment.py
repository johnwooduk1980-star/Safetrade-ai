"""Research-only timestamp-aware FX observation alignment.

This helper accepts point-in-time FX observations, not daily OHLC bars.
It is deliberately separate from the frozen V45/V48 date-aligned method.
"""
import numpy as np
import pandas as pd


def align_fx_observations(asset_times, observations, max_age="2D"):
    """Return the latest FX rate known at each asset timestamp, never a future one.

    asset_times must be timezone-aware timestamps. observations must contain
    timezone-aware 'timestamp' and finite positive 'rate' columns. Duplicate
    observation timestamps are rejected rather than resolved arbitrarily.
    """
    assets = pd.DatetimeIndex(asset_times)
    if assets.tz is None or assets.hasnans:
        raise ValueError("Asset timestamps must be valid and timezone-aware.")
    assets = assets.tz_convert("UTC")
    if isinstance(max_age, (bool, np.bool_)):
        raise ValueError("FX maximum age must be a finite non-negative duration.")
    try:
        tolerance = pd.Timedelta(max_age)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("FX maximum age must be a finite non-negative duration.") from exc
    if pd.isna(tolerance) or tolerance < pd.Timedelta(0):
        raise ValueError("FX maximum age must be a finite non-negative duration.")
    if not isinstance(observations, pd.DataFrame) or not {"timestamp", "rate"} <= set(observations):
        raise ValueError("FX observations require timestamp and rate columns.")
    fx = observations[["timestamp", "rate"]].copy()
    parsed_times = [pd.Timestamp(value) for value in fx["timestamp"]]
    if any(pd.isna(value) or value.tzinfo is None for value in parsed_times):
        raise ValueError("FX timestamps must be valid and timezone-aware.")
    # utc=True is required for mixed fixed offsets (e.g. GMT and BST) in one series.
    fx["timestamp"] = pd.to_datetime(parsed_times, utc=True, errors="raise")
    if fx["timestamp"].duplicated().any():
        raise ValueError("Duplicate FX observation timestamps.")
    if fx["rate"].map(lambda value: isinstance(value, (bool, np.bool_))).any():
        raise ValueError("FX rates must be finite and positive.")
    fx["rate"] = pd.to_numeric(fx["rate"], errors="coerce")
    if not np.isfinite(fx["rate"].to_numpy(dtype=float)).all() or (fx["rate"] <= 0).any():
        raise ValueError("FX rates must be finite and positive.")
    fx = fx.sort_values("timestamp")
    left = pd.DataFrame({
        "asset_time": assets,
        "_input_order": np.arange(len(assets)),
    }).sort_values("asset_time", kind="stable")
    aligned = pd.merge_asof(
        left, fx, left_on="asset_time", right_on="timestamp",
        direction="backward", tolerance=tolerance,
        allow_exact_matches=True,
    ).sort_values("_input_order", kind="stable").drop(columns="_input_order").reset_index(drop=True)
    if aligned["rate"].isna().any():
        raise ValueError("No sufficiently recent FX observation at asset timestamp.")
    if (aligned["timestamp"] > aligned["asset_time"]).any():
        raise AssertionError("Future FX observation selected.")
    aligned["age"] = aligned["asset_time"] - aligned["timestamp"]
    return aligned
