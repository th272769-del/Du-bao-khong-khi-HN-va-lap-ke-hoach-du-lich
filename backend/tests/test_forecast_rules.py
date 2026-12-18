import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd

from fastapi import HTTPException

from app.api.routes import forecast, model_evaluation
from app.core.exceptions import ForecastWindowError
from app.repositories.air_quality_csv import AirQualityCsvRepository
from app.services.forecast_service import ForecastService
from scripts.train_model import build_daily_training_data, daily_eligibility_audit, evaluate_daily_split


class FakeRepository:
    cache_token = 0

    def __init__(self, frame):
        self.frame = frame

    def load(self):
        return self.frame


class PersistenceModel:
    def predict(self, features):
        return np.repeat(features["pm25_lag_1"].to_numpy()[:, None], 24, axis=1)


class IncrementDailyModel:
    def predict(self, features):
        return features["pm25_lag_1"].to_numpy()[:, None] + np.arange(1, 25, dtype=float)[None, :]


class FakeModelRepository:
    cache_token = 0

    def load(self):
        return PersistenceModel()


class EvaluationCatalog:
    def evaluation(self):
        return {"available": True, "metrics": {"mae": 1.0}, "test_predictions": []}


class UnavailableLiveForecast:
    def forecast(self, hours=24):
        raise ForecastWindowError("22/24 giờ PM2.5 liên tục")


