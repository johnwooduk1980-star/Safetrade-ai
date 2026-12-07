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
        direction="backward", tolerance=pd.Timedelta(max_age),
        allow_exact_matches=True,
    ).sort_values("_input_order", kind="stable").drop(columns="_input_order").reset_index(drop=True)
    if aligned["rate"].isna().any():
        raise ValueError("No sufficiently recent FX observation at asset timestamp.")
    if (aligned["timestamp"] > aligned["asset_time"]).any():
        raise AssertionError("Future FX observation selected.")
    aligned["age"] = aligned["asset_time"] - aligned["timestamp"]
    return aligned


def convert_quote_to_gbp_exact(price, currency, asset_timestamp, fx_observations=None):
    """Convert one quote to GBP, requiring an exact point-in-time FX match.

    FX rate convention is GBP per one unit of quote currency (for example
    USDGBP=X). USD conversion is refused unless exactly one observation has
    the same timezone-aware timestamp as the asset candle. Daily date-only
    observations are not sufficient evidence of same-timestamp alignment.
    """
    import math

    if isinstance(price, bool):
        raise ValueError("Quote price must be finite and positive.")
    try:
        value = float(price)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Quote price must be finite and positive.") from exc
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Quote price must be finite and positive.")

    code = str(currency).strip()
    if code == "GBp" or code.upper() in {"GBX", "GBXP"}:
        return value / 100.0
    normalized = code.upper()
    if normalized == "GBP":
        return value
    if normalized != "USD":
        raise ValueError(f"Unsupported or unverified quote currency: {currency}")

    asset = pd.Timestamp(asset_timestamp)
    if pd.isna(asset) or asset.tzinfo is None:
        raise ValueError("Asset timestamp must be valid and timezone-aware.")
    asset = asset.tz_convert("UTC")
    if not isinstance(fx_observations, pd.DataFrame) or not {"timestamp", "rate"} <= set(fx_observations):
        raise ValueError("USD conversion requires timestamped FX observations.")
    fx = fx_observations[["timestamp", "rate"]].copy()
    parsed = [pd.Timestamp(item) for item in fx["timestamp"]]
    if any(pd.isna(item) or item.tzinfo is None for item in parsed):
        raise ValueError("FX timestamps must be valid and timezone-aware.")
    fx["timestamp"] = pd.to_datetime(parsed, utc=True, errors="raise")
    exact = fx.loc[fx["timestamp"] == asset]
    if len(exact) != 1:
        raise ValueError("USD conversion requires exactly one FX observation at the asset timestamp.")
    rate = pd.to_numeric(exact.iloc[0]["rate"], errors="coerce")
    if not math.isfinite(float(rate)) or float(rate) <= 0:
        raise ValueError("FX rate must be finite and positive.")
    return value * float(rate)
