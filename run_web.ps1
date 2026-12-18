$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root 'backend'
$FrontendDir = Join-Path $Root 'frontend'
$PythonExe = Join-Path $BackendDir '.venv\Scripts\python.exe'
$BackendOutLog = Join-Path $env:TEMP 'hanoi-air-backend-out.log'
$BackendErrLog = Join-Path $env:TEMP 'hanoi-air-backend-error.log'
$FrontendOutLog = Join-Path $env:TEMP 'hanoi-air-frontend-out.log'
$FrontendErrLog = Join-Path $env:TEMP 'hanoi-air-frontend-error.log'

function Test-ListeningPort([int]$Port) {
    $client = [System.Net.Sockets.TcpClient]::new()
    try {
        $pending = $client.BeginConnect('127.0.0.1', $Port, $null, $null)
        if (-not $pending.AsyncWaitHandle.WaitOne(250)) { return $false }
        $client.EndConnect($pending)
        return $true
    } catch { return $false }
    finally { $client.Dispose() }
}

function Test-Backend([int]$Port) {
    try { return (Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/v1/health" -TimeoutSec 2).status -eq 'ok' }
    catch { return $false }
}

function Test-Frontend([int]$Port, [int]$BackendPort) {
    try {
        $page = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/" -UseBasicParsing -TimeoutSec 2
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/v1/health" -TimeoutSec 2
        return $page.StatusCode -eq 200 -and $health.status -eq 'ok'
    }
    catch { return $false }
}

function Select-Port([int]$Preferred, [scriptblock]$HealthCheck) {
    if (& $HealthCheck $Preferred) { return $Preferred }
    if (-not (Test-ListeningPort $Preferred)) { return $Preferred }
    for ($port = $Preferred + 1; $port -le $Preferred + 30; $port++) {
        if (-not (Test-ListeningPort $port)) { return $port }
    }
    throw "No free port found near $Preferred. Close an unused local service and try again."
}

if (-not (Test-Path $PythonExe)) {
    $PythonLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
    if (-not $PythonLauncher) { throw 'Python 3.11 or 3.12 is required. Install Python and run this script again.' }
    Write-Host 'Creating backend virtual environment...'
    & $PythonLauncher.Source -3.12 -m venv (Join-Path $BackendDir '.venv')
    if ($LASTEXITCODE -ne 0) { throw 'Could not create backend/.venv.' }
    $PythonExe = Join-Path $BackendDir '.venv\Scripts\python.exe'
}

& $PythonExe -c 'import fastapi, uvicorn, pandas, sklearn, joblib, pydantic_settings' 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Installing backend dependencies...'
    & $PythonExe -m pip install -r (Join-Path $BackendDir 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Backend dependency installation failed.' }
}

$Node = Get-Command node.exe -ErrorAction SilentlyContinue
if (-not $Node) { throw 'Node.js is required. Install Node.js 20.19+ or 22.12+ and run this script again.' }
$NpmCli = Join-Path (Split-Path $Node.Source) 'node_modules\npm\bin\npm-cli.js'
if (-not (Test-Path (Join-Path $FrontendDir 'node_modules\vite\bin\vite.js'))) {
    if (-not (Test-Path $NpmCli)) { throw "npm CLI was not found at $NpmCli." }
    Write-Host 'Installing frontend dependencies...'
    & $Node.Source $NpmCli ci --prefix $FrontendDir
    if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
}

$BackendPort = Select-Port 8002 { param($port) Test-Backend $port }
if (-not (Test-Backend $BackendPort)) {
    Write-Host "Starting backend on port $BackendPort..."
    Start-Process -FilePath $PythonExe -ArgumentList @('-m','uvicorn','app.main:app','--reload','--host','127.0.0.1','--port',"$BackendPort") -WorkingDirectory $BackendDir -WindowStyle Hidden -RedirectStandardOutput $BackendOutLog -RedirectStandardError $BackendErrLog | Out-Null
}

$ready = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    if (Test-Backend $BackendPort) { $ready = $true; break }
    Start-Sleep -Seconds 1
}
if (-not $ready) { throw "Backend did not become healthy. Check $BackendErrLog." }

$FrontendPort = Select-Port 5177 { param($port) Test-Frontend $port $BackendPort }
if (-not (Test-Frontend $FrontendPort $BackendPort)) {
    $env:HANOI_BACKEND_PORT = "$BackendPort"
    $env:HANOI_FRONTEND_PORT = "$FrontendPort"
    $ViteCli = Join-Path $FrontendDir 'node_modules\vite\bin\vite.js'
    $ViteCliArgument = '"' + $ViteCli + '"'
    Write-Host "Starting frontend on port $FrontendPort..."
    Start-Process -FilePath $Node.Source -ArgumentList @($ViteCliArgument,'--config','vite.demo.config.ts','--host','127.0.0.1','--port',"$FrontendPort",'--strictPort') -WorkingDirectory $FrontendDir -WindowStyle Hidden -RedirectStandardOutput $FrontendOutLog -RedirectStandardError $FrontendErrLog | Out-Null
}

$ready = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    if (Test-Frontend $FrontendPort $BackendPort) { $ready = $true; break }
    Start-Sleep -Seconds 1
}
if (-not $ready) { throw "Frontend did not become available. Check $FrontendErrLog." }

$Url = "http://127.0.0.1:$FrontendPort/"
Write-Host "Hanoi Air demo: $Url"
Write-Host "API docs: http://127.0.0.1:$BackendPort/docs"
Start-Process $Url
