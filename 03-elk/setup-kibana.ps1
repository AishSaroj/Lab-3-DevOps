# Creates Kibana data views for the two log indices via the Kibana REST API.
$kb = "http://localhost:5601"
$headers = @{ "kbn-xsrf" = "true"; "Content-Type" = "application/json" }

Write-Host "Waiting for Kibana..."
do {
    Start-Sleep 5
    try { $status = (Invoke-RestMethod "$kb/api/status").status.overall.level } catch { $status = "down" }
} until ($status -eq "available")

$views = @(
    @{ id = "taskapp-app";   title = "taskapp-app-*";          name = "TaskApp application logs" },
    @{ id = "taskapp-nginx"; title = "taskapp-nginx_access-*"; name = "TaskApp nginx access logs" }
)
foreach ($v in $views) {
    $body = @{ data_view = @{ id = $v.id; title = $v.title; name = $v.name; timeFieldName = "@timestamp" }; override = $true } | ConvertTo-Json -Depth 5
    Invoke-RestMethod "$kb/api/data_views/data_view" -Method Post -Headers $headers -Body $body | Out-Null
    Write-Host "Created data view $($v.name)"
}
Write-Host "Indices:"; (Invoke-WebRequest "http://localhost:9200/_cat/indices/taskapp-*?v" -UseBasicParsing).Content
Write-Host "Open $kb/app/discover"
