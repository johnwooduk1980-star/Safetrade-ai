"""Tests for exchange-aware completed daily candle validation."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from research.market_data_validation import validate_completed_daily_bars


def bars(index):
    return pd.DataFrame(
        {
            "Open": [100.0] * len(index),
            "High": [105.0] * len(index),
            "Low": [95.0] * len(index),
            "Close": [102.0] * len(index),
        },
        index=index,
    )


def test_excludes_current_london_session_candle():
    data = bars(pd.to_datetime(["2026-12-04", "2026-12-07"]))
    now = datetime(2026, 12, 7, 11, 0, tzinfo=ZoneInfo("Europe/London"))
    result = validate_completed_daily_bars(data, "VUSA.L", now)
    assert list(result.index) == [pd.Timestamp("2026-12-04")]


def test_excludes_current_new_york_session_candle_using_new_york_date():
    data = bars(pd.to_datetime(["2026-12-04", "2026-12-07"]))
    now = datetime(2026, 12, 7, 10, 0, tzinfo=ZoneInfo("America/New_York"))
    result = validate_completed_daily_bars(data, "MSFT", now)
    assert list(result.index) == [pd.Timestamp("2026-12-04")]


def test_weekend_or_holiday_gap_keeps_latest_prior_session():
    data = bars(pd.to_datetime(["2026-12-03", "2026-12-04"]))
    now = datetime(2026, 12, 7, 9, 0, tzinfo=ZoneInfo("Europe/London"))
    result = validate_completed_daily_bars(data, "VUAG.L", now)
    assert list(result.index) == list(data.index)


def test_timezone_aware_index_uses_exchange_timezone():
    data = bars(pd.DatetimeIndex([
        "2026-12-04 00:00:00+00:00",
        "2026-12-07 00:00:00+00:00",
    ]))
    now = datetime(2026, 12, 7, 11, 0, tzinfo=ZoneInfo("Europe/London"))
    result = validate_completed_daily_bars(data, "VUSA.L", now)
    assert len(result) == 1


def test_new_york_utc_midnight_label_does_not_shift_to_prior_session_date():
    data = bars(pd.DatetimeIndex([
        "2026-12-04 00:00:00+00:00",
        "2026-12-07 00:00:00+00:00",
    ]))
    now = datetime(2026, 12, 7, 10, 0, tzinfo=ZoneInfo("America/New_York"))
    result = validate_completed_daily_bars(data, "MSFT", now)
    assert list(result.index) == [pd.Timestamp("2026-12-04 00:00:00+00:00")]


@pytest.mark.parametrize("kind", ["duplicate", "unsorted"])
@pytest.mark.parametrize("kind", ["duplicate", "unsorted"])
def test_rejects_duplicate_or_unsorted_timestamps(kind):
    index = pd.to_datetime(["2026-12-04", "2026-12-04"] if kind == "duplicate"
                           else ["2026-12-04", "2026-12-03"])
    with pytest.raises(ValueError):
        validate_completed_daily_bars(bars(index), "VUSA.L",
            datetime(2026, 12, 7, 11, 0, tzinfo=ZoneInfo("Europe/London")))


def test_rejects_distinct_timestamps_with_same_daily_session_label():
    index = pd.DatetimeIndex(["2026-12-04 00:00:00", "2026-12-04 12:00:00"])
    data = bars(index)
    with pytest.raises(ValueError, match="session date"):
        validate_completed_daily_bars(data, "VUSA.L",
            datetime(2026, 12, 7, 11, 0, tzinfo=ZoneInfo("Europe/London")))


def test_rejects_future_dated_candles():
    data = bars(pd.to_datetime(["2026-12-08"]))
    with pytest.raises(ValueError, match="Future-dated"):
        validate_completed_daily_bars(data, "VUSA.L",
            datetime(2026, 12, 7, 11, 0, tzinfo=ZoneInfo("Europe/London")))


def test_rejects_invalid_ohlc_relationship():
    data = bars(pd.to_datetime(["2026-12-04"]))
    data.loc[data.index[0], "High"] = 90.0
    with pytest.raises(ValueError, match="high/low"):
        validate_completed_daily_bars(data, "VUSA.L",
            datetime(2026, 12, 7, 11, 0, tzinfo=ZoneInfo("Europe/London")))


def test_rejects_nan_and_unsupported_exchange():
    data = bars(pd.to_datetime(["2026-12-04"]))
    data.loc[data.index[0], "Close"] = float("nan")
    now = datetime(2026, 12, 7, 11, 0, tzinfo=ZoneInfo("Europe/London"))
    with pytest.raises(ValueError, match="Non-finite"):
        validate_completed_daily_bars(data, "VUSA.L", now)
    with pytest.raises(ValueError, match="exchange timezone"):
        validate_completed_daily_bars(bars(pd.to_datetime(["2026-12-04"])), "XYZ", now)


def test_requires_timezone_aware_validation_clock():
    data = bars(pd.to_datetime(["2026-12-04"]))
    with pytest.raises(ValueError, match="timezone-aware"):
        validate_completed_daily_bars(data, "VUSA.L", datetime(2026, 12, 7, 11, 0))
