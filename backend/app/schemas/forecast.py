from datetime import date, datetime

from pydantic import Field

from app.schemas.common import ApiSchema, DataWindow


class ForecastPoint(ApiSchema):
    datetime: datetime
    predicted_pm25: float = Field(ge=0)


class ForecastSummary(ApiSchema):
    mean_pm25: float = Field(ge=0)
    mean_aqi_estimated: int = Field(ge=0, le=500)
    mean_aqi_category_estimated: str
    min_pm25: float = Field(ge=0)
    min_at: datetime
    max_pm25: float = Field(ge=0)
    max_at: datetime
    lowest_forecast_hours: list[datetime]


class ForecastResponse(ApiSchema):
    generated_at: datetime
    forecast_date: date
    horizon_hours: int
    unit: str = "µg/m³"
    data_window: DataWindow
    weather_assumption: str
    aqi_method_note: str
    outdoor_guidance: str
    summary: ForecastSummary
    points: list[ForecastPoint]


class ForecastSummaryResponse(ApiSchema):
    generated_at: datetime
    forecast_date: date
    data_window: DataWindow
    summary: ForecastSummary
