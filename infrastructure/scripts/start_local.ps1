# Starts AttendVision AI locally (Vision :8001, Core API :8000, Web :3000) in lightweight dev mode.
# Requires local .env (created automatically with fresh random dev secrets if missing).
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $root

if (-not (Test-Path ".env")) {
    Write-Host "Creating local .env with fresh random dev secrets..."
    $py = Join-Path $root ".venv\Scripts\python.exe"
    $jwt = & $py -c "import secrets; print(secrets.token_urlsafe(48))"
    $qr  = & $py -c "import secrets; print(secrets.token_urlsafe(48))"
    $vis = & $py -c "import secrets; print(secrets.token_urlsafe(32))"
    $fer = & $py -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    $envText = @"
APP_ENV=development
APP_NAME=AttendVision AI
APP_VERSION=0.1.0
LIGHTWEIGHT_MODE=true
DEFAULT_TIMEZONE=Asia/Kolkata
LOG_LEVEL=INFO
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
JWT_SECRET_KEY=$jwt
QR_SIGNING_SECRET=$qr
BIOMETRIC_ENCRYPTION_KEY=$fer
DATABASE_URL=sqlite+aiosqlite:///./attendvision_dev.db
SYNC_DATABASE_URL=sqlite:///./attendvision_dev.db
VISION_SERVICE_URL=http://127.0.0.1:8001
VISION_INTERNAL_API_KEY=$vis
VISION_MODELS_DIR=$root\servicesision\models
ALLOW_DEMO_SEED=true
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
"@
    [System.IO.File]::WriteAllText((Join-Path $root ".env"), $envText, [System.Text.UTF8Encoding]::new($false))
    Write-Host ".env created (gitignored)."
}

# Seed synthetic local demo DB if not present
if (-not (Test-Path "attendvision_dev.db")) {
    Write-Host "Seeding synthetic local demo data..."
    $env:APP_ENV = "development"
    $env:ALLOW_DEMO_SEED = "true"
    $env:DATABASE_URL = "sqlite+aiosqlite:///./attendvision_dev.db"
    & ".venv\Scripts\python.exe" "database/seeds/seed_demo.py"
}

Write-Host "Launching Vision Service (:8001), Core API (:8000), and Web Portal (:3000)..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root'; & '.venv\Scripts\uvicorn.exe' app.main:app --app-dir services/vision --host 127.0.0.1 --port 8001"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root'; & '.venv\Scripts\uvicorn.exe' app.main:app --app-dir services/api --host 127.0.0.1 --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\apps\web'; npm.cmd run dev"
Write-Host "Started! Open http://localhost:3000 in your browser."
