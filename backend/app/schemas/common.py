from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ApiSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DataWindow(ApiSchema):
    latest_observation_at: datetime | None
    forecast_origin_at: datetime | None = None
