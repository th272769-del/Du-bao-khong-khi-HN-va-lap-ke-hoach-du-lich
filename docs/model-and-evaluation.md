# Model and Evaluation

## Forecast definition

The application predicts 24 hourly PM2.5 concentrations (µg/m³), from 00:00 through 23:00 on the next calendar day. Each sample uses a valid 24-hour observed PM2.5 history ending at the last available observation on the preceding day. Features include lag and rolling summaries, weather observed at the forecast origin, and calendar terms.

A single multi-output `RandomForestRegressor` predicts all 24 values directly. This avoids recursive application of one-hour predictions. Weather gaps are imputed inside a scikit-learn pipeline. PM2.5 gaps are never imputed: incomplete history or target days are excluded during training, and live forecasting requires 24 consecutive observed hours.

## Evaluation design

The packaged dataset contains 14,451 rows and 34 columns, from 2024-02-14 through 2026-01-26 07:00 (+07:00). The day builder produced 486 valid examples. Of the candidate forecast days, incomplete target days or histories were excluded; see `backend/artifacts/evaluation.json` for the detailed audit.

Examples are split in time order, without shuffling:

| Split | Valid forecast days |
| --- | ---: |
| Train | 340 |
| Validation | 73 |
| Test | 73 |

Hyperparameters are selected on Validation. The selected Random Forest has 120 trees, maximum depth 24, minimum split size 6, minimum leaf size 8, and `max_features=0.8`. The evaluation model is fit on Train + Validation (413 examples), then scored once on the 73-day Test period, 2025-09-09 through 2025-11-20. That produces 1,752 hourly prediction/observation pairs.

The persistence baseline repeats the last observed PM2.5 value before each forecast day. It is scored on the same Test windows and labels.

## Packaged Test results

| Metric (µg/m³, except R²) | Random Forest | Persistence baseline |
| --- | ---: | ---: |
| MAE | 8.4524 | 8.8746 |
| RMSE | 10.6747 | 11.6897 |
| R² | 0.3099 | 0.1724 |

On this holdout, Random Forest reduces MAE by about 4.8% and RMSE by about 8.7% relative to persistence. R² of 0.3099 indicates substantial variation remains unexplained, and an average absolute error around 8.45 µg/m³ is material. The result is a modest historical improvement over a simple baseline, not evidence of production-grade or future performance.

Metrics aggregate all Test hours. Per-day and per-horizon results are available in the evaluation artifact and in the Model Evaluation screen. The Test evaluation model was fit through 2025-09-08. After Test scoring was frozen, the deployment artifact was refit on all 486 valid examples through 2025-11-20. Therefore, the reported Test metrics estimate the selected modeling procedure on that holdout; they are not an independent evaluation of the refit deployment artifact.

## Current live-data limitation

The CSV ends at 2026-01-26 07:00 (+07:00). The latest continuous PM2.5 run contains 18 of the required 24 hours, so the API correctly declines a next-day live forecast. The saved historical Test dashboard is independent of this incomplete data tail.

The model uses weather observed at the forecast origin as a proxy for the entire next-day forecast. It does not use future weather forecasts. The dataset represents a reference station and should not be interpreted as a citywide or neighborhood-specific measurement. These constraints limit real-world applicability.

The interface's daily air-quality class scores are derived by applying concentration thresholds to the regression outputs and observed daily means; this is not a separately trained classification model. The displayed AQI is a PM2.5-only estimate using EPA 2024 breakpoints, not the official Vietnam AQI.

## Rebuild artifacts

From the repository root:

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m scripts.train_model
Pop-Location
```

This regenerates the deployment model and evaluation artifacts. See `backend/artifacts/evaluation.json` and `evaluation_predictions.csv` for the detailed provenance and predictions.
