from datetime import date, datetime

from app.schemas.common import ApiSchema, DataWindow


class LatestMeasurement(ApiSchema):
    observed_at: datetime
    pm25: float


class DashboardResponse(ApiSchema):
    generated_at: datetime
    data_window: DataWindow
    forecast_date: date
    data_status: str
    data_age_hours: float
    forecast_available: bool
    available_history_hours: int
    forecast_unavailable_reason: str | None = None
    latest_measurement: LatestMeasurement | None
    message: str
