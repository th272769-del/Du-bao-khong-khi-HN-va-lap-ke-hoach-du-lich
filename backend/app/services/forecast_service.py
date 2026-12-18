from copy import deepcopy
from datetime import datetime, timezone
from threading import RLock

import numpy as np
import pandas as pd

from app.core.exceptions import ForecastWindowError
from app.domain.aqi import estimate_pm25_index
from app.domain.features import DAILY_MODEL_FEATURES, build_daily_feature_row
from app.repositories.air_quality_csv import AirQualityCsvRepository, WEATHER_COLUMNS
from app.repositories.model_artifact import ModelArtifactRepository


class ForecastService:
    def __init__(
        self,
        data_repository: AirQualityCsvRepository,
        model_repository: ModelArtifactRepository,
        timezone_name: str,
    ) -> None:
        self._data_repository = data_repository
        self._model_repository = model_repository
        self._timezone = timezone_name
        self._forecast_cache: dict[tuple[int, int, int], dict] = {}
        self._cache_lock = RLock()

    def _history_window(self, frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp]:
        latest_observation = frame.index.max()
        hourly = frame.asfreq("h")
        end = int(hourly.index.get_loc(latest_observation))
        if end < 23:
            available = self._trailing_history_hours(hourly, end)
            raise ForecastWindowError(
                f"Mốc quan trắc mới nhất {latest_observation.isoformat()} chỉ có "
                f"{available}/24 giờ lịch sử; cần dữ liệu liên tục để dự báo ngày "
                f"{(latest_observation.normalize() + pd.Timedelta(days=1)).date()}. "
                "Hệ thống không thay bằng một giai đoạn cũ hơn."
            )
        candidate = hourly.iloc[end - 23 : end + 1]
        if len(candidate) != 24 or candidate["pm25"].isna().any():
            available = self._trailing_history_hours(hourly, end)
            raise ForecastWindowError(
                f"Mốc quan trắc mới nhất {latest_observation.isoformat()} chỉ có "
                f"{available}/24 giờ PM2.5 liên tục khả dụng; cần dữ liệu liên tục "
                f"để dự báo ngày {(latest_observation.normalize() + pd.Timedelta(days=1)).date()}. "
                "Hệ thống không thay bằng một giai đoạn cũ hơn."
            )
        return candidate, latest_observation

    @staticmethod
    def _trailing_history_hours(hourly: pd.DataFrame, end: int) -> int:
        count = 0
        for value in hourly["pm25"].iloc[: end + 1].iloc[::-1]:
            if pd.isna(value):
                break
            count += 1
        return count

    def forecast(self, hours: int = 24) -> dict:
        if hours != 24:
            raise ValueError("Dự báo ngày kế tiếp phải gồm đúng 24 giờ (00:00–23:00).")
        cache_key = (
            hours,
            self._data_repository.cache_token,
            self._model_repository.cache_token,
        )
        with self._cache_lock:
            cached = self._forecast_cache.get(cache_key)
            if cached is not None:
                # Keep the expensive forecast cached, but report the time of this
                # response rather than the time the cache was first populated.
                response = deepcopy(cached)
                response["generated_at"] = datetime.now(timezone.utc)
                return response
            result = self._build_forecast(hours)
            self._forecast_cache.clear()
            self._forecast_cache[cache_key] = result
            return result

    def _build_forecast(self, hours: int) -> dict:
        frame = self._data_repository.load()
        history_frame, latest_observation = self._history_window(frame)
        origin = history_frame.index[-1]
        model = self._model_repository.load()

        values = history_frame["pm25"].astype(float).tolist()
        # Weather NaNs are handled by the deployed Pipeline imputer, whose
        # medians were fitted only on train+validation rows.
        weather = {
            column: float(history_frame[column].iloc[-1])
            if pd.notna(history_frame[column].iloc[-1])
            else float("nan")
            for column in WEATHER_COLUMNS
        }
        forecast_day = origin.normalize() + pd.Timedelta(days=1)
        feature_row = build_daily_feature_row(values, origin, forecast_day, weather)
        feature_frame = pd.DataFrame([feature_row], columns=DAILY_MODEL_FEATURES)
        prediction = np.asarray(model.predict(feature_frame), dtype=float)
        if prediction.shape != (1, 24) or not np.isfinite(prediction).all():
            raise ForecastWindowError(
                f"Mô hình phải trả đúng 24 giá trị PM2.5 hữu hạn; nhận được shape {prediction.shape}."
            )
        pm_values = np.maximum(prediction[0], 0.0)
        future_times = pd.date_range(start=forecast_day, periods=hours, freq="h")
        points = [
            {
                "datetime": target_time.to_pydatetime(),
                "predicted_pm25": round(float(value), 3),
            }
            for target_time, value in zip(future_times, pm_values, strict=True)
        ]
        mean_pm25 = float(pm_values.mean())
        daily_estimate = estimate_pm25_index(mean_pm25)
        min_index = int(pm_values.argmin())
        max_index = int(pm_values.argmax())
        now = datetime.now(timezone.utc)
        return {
            "generated_at": now,
            "forecast_date": forecast_day.date(),
            "horizon_hours": hours,
            "data_window": {
                "latest_observation_at": latest_observation.to_pydatetime(),
                "forecast_origin_at": origin.to_pydatetime(),
            },
            "weather_assumption": "Dùng thời tiết quan trắc tại mốc dự báo cuối cùng cho toàn bộ thời hạn; chưa có dự báo thời tiết tương lai. Giá trị thời tiết thiếu được xử lý bởi imputer đã fit trên dữ liệu huấn luyện.",
            "outdoor_guidance": self._outdoor_guidance(daily_estimate.index, daily_estimate.category),
            "aqi_method_note": "AQI tham khảo chỉ được ước tính từ PM2.5 trung bình 24 giờ theo breakpoint EPA 2024; không quy đổi từng giá trị PM2.5 theo giờ thành AQI.",
            "summary": {
                "mean_pm25": round(mean_pm25, 3),
                "mean_aqi_estimated": daily_estimate.index,
                "mean_aqi_category_estimated": daily_estimate.category,
                "min_pm25": round(float(pm_values[min_index]), 3),
                "min_at": points[min_index]["datetime"],
                "max_pm25": round(float(pm_values[max_index]), 3),
                "max_at": points[max_index]["datetime"],
                "lowest_forecast_hours": [point["datetime"] for point in sorted(points, key=lambda point: point["predicted_pm25"])[:5]],
            },
            "points": points,
        }

    @staticmethod
    def _outdoor_guidance(aqi_value: int, category: str) -> str:
        if aqi_value <= 50:
            return f"AQI tham khảo theo trung bình PM2.5 24 giờ ở mức {category}. Có thể cân nhắc hoạt động ngoài trời thông thường, nhưng vẫn cần theo dõi quan trắc thực tế và điều kiện thời tiết."
        if aqi_value <= 100:
            return f"AQI tham khảo ở mức {category}. Nên cân nhắc thời lượng hoạt động; người nhạy cảm với ô nhiễm không khí cần chú ý triệu chứng."
        if aqi_value <= 150:
            return f"AQI tham khảo ở mức {category}. Nhóm nhạy cảm nên hạn chế hoạt động ngoài trời kéo dài; cân nhắc phương án trong nhà."
        return f"AQI tham khảo ở mức {category}. Nên hạn chế hoạt động ngoài trời và cân nhắc điều chỉnh kế hoạch. Đây là dự báo tham khảo, không phải cảnh báo chính thức."

    def dashboard(self) -> dict:
        frame = self._data_repository.load()
        latest_time = frame.index.max()
        latest = frame.loc[latest_time]
        pm25 = float(latest["pm25"])
        now = datetime.now(timezone.utc)
        local_now = pd.Timestamp.now(tz=self._timezone)
        latest_local = latest_time.tz_convert(self._timezone)
        age_hours = max(0.0, (local_now - latest_local).total_seconds() / 3600)
        data_status = "recent" if age_hours <= 24 else "historical"
        hourly = frame.asfreq("h")
        latest_position = int(hourly.index.get_loc(latest_time))
        available_history_hours = self._trailing_history_hours(hourly, latest_position)
        forecast_date = latest_time.normalize() + pd.Timedelta(days=1)
        forecast_available = available_history_hours >= 24
        availability_message = (
            ""
            if forecast_available
            else f"Chưa thể dự báo ngày {forecast_date.date()}: có {available_history_hours}/24 giờ PM2.5 liên tục tại cuối tập dữ liệu."
        )
        return {
            "generated_at": now,
            "data_window": {
                "latest_observation_at": latest_time.to_pydatetime(),
                "forecast_origin_at": None,
            },
            "forecast_date": forecast_date.date(),
            "data_status": data_status,
            "data_age_hours": round(age_hours, 1),
            "forecast_available": forecast_available,
            "available_history_hours": min(available_history_hours, 24),
            "forecast_unavailable_reason": availability_message or None,
            "latest_measurement": {
                "observed_at": latest_time.to_pydatetime(),
                "pm25": round(pm25, 3),
            },
            "message": "Số đo cuối là nồng độ PM2.5 theo giờ, không phải AQI. AQI tham khảo chỉ được ước tính từ PM2.5 trung bình 24 giờ theo breakpoint EPA 2024; không phải VN_AQI hay AQI công bố chính thức. Dữ liệu quá 24 giờ được gắn nhãn lịch sử.",
        }
