import json
from pathlib import Path
from typing import Any

import pandas as pd

from app.core.exceptions import InvalidDataError, ResourceUnavailableError


class JsonFileRepository:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> dict[str, Any]:
        if not self._path.exists():
            raise ResourceUnavailableError(f"Không tìm thấy tệp: {self._path}")
        try:
            value = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise InvalidDataError(f"Không đọc được JSON: {exc}") from exc
        if not isinstance(value, dict):
            raise InvalidDataError("Tệp JSON phải chứa một object.")
        return value


class LocationCsvRepository:
    REQUIRED_COLUMNS = {"id", "name", "category", "latitude", "longitude"}

    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> list[dict[str, Any]]:
        if not self._path.exists():
            return []
        try:
            frame = pd.read_csv(self._path)
        except (OSError, pd.errors.ParserError) as exc:
            raise InvalidDataError(f"Không đọc được danh sách địa điểm: {exc}") from exc
        frame.columns = [str(column).strip().lower() for column in frame.columns]
        if not self.REQUIRED_COLUMNS.issubset(frame.columns):
            missing = sorted(self.REQUIRED_COLUMNS.difference(frame.columns))
            raise InvalidDataError(f"Tệp địa điểm thiếu cột: {', '.join(missing)}")
        return frame.fillna("").to_dict(orient="records")
