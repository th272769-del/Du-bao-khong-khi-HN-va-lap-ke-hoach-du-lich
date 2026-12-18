# Hanoi Air Quality Forecast

A local web demo for exploring historical 24-hour PM2.5 forecasts for Hanoi. It includes a FastAPI backend and a React/Vite frontend.

## Quick start on Windows

Requirements: Python 3.11 or 3.12, Node.js 20.19+ or 22.12+, and PowerShell.

1. Open this folder in VS Code.
2. Press **F5** and choose **Run Hanoi Air (PowerShell)**, or run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run_web.ps1` from a PowerShell terminal.
3. Open [http://127.0.0.1:5177](http://127.0.0.1:5177). The API documentation is at [http://127.0.0.1:8002/docs](http://127.0.0.1:8002/docs).

The launcher creates the Python virtual environment and installs dependencies when needed. It starts the API and Vite with PowerShell and Node directly. See [Windows setup and troubleshooting](docs/windows-setup.md) for manual commands and port behavior.

## What the demo shows

- **Forecast**: saved, historical Test-set predictions, selected by forecast date.
- **Travel planning**: ranks hours using predicted PM2.5 only. Suggestions are exploratory and do not guarantee safe conditions.
- **Model evaluation**: compares the Random Forest with a persistence baseline and shows errors by lead hour.

The default screen is a historical evaluation view. It is not a live air-quality service.

## Model and data at a glance

The model is a multi-output Random Forest regressor that predicts all 24 hourly PM2.5 values for the next calendar day. It uses a valid, continuous 24-hour PM2.5 history and weather observed at the forecast origin. Training data is split chronologically; missing PM2.5 is never filled. Details and limitations are in [Model and evaluation](docs/model-and-evaluation.md).

The packaged CSV ends at **2026-01-26 07:00 (+07:00)**, with only **18 of the latest 24 consecutive PM2.5 hours** available. The live forecast endpoint therefore refuses a next-day forecast until fresh, continuous observations are supplied. The bundled Test-set dashboard remains available because its historical predictions are stored separately.

## Project layout

- `backend/` — FastAPI application, training code, data and model/evaluation artifacts.
- `frontend/` — React, TypeScript and Vite application.
- `docs/` — setup, methodology, evaluation and development notes.
- `run_web.ps1` — PowerShell demo launcher.

## Further reading

- [Windows setup and troubleshooting](docs/windows-setup.md)
- [Model and evaluation](docs/model-and-evaluation.md)
- [Development notes](docs/development-notes.md)

