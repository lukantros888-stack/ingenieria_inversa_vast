param(
    [ValidateSet("unificado", "dev")]
    [string]$Modo = "unificado",
    [switch]$ResetDb,
    [switch]$Rebuild,
    [switch]$NoBrowser,
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "   ComputeGrid — Lanzador Local ($Modo)" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$VenvPython = Join-Path $RootDir "backend\.venv\Scripts\python.exe"
$VenvPip    = Join-Path $RootDir "backend\.venv\Scripts\pip.exe"
$DbFile     = Join-Path $RootDir "backend\computegrid.db"
$DistIndex  = Join-Path $RootDir "frontend\dist\index.html"
$NodeMods   = Join-Path $RootDir "frontend\node_modules"

# 1. Verificar entorno virtual Python
if (-not (Test-Path $VenvPython)) {
    Write-Host "[1/4] Creando entorno virtual Python en backend\.venv..." -ForegroundColor Yellow
    python -m venv "backend\.venv"
    & $VenvPip install -r "backend\requirements.txt"
} else {
    Write-Host "[1/4] Entorno Python detectado (backend\.venv)." -ForegroundColor Green
}

# 2. Verificar / Poblar Base de Datos SQLite
if ($ResetDb -or (-not (Test-Path $DbFile))) {
    Write-Host "[2/4] Inicializando base de datos SQLite (15 ofertas + 4 plantillas)..." -ForegroundColor Yellow
    & $VenvPython "backend\seed.py" --reset
} else {
    Write-Host "[2/4] Base de datos SQLite lista (backend\computegrid.db)." -ForegroundColor Green
}

# 3. Verificar dependencias de Frontend
if (-not (Test-Path $NodeMods)) {
    Write-Host "[3/4] Instalando paquetes npm en frontend/..." -ForegroundColor Yellow
    Push-Location "frontend"
    try { npm install } finally { Pop-Location }
} else {
    Write-Host "[3/4] Dependencias npm detectadas (frontend\node_modules)." -ForegroundColor Green
}

# 4. Iniciar según el modo elegido
if ($Modo -eq "unificado") {
    if ($Rebuild -or (-not (Test-Path $DistIndex))) {
        Write-Host "[4/4] Compilando frontend de producción (frontend\dist)..." -ForegroundColor Yellow
        Push-Location "frontend"
        try { npm run build } finally { Pop-Location }
    } else {
        Write-Host "[4/4] Build estático detectado (frontend\dist). Usa -Rebuild si editaste el frontend." -ForegroundColor Green
    }

    $Url = "http://127.0.0.1:$Port"
    Write-Host ""
    Write-Host "-> App Web + API corriendo en un único puerto: $Url" -ForegroundColor Cyan
    Write-Host "-> Documentación Swagger:                      $Url/docs" -ForegroundColor DarkCyan
    Write-Host "-> Usuario Demo: demo@computegrid.edu / demo1234" -ForegroundColor Gray
    Write-Host "-> Presioná Ctrl+C para detener el servidor." -ForegroundColor Gray
    Write-Host ""

    if (-not $NoBrowser) {
        Start-Job -ScriptBlock {
            param($targetUrl)
            Start-Sleep -Seconds 2
            Start-Process $targetUrl
        } -ArgumentList $Url | Out-Null
    }

    & $VenvPython -m uvicorn backend.main:app --host 127.0.0.1 --port $Port
} else {
    Write-Host "[4/4] Abriendo Backend (:8000) y Frontend Vite HMR (:5173) en dos ventanas..." -ForegroundColor Yellow
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RootDir'; & '$VenvPython' -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$RootDir\frontend'; npm run dev"

    if (-not $NoBrowser) {
        Start-Sleep -Seconds 3
        Start-Process "http://localhost:5173"
    }
    Write-Host "Listo. Ambos servidores de desarrollo se abrieron en sus propias ventanas." -ForegroundColor Green
}
