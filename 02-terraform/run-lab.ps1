# Runs the full Terraform lifecycle non-interactively and prints each command before its output.
#   .\02-terraform\run-lab.ps1 *> 07-report\evidence\02-terraform-run.txt
$ErrorActionPreference = "Continue"
$env:TF_IN_AUTOMATION = "1"
Set-Location $PSScriptRoot
function Step([string]$label, [scriptblock]$cmd) {
    Write-Output ""
    Write-Output "PS 02-terraform> $label"
    & $cmd 2>&1 | ForEach-Object { "$_" } | Where-Object { $_ -ne "System.Management.Automation.RemoteException" }
}

Step "terraform version"                       { .\tf.ps1 version }
Step "terraform init"                          { .\tf.ps1 init -no-color -input=false }
Step "terraform fmt -check -recursive"         { .\tf.ps1 fmt -check -recursive; "fmt exit code: $LASTEXITCODE" }
Step "terraform validate"                      { .\tf.ps1 validate -no-color }
Step "terraform plan -out tfplan"              { .\tf.ps1 plan -no-color -input=false '-out=tfplan' }
Step "terraform apply tfplan"                  { .\tf.ps1 apply -no-color -input=false tfplan }
Step "terraform output"                        { .\tf.ps1 output -no-color }
Step "docker ps --filter label=managed_by=terraform" { docker ps --filter label=managed_by=terraform --format "table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}" }
Step "load-balancing check: 6 requests, X-Upstream header" {
    Start-Sleep 5
    1..6 | ForEach-Object { $r = Invoke-WebRequest http://localhost:8090/health -UseBasicParsing; "request $_ -> upstream $($r.Headers['X-Upstream']) -> $($r.Content)" }
}
Step "terraform plan -var replicas=5   (scale out)" { .\tf.ps1 plan -no-color -input=false -var replicas=5 }
Step "terraform apply -var replicas=5 -auto-approve" { .\tf.ps1 apply -no-color -input=false -var replicas=5 -auto-approve }
Step "docker ps --filter label=role=app"       { docker ps --filter label=role=app --format "table {{.Names}}\t{{.Status}}" }
Step "terraform plan -var replicas=20   (validation rule test - expected to fail)" { .\tf.ps1 plan -no-color -input=false -var replicas=20 }
Step "terraform state list"                    { .\tf.ps1 state list }
Step "terraform destroy -auto-approve -var replicas=5" { .\tf.ps1 destroy -no-color -input=false -auto-approve -var replicas=5 }
Step "docker ps --filter label=managed_by=terraform (after destroy)" { docker ps --filter label=managed_by=terraform }

