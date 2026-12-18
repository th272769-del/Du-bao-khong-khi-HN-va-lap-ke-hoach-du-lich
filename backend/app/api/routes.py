from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import get_catalog_service, get_forecast_service
from app.core.exceptions import BackendDataError, ForecastWindowError, InvalidDataError, ResourceUnavailableError
from app.domain.travel_recommendation import build_travel_recommendation
from app.schemas.dashboard import DashboardResponse
from app.schemas.evaluation import ModelEvaluation
from app.schemas.forecast import ForecastResponse, ForecastSummaryResponse
from app.schemas.recommendation import RecommendationsResponse
from app.services.catalog_service import CatalogService
from app.services.forecast_service import ForecastService


router = APIRouter()


def _raise_api_error(error: BackendDataError) -> None:
    if isinstance(error, ResourceUnavailableError):
        code, http_status = "RESOURCE_UNAVAILABLE", status.HTTP_503_SERVICE_UNAVAILABLE
    elif isinstance(error, ForecastWindowError):
        code, http_status = "FORECAST_WINDOW_UNAVAILABLE", status.HTTP_422_UNPROCESSABLE_ENTITY
    elif isinstance(error, InvalidDataError):
        code, http_status = "INVALID_PROJECT_DATA", status.HTTP_500_INTERNAL_SERVER_ERROR
    else:
        code, http_status = "BACKEND_DATA_ERROR", status.HTTP_500_INTERNAL_SERVER_ERROR
    raise HTTPException(status_code=http_status, detail={"code": code, "message": str(error)}) from error


@router.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/dashboard", response_model=DashboardResponse, tags=["dashboard"])
def dashboard(service: ForecastService = Depends(get_forecast_service)) -> dict:
    try:
        return service.dashboard()
    except BackendDataError as error:
        _raise_api_error(error)


@router.get("/forecast", response_model=ForecastResponse, tags=["forecast"])
def forecast(
    hours: int = Query(default=24, ge=24, le=24),
    service: ForecastService = Depends(get_forecast_service),
) -> dict:
    try:
        return service.forecast(hours=hours)
    except BackendDataError as error:
        _raise_api_error(error)


@router.get("/forecast/summary", response_model=ForecastSummaryResponse, tags=["forecast"])
def forecast_summary(service: ForecastService = Depends(get_forecast_service)) -> dict:
    try:
        result = service.forecast(hours=24)
        return {
            "generated_at": result["generated_at"],
            "forecast_date": result["forecast_date"],
            "data_window": result["data_window"],
            "summary": result["summary"],
        }
    except BackendDataError as error:
        _raise_api_error(error)


@router.get("/recommendations", response_model=RecommendationsResponse, tags=["recommendations"])
def recommendations(service: ForecastService = Depends(get_forecast_service)) -> dict:
    try:
        forecast_result = service.forecast(hours=24)
    except BackendDataError as error:
        _raise_api_error(error)
    try:
        return build_travel_recommendation(forecast_result)
    except BackendDataError as error:
        _raise_api_error(error)


@router.get("/recommendations/test", response_model=RecommendationsResponse, tags=["recommendations"])
def test_recommendations(
    forecast_date: date = Query(..., description="Ngày dự báo đủ điều kiện trong tập Test (YYYY-MM-DD)"),
    service: CatalogService = Depends(get_catalog_service),
) -> dict:
    """Build historical travel guidance from Test predictions, never Test actuals."""
    evaluation = service.evaluation()
    rows = evaluation.get("test_predictions") or []
    selected = [row for row in rows if row.get("forecast_date") == forecast_date.isoformat()]
    if not selected:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "TEST_FORECAST_UNAVAILABLE", "message": f"Ngày {forecast_date.isoformat()} không có dự báo đủ điều kiện trong tập Test."},
        )
    try:
        # Copy predicted PM2.5 only. Actual Test values are used only elsewhere
        # to score the model and are intentionally excluded from recommendation input.
        points = [
            {"datetime": datetime.fromisoformat(row["datetime"]), "predicted_pm25": row["predicted_pm25"]}
            for row in selected
        ]
        origin = datetime.fromisoformat(selected[0]["forecast_origin"])
    except (KeyError, TypeError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"code": "INVALID_TEST_PREDICTIONS", "message": "Artifact Test thiếu thời gian hoặc PM2.5 dự báo hợp lệ."},
        ) from error
    try:
        return build_travel_recommendation(
            {
                "generated_at": datetime.now(timezone.utc),
                "forecast_date": forecast_date,
                "data_window": {"latest_observation_at": origin, "forecast_origin_at": origin},
                "points": points,
            }
        )
    except BackendDataError as error:
        _raise_api_error(error)
@router.get("/locations", tags=["locations"])
def locations(service: CatalogService = Depends(get_catalog_service)) -> dict:
    try:
        items = service.locations()
        return {"items": items, "count": len(items)}
    except InvalidDataError as error:
        _raise_api_error(error)


@router.get("/model/evaluation", response_model=ModelEvaluation, tags=["model"])
def model_evaluation(service: CatalogService = Depends(get_catalog_service)) -> dict:
    return service.evaluation()
