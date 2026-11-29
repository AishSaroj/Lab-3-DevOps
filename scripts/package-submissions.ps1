# Builds one ZIP per experiment (the portal accepts 1 file per task, max 25 MB).
$repo = (Resolve-Path "$PSScriptRoot\..").Path
$out = Join-Path $repo "submissions"
New-Item -ItemType Directory -Force $out | Out-Null

$tasks = [ordered]@{
    "1-ansible"       = @("01-ansible", "app")
    "2-terraform"     = @("02-terraform")
    "3-elk-logging"   = @("03-elk")
    "4-devsecops"     = @("04-devsecops", ".github", "app\Dockerfile", "app\requirements.txt")
    "5-monitoring"    = @("05-monitoring", "app\app.py")
    "6-flags-testing" = @("06-testing", "app\flags.json")
    "7-report"        = @("07-report", "README.md")
}
$exclude = '\\(\.terraform|__pycache__|\.pytest_cache|node_modules)\\|\.tfstate'

foreach ($name in $tasks.Keys) {
    $stage = Join-Path $env:TEMP "lab3-pkg\$name"
    Remove-Item -Recurse -Force $stage -ErrorAction SilentlyContinue
    foreach ($rel in $tasks[$name]) {
        $src = Join-Path $repo $rel
        Get-ChildItem $src -Recurse -File -Force -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch $exclude } | ForEach-Object {
            $dest = Join-Path $stage ($_.FullName.Substring($repo.Length + 1))
            New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
            Copy-Item $_.FullName $dest
        }
        if ((Get-Item $src).PSIsContainer -eq $false) {
            $dest = Join-Path $stage $rel
            New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
            Copy-Item $src $dest
        }
    }
    $zip = Join-Path $out "$name.zip"
    Remove-Item $zip -ErrorAction SilentlyContinue
    Compress-Archive -Path "$stage\*" -DestinationPath $zip
    "{0,-20} {1,8:N1} KB" -f "$name.zip", ((Get-Item $zip).Length / 1KB)
}
Write-Host "ZIPs written to $out"
