"""Build travel guidance from one complete forecast day only."""

from datetime import timedelta
import math

from app.core.exceptions import ForecastWindowError, InvalidDataError
from app.domain.aqi import estimate_pm25_index


DISCLAIMER = (
    "Khuyến nghị được xây dựng dựa trên kết quả dự báo PM2.5 và AQI tương ứng. "
    "Đây là thông tin tham khảo hỗ trợ lập kế hoạch du lịch, không phải cam kết "
    "về điều kiện môi trường thực tế hoặc tư vấn y tế."
)


def _activity_guidance(aqi: int) -> tuple[str, list[dict[str, str]], list[str]]:
    if aqi <= 50:
        overall = "AQI dự báo ở mức Tốt; các hoạt động ngoài trời có thể được cân nhắc, nhưng điều kiện thực tế vẫn có thể khác."
        activities = [
            {"name": "Đi bộ ngoài trời", "status": "consider", "reason": "AQI dự báo ở mức Tốt; hãy cân nhắc điều kiện tại thời điểm đi."},
            {"name": "Tham quan hồ", "status": "consider", "reason": "PM2.5 dự báo tương đối thấp trong nhóm ngưỡng hiện cấu hình."},
            {"name": "Dạo phố", "status": "consider", "reason": "Có thể cân nhắc và theo dõi thay đổi chất lượng không khí."},
            {"name": "Tham quan địa điểm ngoài trời", "status": "consider", "reason": "Dự báo khu vực ở mức Tốt, không đại diện riêng cho từng địa điểm."},
            {"name": "Hoạt động trong nhà", "status": "optional", "reason": "Lựa chọn thay thế nếu điều kiện thực tế không thuận lợi."},
        ]
        alternatives: list[str] = []
    elif aqi <= 100:
        overall = "AQI dự báo ở mức Trung bình; cân nhắc thời lượng hoạt động ngoài trời và theo dõi cảnh báo cập nhật."
        activities = [
            {"name": "Đi bộ ngoài trời", "status": "caution", "reason": "AQI ở mức Trung bình; cân nhắc rút ngắn thời lượng nếu điều kiện thực tế xấu đi."},
            {"name": "Tham quan hồ", "status": "caution", "reason": "Dự báo khu vực ở mức Trung bình, không phải số đo riêng tại hồ."},
            {"name": "Dạo phố", "status": "caution", "reason": "Theo dõi cảnh báo và cân nhắc lịch linh hoạt."},
            {"name": "Tham quan địa điểm ngoài trời", "status": "caution", "reason": "Nên cân nhắc thời lượng dựa trên điều kiện tại chỗ."},
            {"name": "Hoạt động trong nhà", "status": "consider", "reason": "Có thể chọn nếu muốn giảm thời gian ở ngoài trời."},
        ]
        alternatives = ["Tham quan bảo tàng", "Tham quan không gian triển lãm", "Tham quan công trình trong nhà", "Nghỉ ngơi tại địa điểm trong nhà"]
    elif aqi <= 150:
        overall = "AQI dự báo ở mức Kém; nên hạn chế hoạt động ngoài trời và cân nhắc chuyển sang lịch trình trong nhà."
        activities = [
            {"name": "Đi bộ ngoài trời", "status": "limit", "reason": "AQI dự báo ở mức Kém; cân nhắc hạn chế hoạt động ngoài trời."},
            {"name": "Tham quan hồ", "status": "limit", "reason": "Dự báo khu vực ở mức Kém; không có phép đo riêng tại hồ."},
            {"name": "Dạo phố", "status": "limit", "reason": "Cân nhắc đổi thời gian hoặc rút khỏi lịch trình ngoài trời."},
            {"name": "Tham quan địa điểm ngoài trời", "status": "limit", "reason": "Ưu tiên phương án trong nhà; dữ liệu không đánh giá riêng địa điểm."},
            {"name": "Hoạt động trong nhà", "status": "prefer", "reason": "Lựa chọn thay thế phù hợp hơn theo mức AQI dự báo."},
        ]
        alternatives = ["Tham quan bảo tàng", "Tham quan không gian triển lãm", "Tham quan công trình trong nhà", "Nghỉ ngơi tại địa điểm trong nhà"]
    else:
        overall = "AQI dự báo ở mức Xấu trở lên; nên hạn chế hoạt động ngoài trời và cân nhắc thay đổi kế hoạch du lịch."
        activities = [
            {"name": "Đi bộ ngoài trời", "status": "limit", "reason": "AQI dự báo từ mức Xấu trở lên; nên hạn chế hoạt động ngoài trời."},
            {"name": "Tham quan hồ", "status": "limit", "reason": "Cân nhắc đổi lịch; dự báo không đại diện số đo riêng tại hồ."},
            {"name": "Dạo phố", "status": "limit", "reason": "Cân nhắc thay bằng hoạt động trong nhà hoặc đổi kế hoạch."},
            {"name": "Tham quan địa điểm ngoài trời", "status": "limit", "reason": "Dự báo khu vực ở mức Xấu trở lên."},
            {"name": "Hoạt động trong nhà", "status": "prefer", "reason": "Ưu tiên cân nhắc lịch trình trong nhà theo mức dự báo."},
        ]
        alternatives = ["Tham quan bảo tàng", "Tham quan không gian triển lãm", "Tham quan công trình trong nhà", "Nghỉ ngơi tại địa điểm trong nhà"]
    return overall, activities, alternatives


