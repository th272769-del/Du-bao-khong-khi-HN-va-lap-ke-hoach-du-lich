from datetime import date, datetime

from app.schemas.common import ApiSchema, DataWindow


class HourRecommendation(ApiSchema):
    rank: int
    datetime: datetime
    predicted_pm25: float
    pm25_index_estimated: int
    pm25_category_estimated: str


class ActivityRecommendation(ApiSchema):
    name: str
    status: str
    reason: str


class RecommendationsResponse(ApiSchema):
    generated_at: datetime
    forecast_date: date
    scope: str = "Hà Nội - trạm tham chiếu"
    data_window: DataWindow
    daily_pm25: float
    daily_aqi_estimated: int
    daily_category_estimated: str
    activity_outlook: str
    activities: list[ActivityRecommendation]
    indoor_alternatives: list[str]
    message: str
    disclaimer: str
    lower_pm25_hours: list[HourRecommendation]
