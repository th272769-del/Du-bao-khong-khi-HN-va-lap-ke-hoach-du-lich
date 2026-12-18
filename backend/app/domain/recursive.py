from collections.abc import Sequence
from typing import Protocol

import numpy as np
import pandas as pd

from app.domain.features import MODEL_FEATURES, build_feature_row


class Regressor(Protocol):
    def predict(self, features: pd.DataFrame) -> Sequence[float]: ...


def recursive_predict(
    model: Regressor,
    history: Sequence[float],
    origin: pd.Timestamp,
    weather: dict[str, float],
    hours: int,
) -> np.ndarray:
    """Predict consecutive hours without reading future observations."""
    return recursive_predict_batch(model, [history], [origin], [weather], hours)[0]


def recursive_predict_batch(
    model: Regressor,
    histories: Sequence[Sequence[float]],
    origins: Sequence[pd.Timestamp],
    weather_by_origin: Sequence[dict[str, float]],
    hours: int,
) -> np.ndarray:
    """Run recursive forecasts for many origins, batching each forecast step."""
    if hours < 1:
        raise ValueError("hours must be positive")
    if not histories or len(histories) != len(origins) or len(origins) != len(weather_by_origin):
        raise ValueError("Histories, origins and weather inputs must have the same non-zero length")
    values_by_origin = [[float(value) for value in history] for history in histories]
    if any(len(values) < 24 for values in values_by_origin):
        raise ValueError("At least 24 hourly PM2.5 values are required for every origin")

    predictions = np.empty((len(values_by_origin), hours), dtype=float)
    for step in range(1, hours + 1):
        rows = [
            build_feature_row(values, origin + pd.Timedelta(hours=step), weather)
            for values, origin, weather in zip(values_by_origin, origins, weather_by_origin, strict=True)
        ]
        features = pd.DataFrame(rows, columns=MODEL_FEATURES)
        step_predictions = np.asarray(model.predict(features), dtype=float).reshape(-1)
        if len(step_predictions) != len(values_by_origin) or not np.isfinite(step_predictions).all():
            raise ValueError("The model returned a non-finite PM2.5 value")
        step_predictions = np.maximum(step_predictions, 0.0)
        predictions[:, step - 1] = step_predictions
        for values, prediction in zip(values_by_origin, step_predictions, strict=True):
            values.append(float(prediction))
    return predictions