def build_travel_recommendation(forecast: dict) -> dict:
    """Validate a full forecast day, then rank its hours and build guidance."""
    points = forecast.get("points")
    if not isinstance(points, list) or len(points) != 24:
        count = len(points) if isinstance(points, list) else 0
        raise ForecastWindowError(f"Cần đúng 24 mốc dự báo hợp lệ; hiện có {count}/24. Không tạo hoặc điền mốc còn thiếu.")

    normalized: list[tuple[object, float]] = []
    for point in points:
        try:
            timestamp = point["datetime"]
            value = float(point["predicted_pm25"])
        except (KeyError, TypeError, ValueError) as error:
            raise InvalidDataError("Kết quả dự báo có mốc thiếu thời gian hoặc PM2.5 không hợp lệ.") from error
        if not math.isfinite(value) or value < 0 or value > 500.4:
            raise InvalidDataError("PM2.5 dự báo phải là số hữu hạn trong khoảng 0–500,4 µg/m³ để tính AQI theo cấu hình hiện tại.")
        normalized.append((timestamp, value))

    normalized.sort(key=lambda row: row[0])
    first = normalized[0][0]
    try:
        expected = [first.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=i) for i in range(24)]
        if first != expected[0] or [row[0] for row in normalized] != expected:
            raise ForecastWindowError("24 mốc dự báo phải là 24 giờ liên tục từ 00:00 đến 23:00 cùng một ngày.")
    except (AttributeError, TypeError) as error:
        raise InvalidDataError("Thời gian trong kết quả dự báo không đúng định dạng.") from error

    mean_pm25 = sum(value for _, value in normalized) / 24
    daily_aqi = estimate_pm25_index(mean_pm25)
    overall, activities, alternatives = _activity_guidance(daily_aqi.index)
    ranked = sorted(normalized, key=lambda row: (row[1], row[0]))[:5]
    best_hours = [
        {
            "rank": rank,
            "datetime": timestamp,
            "predicted_pm25": value,
            "pm25_index_estimated": (estimate := estimate_pm25_index(value)).index,
            "pm25_category_estimated": estimate.category,
        }
        for rank, (timestamp, value) in enumerate(ranked, start=1)
    ]
    return {
        "generated_at": forecast["generated_at"],
        "forecast_date": forecast["forecast_date"],
        "scope": "Hà Nội - trạm tham chiếu",
        "data_window": forecast["data_window"],
        "daily_pm25": round(mean_pm25, 3),
        "daily_aqi_estimated": daily_aqi.index,
        "daily_category_estimated": daily_aqi.category,
        "activity_outlook": overall,
        "activities": activities,
        "indoor_alternatives": alternatives,
        "lower_pm25_hours": best_hours,
        "message": "Top 5 được chọn từ đúng 24 giá trị PM2.5 dự báo, tăng dần; khi bằng nhau ưu tiên thời điểm sớm hơn. AQI từng giờ là giá trị tương đương tham khảo theo chuẩn EPA 2024 đang cấu hình, không phải AQI chính thức.",
        "disclaimer": DISCLAIMER,
    }
