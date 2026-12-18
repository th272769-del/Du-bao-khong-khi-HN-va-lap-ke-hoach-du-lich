from datetime import date, datetime, timedelta
import unittest
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from app.api.routes import recommendations, test_recommendations as historical_recommendations
from app.core.exceptions import ForecastWindowError, InvalidDataError
from app.domain.aqi import estimate_pm25_index
from app.domain.travel_recommendation import DISCLAIMER, build_travel_recommendation
from app.schemas.recommendation import RecommendationsResponse


TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def make_forecast(values=None):
    values = values if values is not None else [float(i + 10) for i in range(24)]
    start = datetime(2025, 5, 1, tzinfo=TZ)
    points = [
        {"datetime": start + timedelta(hours=i), "predicted_pm25": value}
        for i, value in enumerate(values)
    ]
    return {
        "generated_at": datetime(2025, 4, 30, 23, tzinfo=TZ),
        "forecast_date": date(2025, 5, 1),
        "data_window": {"latest_observation_at": start - timedelta(hours=1), "forecast_origin_at": start - timedelta(hours=1)},
        "points": points,
    }


class TravelRecommendationTests(unittest.TestCase):
    def test_top_five_matches_independent_sort_and_aqi_conversion(self):
        values = [float((i * 7) % 31 + 1) for i in range(24)]
        forecast = make_forecast(values)
        result = build_travel_recommendation(forecast)
        expected = sorted(forecast["points"], key=lambda point: (point["predicted_pm25"], point["datetime"]))[:5]
        self.assertEqual(len(result["lower_pm25_hours"]), 5)
        self.assertEqual([row["datetime"] for row in result["lower_pm25_hours"]], [row["datetime"] for row in expected])
        for row, source in zip(result["lower_pm25_hours"], expected, strict=True):
            aqi = estimate_pm25_index(source["predicted_pm25"])
            self.assertEqual(row["predicted_pm25"], source["predicted_pm25"])
            self.assertEqual(row["pm25_index_estimated"], aqi.index)
            self.assertEqual(row["pm25_category_estimated"], aqi.category)
        self.assertEqual(result["disclaimer"], DISCLAIMER)

    def test_aqi_levels_drive_activity_guidance_and_indoor_alternatives(self):
        cases = [
            (5.0, "Tốt", "consider", False),
            (20.0, "Trung bình", "caution", True),
            (40.0, "Kém", "limit", True),
            (80.0, "Xấu", "limit", True),
            (180.0, "Rất xấu", "limit", True),
        ]
        for concentration, category, status, has_alternative in cases:
            with self.subTest(category=category):
                result = build_travel_recommendation(make_forecast([concentration] * 24))
                self.assertEqual(result["daily_category_estimated"], category)
                self.assertEqual(result["activities"][0]["status"], status)
                self.assertEqual(bool(result["indoor_alternatives"]), has_alternative)

    def test_rejects_missing_forecast_hours(self):
        forecast = make_forecast()
        forecast["points"].pop()
        with self.assertRaisesRegex(ForecastWindowError, "23/24"):
            build_travel_recommendation(forecast)

    def test_rejects_invalid_concentrations(self):
        for bad_value in (float("nan"), float("inf"), -0.1, 500.5):
            with self.subTest(value=bad_value):
                forecast = make_forecast()
                forecast["points"][0]["predicted_pm25"] = bad_value
                with self.assertRaises(InvalidDataError):
                    build_travel_recommendation(forecast)

    def test_rejects_incomplete_or_duplicate_timeline(self):
        forecast = make_forecast()
        forecast["points"][7]["datetime"] += timedelta(hours=1)
        with self.assertRaisesRegex(ForecastWindowError, "24 giờ liên tục"):
            build_travel_recommendation(forecast)

    def test_equal_pm25_uses_earlier_time_as_tie_breaker(self):
        result = build_travel_recommendation(make_forecast([1.0] * 24))
        self.assertEqual([row["datetime"].hour for row in result["lower_pm25_hours"]], [0, 1, 2, 3, 4])

    def test_no_forecast_points_returns_clear_error(self):
        forecast = make_forecast()
        forecast["points"] = []
        with self.assertRaisesRegex(ForecastWindowError, "0/24"):
            build_travel_recommendation(forecast)

    def test_recommendations_api_returns_validated_complete_response(self):
        class Service:
            def forecast(self, hours):
                self.hours = hours
                return make_forecast()

        service = Service()
        result = recommendations(service)
        response = RecommendationsResponse.model_validate(result)
        self.assertEqual(service.hours, 24)
        self.assertEqual(len(response.lower_pm25_hours), 5)
        self.assertEqual(len(response.activities), 5)
        self.assertEqual(response.daily_aqi_estimated, estimate_pm25_index(sum(range(10, 34)) / 24).index)

    def test_recommendations_api_reports_insufficient_forecast(self):
        class Service:
            def forecast(self, hours):
                forecast = make_forecast()
                forecast["points"] = forecast["points"][:-1]
                return forecast

        with self.assertRaises(HTTPException) as context:
            recommendations(Service())
        self.assertEqual(context.exception.status_code, 422)
        self.assertIn("23/24", context.exception.detail["message"])

    def test_test_day_api_uses_selected_date_and_only_forecast_values(self):
        forecast_day = date(2025, 5, 1)
        origin = datetime(2025, 4, 30, 23, tzinfo=TZ).isoformat()
        rows = [
            {
                "forecast_date": forecast_day.isoformat(),
                "forecast_origin": origin,
                "datetime": (datetime(2025, 5, 1, tzinfo=TZ) + timedelta(hours=i)).isoformat(),
                "predicted_pm25": float(24 - i),
                "actual_pm25": float(1000 + i),
            }
            for i in range(24)
        ]

        class Service:
            def __init__(self, predictions):
                self.predictions = predictions

            def evaluation(self):
                return {"available": True, "test_predictions": self.predictions}

        first = RecommendationsResponse.model_validate(historical_recommendations(forecast_day, Service(rows)))
        rows_with_different_actuals = [dict(row, actual_pm25=-999999.0) for row in rows]
        second = RecommendationsResponse.model_validate(historical_recommendations(forecast_day, Service(rows_with_different_actuals)))
        self.assertEqual(first.forecast_date, forecast_day)
        self.assertEqual(len(first.lower_pm25_hours), 5)
        self.assertEqual([slot.predicted_pm25 for slot in first.lower_pm25_hours], [slot.predicted_pm25 for slot in second.lower_pm25_hours])
        self.assertEqual([slot.datetime.hour for slot in first.lower_pm25_hours], [23, 22, 21, 20, 19])

    def test_test_day_api_rejects_unknown_or_incomplete_dates(self):
        class Service:
            def __init__(self, predictions):
                self.predictions = predictions

            def evaluation(self):
                return {"available": True, "test_predictions": self.predictions}

        with self.assertRaises(HTTPException) as missing:
            historical_recommendations(date(2025, 6, 1), Service([]))
        self.assertEqual(missing.exception.status_code, 404)

        rows = [
            {
                "forecast_date": "2025-05-01",
                "forecast_origin": datetime(2025, 4, 30, 23, tzinfo=TZ).isoformat(),
                "datetime": (datetime(2025, 5, 1, tzinfo=TZ) + timedelta(hours=i)).isoformat(),
                "predicted_pm25": float(i),
            }
            for i in range(23)
        ]
        with self.assertRaises(HTTPException) as incomplete:
            historical_recommendations(date(2025, 5, 1), Service(rows))
        self.assertEqual(incomplete.exception.status_code, 422)
        self.assertIn("23/24", incomplete.exception.detail["message"])


if __name__ == "__main__":
    unittest.main()
