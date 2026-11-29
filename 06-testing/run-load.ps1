# Headless Locust run inside Docker against the monitoring stack's TaskApp.
#   .\06-testing\run-load.ps1 -Users 50 -Duration 60s -Name u50
param(
    [int]$Users = 50,
    [string]$Duration = "60s",
    [string]$Name = "run",
    [string]$Network = "05-monitoring_default",
    [string]$TargetHost = "http://taskapp:5000",
    [string]$Image = "lab3-locust:2.32.4"   # or locustio/locust:2.32.4
)
$here = $PSScriptRoot
New-Item -ItemType Directory -Force "$here\results" | Out-Null
$rate = [Math]::Max(1, [int]($Users / 5))
docker run --rm --network $Network `
    -v "${here}\locust:/mnt/locust:ro" -v "${here}\results:/mnt/results" `
    $Image -f /mnt/locust/locustfile.py --host $TargetHost `
    --headless -u $Users -r $rate -t $Duration --only-summary `
    --csv "/mnt/results/$Name" --html "/mnt/results/$Name-report.html" 2>&1 | ForEach-Object { "$_" }
