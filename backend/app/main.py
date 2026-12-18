from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import get_settings
from app.core.exceptions import BackendDataError


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    description=(
        "API dự báo PM2.5 theo giờ cho Hà Nội. AQI tương đương chỉ để tham khảo: "
        "ngưỡng PM2.5 trung bình 24 giờ của EPA 2024 được áp lên kết quả theo giờ, "
        "không thay thế VN_AQI hay AQI công bố chính thức."
    ),
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)
app.include_router(router, prefix=settings.api_prefix)


@app.exception_handler(BackendDataError)
async def handle_backend_data_error(_: Request, error: BackendDataError) -> JSONResponse:
    body = {"code": "BACKEND_DATA_ERROR", "message": str(error)}
    return JSONResponse(status_code=503, content=body)
