from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "Hanoi Air Quality Forecast API"
    api_prefix: str = "/api/v1"
    timezone: str = "Asia/Ho_Chi_Minh"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    data_file: Path = Path("data/hanoi_aqi_ml_ready_fixed.csv")
    model_file: Path = Path("artifacts/random_forest.joblib")
    evaluation_file: Path = Path("artifacts/evaluation.json")
    locations_file: Path = Path("data/locations.csv")
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    def resolve_path(self, path: Path) -> Path:
        return path if path.is_absolute() else BACKEND_ROOT / path


@lru_cache
def get_settings() -> Settings:
    return Settings()
