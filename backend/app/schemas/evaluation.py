from pydantic import Field

from app.schemas.common import ApiSchema


class ModelEvaluation(ApiSchema):
    available: bool
    model_name: str | None = None
    trained_through: str | None = None
    test_evaluation_trained_through: str | None = None
    test_evaluation_fit_rows: int | None = Field(default=None, ge=0)
    deployment_fit_rows: int | None = Field(default=None, ge=0)
    deployment_fit_policy: str | None = None
    source_data_through: str | None = None
    test_period_start: str | None = None
    test_period_end: str | None = None
    test_samples: int | None = Field(default=None, ge=0)
    split_policy: str | None = None
    split_rows: dict[str, int] | None = None
    metrics: dict[str, float] | None = None
    baseline_metrics: dict[str, float] | None = None
    forecast_24h: dict | None = None
    validation_tuning: list[dict] | None = None
    selected_params: dict | None = None
    test_prediction_preview: list[dict] | None = None
    test_predictions: list[dict] | None = None
    prediction_file: str | None = None
    data_quality: dict | None = None
    note: str = "Đánh giá dự báo ngày kế tiếp theo thời gian, đủ 24 giờ 00:00–23:00."