class ForecastRulesTests(unittest.TestCase):
    @staticmethod
    def frame(index, pm25):
        return pd.DataFrame(
            {
                "pm25": pm25,
                "temperature_c": np.nan,
                "humidity_percent": np.nan,
                "wind_speed_ms": np.nan,
            },
            index=index,
        )

    def test_daily_training_features_use_only_previous_calendar_day(self):
        index = pd.date_range("2025-01-01", periods=96, freq="h", tz="Asia/Ho_Chi_Minh")
        frame = self.frame(index, np.arange(96, dtype=float))
        features, targets, metadata = build_daily_training_data(frame)
        row = metadata.index[metadata["forecast_date"] == pd.Timestamp("2025-01-02", tz="Asia/Ho_Chi_Minh")][0]
        self.assertEqual(features.iloc[row]["pm25_lag_1"], 23)
        self.assertEqual(features.iloc[row]["pm25_lag_3"], 21)
        self.assertEqual(features.iloc[row]["pm25_lag_24"], 0)
        self.assertEqual(targets.iloc[row].tolist(), list(np.arange(24, 48, dtype=float)))
        self.assertEqual(metadata.iloc[row]["forecast_origin"].hour, 23)

    def test_test_day_target_changes_do_not_change_its_input_features(self):
        index = pd.date_range("2025-01-01", periods=96, freq="h", tz="Asia/Ho_Chi_Minh")
        original = self.frame(index, np.arange(96, dtype=float))
        changed = original.copy()
        changed.loc[index[24:48], "pm25"] = 9000.0
        features_a, targets_a, metadata_a = build_daily_training_data(original)
        features_b, targets_b, metadata_b = build_daily_training_data(changed)
        row_a = metadata_a.index[metadata_a["forecast_date"] == pd.Timestamp("2025-01-02", tz="Asia/Ho_Chi_Minh")][0]
        row_b = metadata_b.index[metadata_b["forecast_date"] == pd.Timestamp("2025-01-02", tz="Asia/Ho_Chi_Minh")][0]
        pd.testing.assert_series_equal(features_a.iloc[row_a], features_b.iloc[row_b])
        self.assertNotEqual(targets_a.iloc[row_a, 0], targets_b.iloc[row_b, 0])

    def test_daily_evaluation_reports_metrics_per_day_and_aggregated_pairs(self):
        features = pd.DataFrame({"pm25_lag_1": [1.0, 10.0]})
        actual = np.vstack([np.arange(24, dtype=float), np.arange(24, dtype=float) + 10])
        targets = pd.DataFrame(actual)
        metadata = pd.DataFrame({
            "forecast_date": pd.to_datetime(["2025-01-01", "2025-01-02"]),
            "forecast_origin": pd.to_datetime(["2024-12-31 23:00", "2025-01-01 23:00"]),
            "target_start": pd.to_datetime(["2025-01-01", "2025-01-02"]),
            "target_end": pd.to_datetime(["2025-01-01 23:00", "2025-01-02 23:00"]),
        })

        class OffsetModel:
            def predict(self, rows):
                return actual + np.vstack([np.ones(24), np.full(24, 3.0)])

        result = evaluate_daily_split(OffsetModel(), features, targets, metadata)
        self.assertEqual([day["forecast_date"] for day in result["by_day"]], ["2025-01-01", "2025-01-02"])
        self.assertEqual([day["hours_scored"] for day in result["by_day"]], [24, 24])
        self.assertEqual(result["by_day"][0]["model_metrics"]["mae"], 1.0)
        self.assertEqual(result["by_day"][1]["model_metrics"]["mae"], 3.0)
        self.assertEqual(result["model_metrics"]["mae"], 2.0)

    def test_daily_eligibility_audit_counts_target_and_history_reasons(self):
        index = pd.date_range("2025-01-01", periods=120, freq="h", tz="Asia/Ho_Chi_Minh")
        frame = self.frame(index, np.arange(120, dtype=float)).drop(index[48])
        _, _, metadata = build_daily_training_data(frame)
        audit = daily_eligibility_audit(frame, metadata)
        reasons = {item["forecast_date"]: item["reason"] for item in audit["forecast_days_excluded_details"]}
        self.assertEqual(reasons["2025-01-03"], "target_day_missing_or_incomplete")
        self.assertEqual(reasons["2025-01-04"], "previous_24_hour_history_incomplete")
        self.assertEqual(audit["forecast_days_excluded"], len(audit["forecast_days_excluded_details"]))

    def test_daily_training_does_not_bridge_long_gaps(self):
        index = pd.date_range("2025-01-01", periods=120, freq="h", tz="Asia/Ho_Chi_Minh")
        frame = self.frame(index, np.arange(120, dtype=float)).drop(index[30:34])
        _, _, metadata = build_daily_training_data(frame)
        dates = set(metadata["forecast_date"].dt.date.astype(str))
        self.assertNotIn("2025-01-02", dates)
        self.assertNotIn("2025-01-03", dates)
        self.assertIn("2025-01-04", dates)

    def test_daily_training_does_not_fill_short_pm25_gaps(self):
        index = pd.date_range("2025-01-01", periods=96, freq="h", tz="Asia/Ho_Chi_Minh")
        frame = self.frame(index, np.arange(96, dtype=float)).drop(index[10])
        _, _, metadata = build_daily_training_data(frame)
        dates = set(metadata["forecast_date"].dt.date.astype(str))
        self.assertNotIn("2025-01-02", dates)
        self.assertIn("2025-01-03", dates)

    def test_live_forecast_does_not_fill_short_pm25_gaps(self):
        index = pd.date_range("2026-01-25 00:00", periods=26, freq="h", tz="Asia/Ho_Chi_Minh")
        frame = self.frame(index, np.arange(26, dtype=float)).drop(index[[2, 3]])
        service = ForecastService(FakeRepository(frame), object(), "Asia/Ho_Chi_Minh")
        with self.assertRaisesRegex(ForecastWindowError, "22/24"):
            service._history_window(frame)

    def test_test_evaluation_api_is_available_when_live_forecast_is_not(self):
        evaluation = model_evaluation(EvaluationCatalog())
        self.assertTrue(evaluation["available"])
        self.assertIn("metrics", evaluation)
        with self.assertRaises(HTTPException) as error:
            forecast(hours=24, service=UnavailableLiveForecast())
        self.assertEqual(error.exception.status_code, 422)

    def test_forecast_refuses_to_backtrack_when_latest_history_is_short(self):
        index = pd.date_range("2026-01-25 14:00", periods=18, freq="h", tz="Asia/Ho_Chi_Minh")
        frame = self.frame(index, np.arange(18, dtype=float))
        service = ForecastService(FakeRepository(frame), object(), "Asia/Ho_Chi_Minh")
        with self.assertRaisesRegex(ForecastWindowError, "18/24"):
            service._history_window(frame)

    def test_forecast_builds_24_points_for_calendar_day_after_latest_observation(self):
        index = pd.date_range("2025-12-01 12:00", periods=30, freq="h", tz="Asia/Ho_Chi_Minh")
        frame = self.frame(index, np.arange(30, dtype=float))
        frame["temperature_c"] = 20.0
        frame["humidity_percent"] = 50.0
        frame["wind_speed_ms"] = 1.0
        service = ForecastService(FakeRepository(frame), FakeModelRepository(), "Asia/Ho_Chi_Minh")

        result = service._build_forecast(24)

        self.assertEqual(len(result["points"]), 24)
        self.assertEqual(str(result["forecast_date"]), "2025-12-03")
        self.assertEqual(result["points"][0]["datetime"].hour, 0)
        self.assertEqual(result["points"][-1]["datetime"].hour, 23)
        self.assertTrue(all(point["predicted_pm25"] == 29.0 for point in result["points"]))

    def test_direct_model_returns_24_distinct_hourly_predictions(self):
        index = pd.date_range("2025-12-01 12:00", periods=30, freq="h", tz="Asia/Ho_Chi_Minh")
        frame = self.frame(index, np.arange(30, dtype=float))
        frame["temperature_c"] = 20.0
        frame["humidity_percent"] = 50.0
        frame["wind_speed_ms"] = 1.0
        model_repository = FakeModelRepository()
        model_repository.load = lambda: IncrementDailyModel()
        service = ForecastService(FakeRepository(frame), model_repository, "Asia/Ho_Chi_Minh")

        result = service._build_forecast(24)
        values = [point["predicted_pm25"] for point in result["points"]]
        self.assertEqual(len(values), 24)
        self.assertEqual(len(set(values)), 24)
        self.assertEqual(values, sorted(values))

    def test_csv_repository_caches_parsed_data_and_returns_a_copy(self):
        with TemporaryDirectory() as temporary_directory:
            csv_path = Path(temporary_directory) / "air.csv"
            pd.DataFrame(
                {"datetime": ["2025-01-01 00:00:00", "2025-01-01 01:00:00"], "pm25": [12, 13]}
            ).to_csv(csv_path, index=False)
            repository = AirQualityCsvRepository(csv_path, "Asia/Ho_Chi_Minh")

            with patch("app.repositories.air_quality_csv.pd.read_csv", wraps=pd.read_csv) as read_csv:
                first = repository.load()
                first.iloc[0, first.columns.get_loc("pm25")] = 999
                second = repository.load()

            self.assertEqual(read_csv.call_count, 1)
            self.assertEqual(second.iloc[0]["pm25"], 12)
            self.assertEqual(str(second.index.tz), "Asia/Ho_Chi_Minh")


if __name__ == "__main__":
    unittest.main()
