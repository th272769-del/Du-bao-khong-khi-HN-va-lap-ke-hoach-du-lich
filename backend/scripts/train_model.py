"""Train a direct 24-output Random Forest for the next calendar day.

Each training sample predicts the 24 hourly PM2.5 values for one calendar day
(00:00-23:00) from the latest valid 24-hour history on the preceding day.
The RandomForestRegressor natively supports multi-output regression, so this
avoids recursive error accumulation and never repeats a single forecast value.
"""

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

from app.core.config import get_settings
from app.domain.features import DAILY_MODEL_FEATURES, build_daily_feature_row
from app.repositories.air_quality_csv import AirQualityCsvRepository, WEATHER_COLUMNS

TARGET_COLUMNS = tuple(f"target_pm25_{hour:02d}" for hour in range(24))


def build_daily_training_data(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Create daily examples; every target consists of 24 observed hourly labels."""
    ordered = frame.sort_index().copy()
    if ordered.index.has_duplicates:
        raise ValueError("Duplicate timestamps are not allowed for training.")
    hourly = ordered.asfreq("h")
    observed_pm25 = hourly["pm25"].notna()
    # PM2.5 gaps are not observations. Keep only windows with 24 real,
    # consecutive measurements; never fill PM2.5 for features or labels.
    history_pm25 = hourly["pm25"]

    feature_rows: list[dict[str, float]] = []
    target_rows: list[np.ndarray] = []
    metadata_rows: list[dict[str, object]] = []

    # A forecast day is always the calendar day after the day containing origin.
    for forecast_day in pd.date_range(
        ordered.index.min().normalize() + pd.Timedelta(days=1),
        ordered.index.max().normalize(),
        freq="D",
    ):
        target_times = pd.date_range(forecast_day, periods=24, freq="h")
        if not target_times.isin(hourly.index).all() or not observed_pm25.reindex(target_times).all():
            continue

        previous_day = forecast_day - pd.Timedelta(days=1)
        previous_day_rows = ordered.loc[ordered.index.normalize() == previous_day]
        if previous_day_rows.empty:
            continue
        origin = previous_day_rows.index.max()
        origin_position = int(hourly.index.get_indexer([origin])[0])
        if origin_position < 23:
            continue
        history = history_pm25.iloc[origin_position - 23 : origin_position + 1]
        if len(history) != 24 or history.isna().any():
            continue

        weather = {
            column: float(hourly.loc[origin, column])
            if pd.notna(hourly.loc[origin, column])
            else float("nan")
            for column in WEATHER_COLUMNS
        }
        feature_rows.append(
            build_daily_feature_row(history.astype(float).tolist(), origin, forecast_day, weather)
        )
        target_rows.append(hourly.loc[target_times, "pm25"].to_numpy(dtype=float))
        metadata_rows.append(
            {
                "forecast_date": forecast_day,
                "forecast_origin": origin,
                "target_start": target_times[0],
                "target_end": target_times[-1],
                "origin_hour": int(origin.hour),
            }
        )

    if not feature_rows:
        raise RuntimeError("Không tạo được mẫu ngày nào có đủ lịch sử và 24 nhãn PM2.5 quan trắc.")
    features = pd.DataFrame(feature_rows, columns=DAILY_MODEL_FEATURES)
    targets = pd.DataFrame(np.vstack(target_rows), columns=TARGET_COLUMNS)
    metadata = pd.DataFrame(metadata_rows)
    return features, targets, metadata


def make_model(params: dict) -> Pipeline:
    """Fit weather imputation only on the training samples."""
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
            ("regressor", RandomForestRegressor(**params, random_state=42, n_jobs=1)),
        ]
    )


def metrics(actual: np.ndarray | pd.DataFrame, predicted: np.ndarray) -> dict[str, float]:
    actual_values = np.asarray(actual, dtype=float).reshape(-1)
    predicted_values = np.asarray(predicted, dtype=float).reshape(-1)
    return {
        "mae": round(float(mean_absolute_error(actual_values, predicted_values)), 4),
        "rmse": round(float(mean_squared_error(actual_values, predicted_values) ** 0.5), 4),
        "r2": round(float(r2_score(actual_values, predicted_values)), 4),
    }


def evaluate_daily_split(
    model: Pipeline,
    features: pd.DataFrame,
    targets: pd.DataFrame,
    metadata: pd.DataFrame,
) -> dict:
    """Score all 24 output hours on the same calendar-day examples."""
    predicted = np.asarray(model.predict(features), dtype=float)
    actual = targets.to_numpy(dtype=float)
    if predicted.shape != actual.shape:
        raise RuntimeError(f"Mô hình trả shape {predicted.shape}, kỳ vọng {actual.shape}.")
    predicted = np.maximum(predicted, 0.0)
    persistence = np.repeat(features["pm25_lag_1"].to_numpy(dtype=float)[:, None], 24, axis=1)

    by_horizon = []
    for hour in range(24):
        by_horizon.append(
            {
                "hour_ahead": hour + 1,
                "model_metrics": metrics(actual[:, hour], predicted[:, hour]),
                "baseline_metrics": metrics(actual[:, hour], persistence[:, hour]),
            }
        )

    by_day = []
    for row_index, meta in metadata.reset_index(drop=True).iterrows():
        by_day.append(
            {
                "forecast_date": pd.Timestamp(meta["forecast_date"]).date().isoformat(),
                "hours_scored": int(actual.shape[1]),
                "model_metrics": metrics(actual[row_index], predicted[row_index]),
                "baseline_metrics": metrics(actual[row_index], persistence[row_index]),
            }
        )

    prediction_rows = []
    for row_index, meta in metadata.reset_index(drop=True).iterrows():
        for hour in range(24):
            prediction_rows.append(
                {
                    "forecast_date": pd.Timestamp(meta["forecast_date"]).date().isoformat(),
                    "forecast_origin": pd.Timestamp(meta["forecast_origin"]).isoformat(),
                    "datetime": (pd.Timestamp(meta["forecast_date"]) + pd.Timedelta(hours=hour)).isoformat(),
                    "hour": hour,
                    "actual_pm25": float(actual[row_index, hour]),
                    "predicted_pm25": float(predicted[row_index, hour]),
                    "error_pm25": float(predicted[row_index, hour] - actual[row_index, hour]),
                }
            )

    return {
        "available": True,
        "horizon_hours": 24,
        "forecast_origins": int(len(metadata)),
        "test_samples": int(actual.size),
        "forecast_date_start": pd.Timestamp(metadata.iloc[0]["forecast_date"]).date().isoformat(),
        "forecast_date_end": pd.Timestamp(metadata.iloc[-1]["forecast_date"]).date().isoformat(),
        "test_period_start": pd.Timestamp(metadata.iloc[0]["target_start"]).isoformat(),
        "test_period_end": pd.Timestamp(metadata.iloc[-1]["target_end"]).isoformat(),
        "model_metrics": metrics(actual, predicted),
        "baseline_metrics": metrics(actual, persistence),
        "by_horizon": by_horizon,
        "by_day": by_day,
        "baseline_name": "Persistence (giữ PM2.5 quan trắc cuối cùng trước ngày dự báo)",
        "forecast_alignment": "Mỗi mẫu dùng dữ liệu lịch sử đến bản ghi cuối cùng của ngày liền trước và dự báo đúng 24 mốc 00:00–23:00.",
        "weather_policy": "Chỉ dùng thời tiết quan trắc tại mốc gốc của ngày trước; dữ liệu thời tiết thiếu được SimpleImputer học trung vị trên tập Train.",
        "prediction_rows": prediction_rows,
    }


def daily_eligibility_audit(original: pd.DataFrame, daily_metadata: pd.DataFrame) -> dict:
    """Explain why calendar forecast days did not produce a training/test row."""
    ordered = original.sort_index()
    hourly = ordered.asfreq("h")
    observed = hourly["pm25"].notna()
    included = {pd.Timestamp(value).date() for value in daily_metadata["forecast_date"]}
    details = []
    for forecast_day in pd.date_range(
        ordered.index.min().normalize() + pd.Timedelta(days=1),
        ordered.index.max().normalize(),
        freq="D",
    ):
        if forecast_day.date() in included:
            continue
        target_times = pd.date_range(forecast_day, periods=24, freq="h")
        target_present = target_times.isin(hourly.index)
        target_observed = observed.reindex(target_times, fill_value=False).to_numpy(dtype=bool)
        target_count = int(target_observed.sum())
        if not target_present.all() or not target_observed.all():
            reason = "target_day_missing_or_incomplete"
            history_count = 0
        else:
            previous_day = forecast_day - pd.Timedelta(days=1)
            previous_rows = ordered.loc[ordered.index.normalize() == previous_day]
            if previous_rows.empty:
                reason = "no_observation_on_previous_calendar_day"
                history_count = 0
            else:
                origin = previous_rows.index.max()
                origin_position = int(hourly.index.get_indexer([origin])[0])
                history = hourly["pm25"].iloc[max(0, origin_position - 23) : origin_position + 1]
                history_count = int(history.notna().sum())
                if origin_position < 23 or len(history) != 24 or history.isna().any():
                    reason = "previous_24_hour_history_incomplete"
                else:
                    # Kept metadata is the source of truth; this branch highlights
                    # any future disagreement between the builder and audit rules.
                    reason = "feature_builder_excluded_day"
        details.append(
            {
                "forecast_date": forecast_day.date().isoformat(),
                "reason": reason,
                "target_observed_hours": target_count,
                "history_observed_hours": history_count,
            }
        )
    reason_counts: dict[str, int] = {}
    for item in details:
        reason_counts[item["reason"]] = reason_counts.get(item["reason"], 0) + 1
    return {"forecast_days_excluded": len(details), "forecast_days_excluded_by_reason": reason_counts, "forecast_days_excluded_details": details}


def audit_summary(original: pd.DataFrame, daily_metadata: pd.DataFrame, eligibility: dict) -> dict:
    gaps = original.index.to_series().diff().dropna()
    missing_hours = (gaps / pd.Timedelta(hours=1)).round().astype(int) - 1
    return {
        "source_rows": int(len(original)),
        "source_columns": int(original.shape[1] + 1),
        "source_start": original.index.min().isoformat(),
        "source_end": original.index.max().isoformat(),
        "daily_samples_kept": int(len(daily_metadata)),
        "forecast_days_excluded": eligibility["forecast_days_excluded"],
        "forecast_days_excluded_by_reason": eligibility["forecast_days_excluded_by_reason"],
        "forecast_days_excluded_details": eligibility["forecast_days_excluded_details"],
        "sample_definition": "Một mẫu = 24 giá trị PM2.5 quan trắc liên tục của một ngày lịch; đầu vào là 24 giờ lịch sử hợp lệ kết thúc ở bản ghi cuối ngày trước.",
        "timestamp_gap_count": int((gaps > pd.Timedelta(hours=1)).sum()),
        "missing_hour_slots": int(missing_hours.clip(lower=0).sum()),
        "gaps_over_2_missing_hours": int((gaps > pd.Timedelta(hours=3)).sum()),
        "gaps_over_24_hours": int((gaps > pd.Timedelta(hours=24)).sum()),
        "longest_gap_hours": round(float(gaps.max() / pd.Timedelta(hours=1)), 1) if len(gaps) else 0.0,
        "pm25_over_150_retained": int((original["pm25"] > 150).sum()),
        "history_fill_policy": "Không fill/interpolate PM2.5; chỉ dùng cửa sổ gồm 24 quan trắc thực tế liên tục.",
    }


def _metric_rank(tuning: list[dict]) -> None:
    """Equal-weight ranking: low MAE, low RMSE, high R²."""
    for metric_name, reverse in (("mae", False), ("rmse", False), ("r2", True)):
        ordered = sorted(
            range(len(tuning)),
            key=lambda i: tuning[i]["validation_24h_metrics"][metric_name],
            reverse=reverse,
        )
        for rank, index in enumerate(ordered, start=1):
            tuning[index].setdefault("metric_ranks", {})[metric_name] = rank
    for item in tuning:
        item["rank_sum"] = sum(item["metric_ranks"].values())


def main() -> None:
    # Windows consoles may use a legacy code page that cannot print Unicode
    # workspace paths. Keep training output from failing after artifacts save.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    settings = get_settings()
    repository = AirQualityCsvRepository(settings.resolve_path(settings.data_file), settings.timezone)
    original = repository.load().sort_index()
    features, targets, metadata = build_daily_training_data(original)
    if len(features) < 30:
        raise RuntimeError("Không đủ mẫu ngày hợp lệ để chia train/validation/test.")

    n = len(features)
    train_end = int(n * 0.70)
    validation_end = int(n * 0.85)
    if train_end == 0 or validation_end <= train_end or validation_end >= n:
        raise RuntimeError("Không đủ mẫu ngày cho chia train/validation/test 70/15/15.")

    X_train, X_validation, X_test = (
        features.iloc[:train_end].copy(),
        features.iloc[train_end:validation_end].copy(),
        features.iloc[validation_end:].copy(),
    )
    y_train, y_validation, y_test = (
        targets.iloc[:train_end].copy(),
        targets.iloc[train_end:validation_end].copy(),
        targets.iloc[validation_end:].copy(),
    )
    meta_train, meta_validation, meta_test = (
        metadata.iloc[:train_end].copy(),
        metadata.iloc[train_end:validation_end].copy(),
        metadata.iloc[validation_end:].copy(),
    )

    candidates = [
        {"n_estimators": 80, "max_depth": None, "min_samples_split": 2, "min_samples_leaf": 2, "max_features": 1.0},
        {"n_estimators": 100, "max_depth": 18, "min_samples_split": 4, "min_samples_leaf": 2, "max_features": 0.8},
        {"n_estimators": 120, "max_depth": 24, "min_samples_split": 6, "min_samples_leaf": 3, "max_features": 0.8},
        # Hold the other settings fixed to measure stronger leaf regularization
        # on Validation rather than infer an effect from unrelated parameters.
        {"n_estimators": 120, "max_depth": 24, "min_samples_split": 6, "min_samples_leaf": 5, "max_features": 0.8},
        {"n_estimators": 120, "max_depth": 24, "min_samples_split": 6, "min_samples_leaf": 8, "max_features": 0.8},
        {"n_estimators": 120, "max_depth": 24, "min_samples_split": 6, "min_samples_leaf": 12, "max_features": 0.8},
        {"n_estimators": 120, "max_depth": 24, "min_samples_split": 6, "min_samples_leaf": 16, "max_features": 0.8},
    ]
    tuning: list[dict] = []
    fitted_candidates: list[Pipeline] = []
    for index, params in enumerate(candidates, start=1):
        candidate = make_model(params)
        candidate.fit(X_train[list(DAILY_MODEL_FEATURES)], y_train.to_numpy())
        validation_result = evaluate_daily_split(
            candidate,
            X_validation[list(DAILY_MODEL_FEATURES)],
            y_validation,
            meta_validation,
        )
        tuning.append(
            {
                "model_name": f"Random Forest {index}",
                "params": params,
                "validation_24h_metrics": validation_result["model_metrics"],
                "validation_24h_forecast_origins": validation_result["forecast_origins"],
                "validation_24h_test_samples": validation_result["test_samples"],
            }
        )
        fitted_candidates.append(candidate)

    _metric_rank(tuning)
    best_index = min(
        range(len(tuning)),
        key=lambda i: (
            tuning[i]["rank_sum"],
            tuning[i]["validation_24h_metrics"]["mae"],
            tuning[i]["validation_24h_metrics"]["rmse"],
            -tuning[i]["validation_24h_metrics"]["r2"],
        ),
    )
    best_params = candidates[best_index]
    # Freeze the holdout result using a model fit only on Train+Validation.
    X_train_validation = features.iloc[:validation_end].copy()
    y_train_validation = targets.iloc[:validation_end].copy()
    evaluation_model = make_model(best_params)
    evaluation_model.fit(X_train_validation[list(DAILY_MODEL_FEATURES)], y_train_validation.to_numpy())

    # The Test set is scored once before any of its target values are added to
    # the deployment fit. These metrics describe evaluation_model.
    test_result = evaluate_daily_split(
        evaluation_model,
        X_test[list(DAILY_MODEL_FEATURES)],
        y_test,
        meta_test,
    )

    # After the holdout score is frozen, refit the deployment artifact on every
    # eligible labeled day so it can use the latest available training data.
    deployment_model = make_model(best_params)
    deployment_model.fit(features[list(DAILY_MODEL_FEATURES)], targets.to_numpy())

    model_path = settings.resolve_path(settings.model_file)
    evaluation_path = settings.resolve_path(settings.evaluation_file)
    prediction_path = evaluation_path.with_name("evaluation_predictions.csv")
    model_path.parent.mkdir(parents=True, exist_ok=True)
    evaluation_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(deployment_model, model_path)
    prediction_rows = test_result.pop("prediction_rows")
    pd.DataFrame(prediction_rows).to_csv(prediction_path, index=False)

    split_timestamps = {
        "train_forecast_date_start": meta_train.iloc[0]["forecast_date"].isoformat(),
        "train_forecast_date_end": meta_train.iloc[-1]["forecast_date"].isoformat(),
        "validation_forecast_date_start": meta_validation.iloc[0]["forecast_date"].isoformat(),
        "validation_forecast_date_end": meta_validation.iloc[-1]["forecast_date"].isoformat(),
        "test_forecast_date_start": meta_test.iloc[0]["forecast_date"].isoformat(),
        "test_forecast_date_end": meta_test.iloc[-1]["forecast_date"].isoformat(),
    }
    evaluation = {
        "model_name": "Random Forest Regression (direct multi-output 24-hour forecast)",
        "forecast_architecture": "Direct multi-output: một RandomForestRegressor dự đoán đồng thời 24 đầu ra; không đệ quy, không lặp một giá trị duy nhất.",
        "split_policy": "Sắp xếp mẫu theo ngày dự báo tăng dần; chia 70% train / 15% validation / 15% test; không shuffle.",
        "split_rows": {"train": len(X_train), "validation": len(X_validation), "test": len(X_test)},
        "split_timestamps": split_timestamps,
        "selected_params": best_params,
        "selection_policy": "Chọn theo tổng thứ hạng đồng trọng số của MAE thấp, RMSE thấp và R² cao trên 24 đầu ra Validation.",
        "validation_tuning": tuning,
        "trained_through": metadata.iloc[-1]["forecast_date"].isoformat(),
        "test_evaluation_trained_through": meta_validation.iloc[-1]["forecast_date"].isoformat(),
        "test_evaluation_fit_rows": int(validation_end),
        "deployment_fit_rows": int(len(features)),
        "source_data_through": original.index.max().isoformat(),
        "test_period_start": test_result["test_period_start"],
        "test_period_end": test_result["test_period_end"],
        "test_samples": test_result["test_samples"],
        "metrics": test_result["model_metrics"],
        "baseline_metrics": test_result["baseline_metrics"],
        "data_quality": audit_summary(original, metadata, daily_eligibility_audit(original, metadata)),
        "forecast_24h": test_result,
        "test_prediction_preview": prediction_rows[:240],
        "test_predictions": prediction_rows,
        "prediction_file": prediction_path.name,
        "feature_columns": list(DAILY_MODEL_FEATURES),
        "target_columns": list(TARGET_COLUMNS),
        "deployment_fit_policy": "Metrics và Test predictions được đóng băng từ evaluation_model fit trên Train+Validation, trước khi dùng target Test. Sau đó artifact deployment được fit lại trên toàn bộ mẫu ngày hợp lệ (Train+Validation+Test) để tận dụng dữ liệu hiện có. Test chỉ ước lượng hiệu năng cho cấu hình/model evaluation, không đo độc lập artifact deployment sau refit.",
    }
    evaluation_path.write_text(json.dumps(evaluation, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Model artifact saved:", model_path)
    print("Evaluation metadata saved:", evaluation_path)
    print("Test forecast predictions saved:", prediction_path)
    print("Selected parameters:", json.dumps(best_params, ensure_ascii=False))
    print("Validation candidates:")
    for item in tuning:
        print(
            f"  leaf={item['params']['min_samples_leaf']}: "
            f"MAE={item['validation_24h_metrics']['mae']:.4f}, "
            f"RMSE={item['validation_24h_metrics']['rmse']:.4f}, "
            f"R2={item['validation_24h_metrics']['r2']:.4f}, "
            f"rank={item['rank_sum']}"
        )
    print("Test metrics:", json.dumps(test_result["model_metrics"], ensure_ascii=False))
    print("Baseline metrics:", json.dumps(test_result["baseline_metrics"], ensure_ascii=False))


if __name__ == "__main__":
    main()
