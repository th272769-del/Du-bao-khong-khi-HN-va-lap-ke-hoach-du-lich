from functools import lru_cache

from app.core.config import get_settings
from app.repositories.air_quality_csv import AirQualityCsvRepository
from app.repositories.file_repository import JsonFileRepository, LocationCsvRepository
from app.repositories.model_artifact import ModelArtifactRepository
from app.services.catalog_service import CatalogService
from app.services.forecast_service import ForecastService


@lru_cache
def get_forecast_service() -> ForecastService:
    settings = get_settings()
    return ForecastService(
        data_repository=AirQualityCsvRepository(settings.resolve_path(settings.data_file), settings.timezone),
        model_repository=ModelArtifactRepository(settings.resolve_path(settings.model_file)),
        timezone_name=settings.timezone,
    )


@lru_cache
def get_catalog_service() -> CatalogService:
    settings = get_settings()
    return CatalogService(
        locations=LocationCsvRepository(settings.resolve_path(settings.locations_file)),
        evaluation=JsonFileRepository(settings.resolve_path(settings.evaluation_file)),
    )
