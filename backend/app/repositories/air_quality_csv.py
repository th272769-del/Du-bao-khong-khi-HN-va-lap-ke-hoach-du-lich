from threading import RLock
from pathlib import Path

import pandas as pd

from app.core.exceptions import InvalidDataError, ResourceUnavailableError


COLUMN_ALIASES = {
    "datetime": "observed_at",
    "timestamp": "observed_at",
    "temperature": "temperature_c",
    "temperature_2m": "temperature_c",
    "humidity": "humidity_percent",
    "relative_humidity_2m": "humidity_percent",
    "wind_speed": "wind_speed_ms",
    "wind_speed_10m": "wind_speed_ms",
}
REQUIRED_COLUMNS = {"observed_at", "pm25"}
WEATHER_COLUMNS = ("temperature_c", "humidity_percent", "wind_speed_ms")


def _to_local_timestamp(value: object, timezone: str) -> object:
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return pd.NaT
    timestamp = pd.Timestamp(parsed)
    if timestamp.tzinfo is None:
        return timestamp.tz_localize(timezone)
    return timestamp.tz_convert(timezone)


class AirQualityCsvRepository:
    def __init__(self, path: Path, timezone: str) -> None:
        self._path = path
        self._timezone = timezone
        self._cache_lock = RLock()
        self._cached_token: int | None = None
        self._cached_frame: pd.DataFrame | None = None

    @property
    def cache_token(self) -> int:
        return self._path.stat().st_mtime_ns if self._path.exists() else -1

    def load(self) -> pd.DataFrame:
        if not self._path.exists():
            raise ResourceUnavailableError(f"Không tìm thấy dữ liệu CSV: {self._path}")

        with self._cache_lock:
            token = self.cache_token
            if self._cached_frame is not None and token == self._cached_token:
                return self._cached_frame.copy(deep=True)

            try:
                frame = pd.read_csv(self._path)
            except (OSError, pd.errors.ParserError) as exc:
                raise InvalidDataError(f"Không đọc được CSV: {exc}") from exc

            frame.columns = [str(column).strip().lower() for column in frame.columns]
            rename = {name: target for name, target in COLUMN_ALIASES.items() if name in frame.columns}
            frame = frame.rename(columns=rename)
            if not REQUIRED_COLUMNS.issubset(frame.columns):
                missing = sorted(REQUIRED_COLUMNS.difference(frame.columns))
                raise InvalidDataError(f"CSV thiếu cột bắt buộc: {', '.join(missing)}")

            parsed = pd.to_datetime(frame["observed_at"], errors="coerce")
            if isinstance(parsed.dtype, pd.DatetimeTZDtype):
                parsed = parsed.dt.tz_convert(self._timezone)
            elif pd.api.types.is_datetime64_dtype(parsed.dtype):
                parsed = parsed.dt.tz_localize(self._timezone)
            else:
                # Mixed aware and naive timestamp formats need per-value
                # normalization; the common uniform formats stay vectorized.
                parsed = frame["observed_at"].map(
                    lambda value: _to_local_timestamp(value, self._timezone)
                )
            frame["observed_at"] = parsed
            frame["pm25"] = pd.to_numeric(frame["pm25"], errors="coerce")
            for column in WEATHER_COLUMNS:
                if column not in frame:
                    frame[column] = float("nan")
                frame[column] = pd.to_numeric(frame[column], errors="coerce")

            frame = frame.dropna(subset=["observed_at", "pm25"])
            frame = frame.loc[frame["pm25"] >= 0].sort_values("observed_at")
            if frame["observed_at"].duplicated().any():
                raise InvalidDataError("CSV có thời điểm quan trắc trùng nhau.")
            if frame.empty:
                raise InvalidDataError("CSV không có số đo PM2.5 hợp lệ.")

            result = frame.set_index("observed_at")
            self._cached_frame = result
            self._cached_token = self.cache_token
            return result.copy(deep=True)
