from dataclasses import dataclass


@dataclass(frozen=True)
class AirQualityEstimate:
    index: int
    category: str


# U.S. EPA 2024 PM2.5 AQI breakpoints. This is a PM2.5-only estimate,
# not an official Vietnam AQI measurement. The concentration is truncated
# to one decimal place before interpolation, as required by the AQI method.
BREAKPOINTS = (
    (0.0, 9.0, 0, 50, "Tốt"),
    (9.1, 35.4, 51, 100, "Trung bình"),
    (35.5, 55.4, 101, 150, "Kém"),
    (55.5, 125.4, 151, 200, "Xấu"),
    (125.5, 225.4, 201, 300, "Rất xấu"),
    (225.5, 325.4, 301, 400, "Nguy hại"),
    (325.5, 500.4, 401, 500, "Nguy hại"),
)


def estimate_pm25_index(pm25: float) -> AirQualityEstimate:
    if pm25 < 0:
        raise ValueError("PM2.5 must be non-negative")

    pm25 = int(pm25 * 10) / 10
    for lower_concentration, upper_concentration, lower_index, upper_index, category in BREAKPOINTS:
        if lower_concentration <= pm25 <= upper_concentration:
            value = (upper_index - lower_index) * (pm25 - lower_concentration)
            value /= upper_concentration - lower_concentration
            return AirQualityEstimate(index=round(value + lower_index), category=category)

    return AirQualityEstimate(index=500, category="Nguy hại")
