"""Research-only timestamp-aware FX alignment regression tests."""
import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from research.fx_timestamp_alignment import align_fx_observations


class FxTimestampAlignmentTests(unittest.TestCase):
    def test_uses_latest_observation_at_or_before_asset_time(self):
        assets = pd.DatetimeIndex([
            "2026-12-04 10:00:00+00:00",
            "2026-12-04 11:00:00+00:00",
        ])
        fx = pd.DataFrame({
            "timestamp": [
                "2026-12-04 09:30:00+00:00",
                "2026-12-04 10:30:00+00:00",
                "2026-12-04 11:30:00+00:00",
            ],
            "rate": [0.79, 0.80, 0.81],
        })
        result = align_fx_observations(assets, fx, max_age="2h")
        self.assertEqual(result["rate"].tolist(), [0.79, 0.80])
        self.assertTrue((result["timestamp"] <= result["asset_time"]).all())

    def test_preserves_original_asset_order(self):
        assets = pd.DatetimeIndex([
            "2026-12-04 11:00:00+00:00",
            "2026-12-04 10:00:00+00:00",
        ])
        fx = pd.DataFrame({
            "timestamp": ["2026-12-04 09:00:00+00:00", "2026-12-04 10:30:00+00:00"],
            "rate": [0.78, 0.79],
        })
        result = align_fx_observations(assets, fx, max_age="3h")
        self.assertEqual(result["rate"].tolist(), [0.79, 0.78])

    def test_rejects_fx_observation_after_asset_time(self):
        assets = pd.DatetimeIndex(["2026-12-04 10:00:00+00:00"])
        fx = pd.DataFrame({"timestamp": ["2026-12-04 10:00:01+00:00"], "rate": [0.79]})
        with self.assertRaisesRegex(ValueError, "No sufficiently recent"):
            align_fx_observations(assets, fx)

    def test_rejects_observation_older_than_max_age(self):
        assets = pd.DatetimeIndex(["2026-12-04 12:00:00+00:00"])
        fx = pd.DataFrame({"timestamp": ["2026-12-04 09:00:00+00:00"], "rate": [0.79]})
        with self.assertRaisesRegex(ValueError, "No sufficiently recent"):
            align_fx_observations(assets, fx, max_age="2h")

    def test_rejects_naive_asset_timestamp(self):
        assets = pd.DatetimeIndex(["2026-12-04 10:00:00"])
        fx = pd.DataFrame({"timestamp": ["2026-12-04 09:00:00+00:00"], "rate": [0.79]})
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            align_fx_observations(assets, fx)

    def test_rejects_naive_fx_timestamp(self):
        assets = pd.DatetimeIndex(["2026-12-04 10:00:00+00:00"])
        fx = pd.DataFrame({"timestamp": ["2026-12-04 09:00:00"], "rate": [0.79]})
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            align_fx_observations(assets, fx)

    def test_rejects_duplicate_fx_timestamps_after_timezone_normalisation(self):
        assets = pd.DatetimeIndex(["2026-12-04 10:00:00+00:00"])
        fx = pd.DataFrame({
            "timestamp": ["2026-12-04 10:00:00+00:00", "2026-12-04 11:00:00+01:00"],
            "rate": [0.79, 0.80],
        })
        with self.assertRaisesRegex(ValueError, "Duplicate FX"):
            align_fx_observations(assets, fx)

    def test_rejects_invalid_fx_rates(self):
        assets = pd.DatetimeIndex(["2026-12-04 10:00:00+00:00"])
        for rate in [0.0, -1.0, float("nan"), float("inf"), True, False, "not-a-rate"]:
            with self.subTest(rate=rate):
                fx = pd.DataFrame({"timestamp": ["2026-12-04 09:00:00+00:00"], "rate": [rate]})
                with self.assertRaisesRegex(ValueError, "finite and positive"):
                    align_fx_observations(assets, fx)

    def test_accepts_mixed_gmt_and_bst_offsets_as_utc_instants(self):
        assets = pd.DatetimeIndex(["2026-07-01 10:00:00+01:00"])
        fx = pd.DataFrame({
            "timestamp": ["2026-07-01 08:30:00+00:00", "2026-07-01 10:00:00+01:00"],
            "rate": [0.78, 0.79],
        })
        result = align_fx_observations(assets, fx, max_age="2h")
        self.assertEqual(float(result.loc[0, "rate"]), 0.79)


    def test_rejects_negative_maximum_fx_age(self):
        assets = pd.DatetimeIndex(["2026-12-04 10:00:00+00:00"])
        fx = pd.DataFrame({
            "timestamp": ["2026-12-04 09:00:00+00:00"],
            "rate": [0.79],
        })
        with self.assertRaisesRegex(ValueError, "maximum age"):
            align_fx_observations(assets, fx, max_age="-1s")

    def test_rejects_nat_maximum_fx_age(self):
        assets = pd.DatetimeIndex(["2026-12-04 10:00:00+00:00"])
        fx = pd.DataFrame({
            "timestamp": ["2026-12-04 09:00:00+00:00"],
            "rate": [0.79],
        })
        with self.assertRaisesRegex(ValueError, "maximum age"):
            align_fx_observations(assets, fx, max_age="NaT")

    def test_rejects_boolean_maximum_fx_age(self):
        assets = pd.DatetimeIndex(["2026-12-04 10:00:00+00:00"])
        fx = pd.DataFrame({
            "timestamp": ["2026-12-04 09:00:00+00:00"],
            "rate": [0.79],
        })
        for max_age in (True, False):
            with self.subTest(max_age=max_age):
                with self.assertRaisesRegex(ValueError, "maximum age"):
                    align_fx_observations(assets, fx, max_age=max_age)

    def test_rejects_unparseable_maximum_fx_age(self):
        assets = pd.DatetimeIndex(["2026-12-04 10:00:00+00:00"])
        fx = pd.DataFrame({
            "timestamp": ["2026-12-04 09:00:00+00:00"],
            "rate": [0.79],
        })
        with self.assertRaisesRegex(ValueError, "maximum age"):
            align_fx_observations(assets, fx, max_age="not-a-duration")

    def test_weekend_uses_friday_rate_within_explicit_age_limit(self):
        assets = pd.DatetimeIndex(["2026-12-06 16:00:00+00:00"])
        fx = pd.DataFrame({
            "timestamp": ["2026-12-04 16:00:00+00:00"],
            "rate": [0.79],
        })
        result = align_fx_observations(assets, fx, max_age="3D")
        self.assertEqual(float(result.loc[0, "rate"]), 0.79)
        self.assertEqual(result.loc[0, "age"], pd.Timedelta("2D"))

    def test_market_holiday_gap_fails_when_rate_exceeds_age_limit(self):
        assets = pd.DatetimeIndex(["2026-12-08 16:00:00+00:00"])
        fx = pd.DataFrame({
            "timestamp": ["2026-12-04 16:00:00+00:00"],
            "rate": [0.79],
        })
        with self.assertRaisesRegex(ValueError, "No sufficiently recent"):
            align_fx_observations(assets, fx, max_age="3D")


if __name__ == "__main__":
    unittest.main(verbosity=2)
