from pathlib import Path
from typing import Any

import joblib

from app.core.exceptions import InvalidDataError, ResourceUnavailableError


class ModelArtifactRepository:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._model: Any | None = None
        self._cached_token: int | None = None

    @property
    def cache_token(self) -> int:
        return self._path.stat().st_mtime_ns if self._path.exists() else -1

    def load(self) -> Any:
        token = self.cache_token
        if self._model is not None and token == self._cached_token:
            return self._model
        if not self._path.exists():
            raise ResourceUnavailableError(f"Chưa có mô hình đã huấn luyện: {self._path}")
        try:
            self._model = joblib.load(self._path)
        except Exception as exc:
            raise InvalidDataError(f"Không nạp được mô hình: {exc}") from exc
        if not hasattr(self._model, "predict"):
            raise InvalidDataError("Tệp mô hình không có phương thức predict().")
        self._cached_token = token
        return self._model
