# Runs the same security checks as the CI pipeline, locally. Reports go to 04-devsecops\reports\
#   .\04-devsecops\run-local-scans.ps1            (from repo root)
$ErrorActionPreference = "Continue"
$repo = (Resolve-Path "$PSScriptRoot\..").Path
$out = Join-Path $PSScriptRoot "reports"
New-Item -ItemType Directory -Force $out | Out-Null
$py = if (Test-Path "$repo\.venv\Scripts\python.exe") { "$repo\.venv\Scripts\python.exe" } else { "python" }
$trivy = "aquasec/trivy:0.58.1"
$gitleaks = "ghcr.io/gitleaks/gitleaks:v8.21.2"

function Section($t) { Write-Host "`n==================== $t ====================" -ForegroundColor Cyan }

& $py -m pip install -q bandit==1.8.0 pip-audit==2.7.3

Section "1. SAST - bandit on application code"
& $py -m bandit -r "$repo\app" -x "$repo\app\tests" -f txt -o "$out\bandit-app.txt"
Get-Content "$out\bandit-app.txt" | Select-Object -Last 20

Section "1b. SAST - bandit on intentionally vulnerable demo"
& $py -m bandit -r "$PSScriptRoot\demo-vulnerable" -f txt -o "$out\bandit-demo.txt"
Get-Content "$out\bandit-demo.txt" | Select-String "Issue:|Severity:" | Select-Object -First 30

Section "2. SCA - pip-audit on application requirements"
& $py -m pip_audit -r "$repo\app\requirements.txt" --desc 2>&1 | Tee-Object "$out\pip-audit-app.txt"

Section "2b. SCA - pip-audit on vulnerable demo requirements"
& $py -m pip_audit -r "$PSScriptRoot\demo-vulnerable\requirements.txt" --no-deps --disable-pip 2>&1 | Tee-Object "$out\pip-audit-demo.txt"

if (Get-Command docker -ErrorAction SilentlyContinue) {
    Section "3. Secret scan - gitleaks"
    docker run --rm -v "${repo}:/repo" $gitleaks detect --source /repo --redact --no-git -v 2>&1 | Tee-Object "$out\gitleaks.txt"

    Section "4. IaC / Dockerfile misconfiguration - trivy config"
    docker run --rm -v "${repo}:/src" $trivy config /src --severity MEDIUM,HIGH,CRITICAL 2>&1 | Tee-Object "$out\trivy-config.txt"

    Section "5. Container image scan - trivy image"
    docker build -q -t taskapp:scan "$repo\app" | Out-Null
    docker run --rm -v //var/run/docker.sock:/var/run/docker.sock $trivy image --severity HIGH,CRITICAL taskapp:scan 2>&1 | Tee-Object "$out\trivy-image.txt"

    Section "6. SBOM - CycloneDX"
    docker run --rm -v //var/run/docker.sock:/var/run/docker.sock -v "${out}:/out" $trivy image --format cyclonedx --output /out/sbom.cdx.json taskapp:scan
} else {
    Write-Warning "Docker not available - skipping gitleaks/trivy steps"
}
Write-Host "`nReports saved in $out" -ForegroundColor Green
