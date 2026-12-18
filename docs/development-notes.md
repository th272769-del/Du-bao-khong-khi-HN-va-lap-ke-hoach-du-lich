# Development Notes

## Product behavior

The interface has three views: historical forecast results, travel planning, and model evaluation. The default view uses saved Test predictions so users can explore the model even when the latest live data window is incomplete.

Travel planning ranks hours and time windows using predicted PM2.5 values only. It does not use the target day's actual PM2.5 to choose recommendations. These rankings are exploratory and should not be presented as safety guarantees.

## Data and API safeguards

- PM2.5 is not forward-filled, back-filled, or interpolated.
- A live forecast requires exactly 24 consecutive observed hourly PM2.5 values and returns an error when the window is incomplete.
- The Test set is chronological; tuning is performed on Validation, and Test metrics are captured before fitting the deployment artifact on all valid examples.
- AQI values are PM2.5-only estimates based on EPA 2024 breakpoints. They are not official Vietnam AQI values.

## Artifact files

- `backend/artifacts/random_forest.joblib` — deployment pipeline fit on all 486 valid daily examples.
- `backend/artifacts/evaluation.json` — split information, tuning, aggregate and per-horizon/per-day metrics, quality audit, and Test predictions.
- `backend/artifacts/evaluation_predictions.csv` — one row per Test forecast hour.

See [Model and Evaluation](model-and-evaluation.md) for methodology, packaged metrics, and limitations.
