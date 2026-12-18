from collections.abc import Sequence

import numpy as np
import pandas as pd


MODEL_FEATURES = (
    "pm25_lag_1",
    "pm25_lag_3",
    "pm25_lag_24",
    "temperature_c",
    "humidity_percent",
    "wind_speed_ms",
    "hour_sin",
    "hour_cos",
    "day_sin",
    "day_cos",
)


def build_feature_row(
    history: Sequence[float],
    target_time: pd.Timestamp,
    weather: dict[str, float],
) -> dict[str, float]:
    if len(history) < 24:
        raise ValueError("At least 24 hourly PM2.5 values are required")

    hour_angle = 2 * np.pi * target_time.hour / 24
    weekday_angle = 2 * np.pi * target_time.dayofweek / 7
    return {
        "pm25_lag_1": float(history[-1]),
        "pm25_lag_3": float(history[-3]),
        "pm25_lag_24": float(history[-24]),
        **weather,
        "hour_sin": float(np.sin(hour_angle)),
        "hour_cos": float(np.cos(hour_angle)),
        "day_sin": float(np.sin(weekday_angle)),
        "day_cos": float(np.cos(weekday_angle)),
    }

# Direct multi-output features for a calendar-day forecast (24 outputs at once).
DAILY_MODEL_FEATURES = (
    "pm25_lag_1",
    "pm25_lag_3",
    "pm25_lag_24",
    "pm25_mean_24h",
    "pm25_std_24h",
    "pm25_min_24h",
    "pm25_max_24h",
    "pm25_mean_last_3h",
    "pm25_mean_last_6h",
    "pm25_mean_previous_6h",
    "pm25_trend_last_6h",
    "temperature_c",
    "humidity_percent",
    "wind_speed_ms",
    "forecast_weekday_sin",
    "forecast_weekday_cos",
    "forecast_month_sin",
    "forecast_month_cos",
    "origin_hour",
)


def build_daily_feature_row(
    history: Sequence[float],
    origin: pd.Timestamp,
    forecast_day: pd.Timestamp,
    weather: dict[str, float],
) -> dict[str, float]:
    """Build one feature row using only the 24-hour history at the origin."""
    if len(history) < 24:
        raise ValueError("At least 24 hourly PM2.5 values are required")
    values = np.asarray(history[-24:], dtype=float)
    weekday_angle = 2 * np.pi * forecast_day.dayofweek / 7
    month_angle = 2 * np.pi * (forecast_day.month - 1) / 12
    return {
        "pm25_lag_1": float(values[-1]),
        "pm25_lag_3": float(values[-3]),
        "pm25_lag_24": float(values[0]),
        "pm25_mean_24h": float(values.mean()),
        "pm25_std_24h": float(values.std()),
        "pm25_min_24h": float(values.min()),
        "pm25_max_24h": float(values.max()),
        "pm25_mean_last_3h": float(values[-3:].mean()),
        "pm25_mean_last_6h": float(values[-6:].mean()),
        "pm25_mean_previous_6h": float(values[-12:-6].mean()),
        "pm25_trend_last_6h": float(values[-3:].mean() - values[-6:-3].mean()),
        **weather,
        "forecast_weekday_sin": float(np.sin(weekday_angle)),
        "forecast_weekday_cos": float(np.cos(weekday_angle)),
        "forecast_month_sin": float(np.sin(month_angle)),
        "forecast_month_cos": float(np.cos(month_angle)),
        "origin_hour": float(origin.hour),
    }
