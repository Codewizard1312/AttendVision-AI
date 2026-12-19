# Staging deployment script for Google Cloud Run (CPU-first sizing).
# Defaults to -DryRun so NO paid cloud resources are provisioned without explicit approval.
param(
    [Parameter(Mandatory=$true)][string]$ProjectId,
    [string]$Region = "asia-south1",
    [switch]$Execute
)

$ErrorActionPreference = "Stop"
$commands = @(
    "gcloud builds submit --project $ProjectId --tag gcr.io/$ProjectId/attendvision-vision:staging -f infrastructure/docker/vision.Dockerfile .",
    "gcloud run deploy attendvision-vision --project $ProjectId --region $Region --image gcr.io/$ProjectId/attendvision-vision:staging --no-allow-unauthenticated --cpu 1 --memory 1Gi --min-instances 0 --max-instances 3 --set-secrets VISION_INTERNAL_API_KEY=vision-internal-key:latest",
    "gcloud builds submit --project $ProjectId --tag gcr.io/$ProjectId/attendvision-api:staging -f infrastructure/docker/api.Dockerfile .",
    "gcloud run deploy attendvision-api --project $ProjectId --region $Region --image gcr.io/$ProjectId/attendvision-api:staging --allow-unauthenticated --cpu 1 --memory 512Mi --min-instances 0 --max-instances 5 --set-env-vars APP_ENV=staging,ALLOW_DEMO_SEED=false,DEFAULT_TIMEZONE=Asia/Kolkata --set-secrets DATABASE_URL=db-url:latest,JWT_SECRET_KEY=jwt-secret:latest,QR_SIGNING_SECRET=qr-secret:latest,BIOMETRIC_ENCRYPTION_KEY=bio-fernet-key:latest,VISION_INTERNAL_API_KEY=vision-internal-key:latest"
)

if (-not $Execute) {
    Write-Host "DRY RUN (pass -Execute only after explicit stakeholder approval):"
    $commands | ForEach-Object { Write-Host "  $_" }
    exit 0
}

foreach ($cmd in $commands) {
    Write-Host "Running: $cmd"
    Invoke-Expression $cmd
    if ($LASTEXITCODE -ne 0) { throw "Command failed: $cmd" }
}
