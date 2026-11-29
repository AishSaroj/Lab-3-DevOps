# Runs Terraform. Uses a local terraform.exe if installed, otherwise the official
# hashicorp/terraform container (with the Docker socket mounted).
#   .\tf.ps1 init | .\tf.ps1 plan | .\tf.ps1 apply -auto-approve | .\tf.ps1 destroy
param([Parameter(ValueFromRemainingArguments = $true)] [string[]] $TfArgs)

$repo = (Resolve-Path "$PSScriptRoot\..").Path
if (Get-Command terraform -ErrorAction SilentlyContinue) {
    Push-Location $PSScriptRoot
    try { terraform @TfArgs } finally { Pop-Location }
} else {
    $tty = if ([Environment]::UserInteractive -and -not [Console]::IsInputRedirected) { "-it" } else { "-i" }
    docker run --rm $tty `
        -v "${repo}:/workspace" -w /workspace/02-terraform `
        -v //var/run/docker.sock:/var/run/docker.sock `
        -e TF_VAR_docker_host=unix:///var/run/docker.sock `
        hashicorp/terraform:1.9 @TfArgs
}
