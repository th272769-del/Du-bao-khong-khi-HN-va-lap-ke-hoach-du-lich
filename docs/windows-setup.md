# Windows Setup and Troubleshooting

## Requirements

- Python 3.11 or 3.12
- Node.js 20.19+ or 22.12+
- PowerShell (Windows PowerShell 5.1 or PowerShell 7)

## Start the demo

From the repository root in PowerShell:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\run_web.ps1
```

Or use **Run and Debug → Run Hanoi Air (PowerShell)** in VS Code. The launcher creates `backend/.venv` and installs Python requirements if needed. It installs frontend packages with Node and the npm CLI when `frontend/node_modules` is missing. It starts the backend and Vite in hidden processes and opens the demo URL.

Default addresses:

- Frontend: <http://127.0.0.1:5177>
- Backend API: <http://127.0.0.1:8002>
- API documentation: <http://127.0.0.1:8002/docs>

If a default port is already serving this project's app, the launcher reuses it. If another process holds the port, it selects a free port and configures Vite to proxy to the selected backend port. The chosen frontend URL is printed in the PowerShell terminal.

Logs are written to `%TEMP%\hanoi-air-backend-out.log`, `%TEMP%\hanoi-air-backend-error.log`, `%TEMP%\hanoi-air-frontend-out.log`, and `%TEMP%\hanoi-air-frontend-error.log`.

## Manual start

Backend:

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8002
Pop-Location
```

Frontend, from `frontend`:

```powershell
$env:HANOI_BACKEND_PORT = '8002'
node .\node_modules\vite\bin\vite.js --config vite.demo.config.ts --host 127.0.0.1 --port 5177
```

## Troubleshooting

- **A port is busy:** stop the old app from the terminal where it was started, or let `run_web.ps1` choose another port. Avoid terminating an unknown process by PID.
- **Dependencies fail to install:** check Python/Node installation and network access, then rerun `run_web.ps1`. For a manual Python setup, run `py -3.12 -m venv backend/.venv`, followed by `backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt`.
- **Live forecast is unavailable:** the included dataset ends at 2026-01-26 07:00 (+07:00) and has only 18 consecutive PM2.5 observations in its latest 24 hours. Add valid hourly observations before expecting a live next-day forecast. The application intentionally does not invent missing PM2.5 values.
- **Historical dashboard works while live forecast does not:** this is expected. Historical evaluation uses saved Test predictions; live forecast needs a complete, current 24-hour observation window.



