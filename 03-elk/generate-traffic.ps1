# Sends a mix of requests through nginx so both log streams get data (incl. 4xx/5xx).
param([string]$BaseUrl = "http://localhost:8085", [int]$Count = 300)

$ok = 0; $err = 0
for ($i = 1; $i -le $Count; $i++) {
    $r = Get-Random -Maximum 10
    try {
        switch ($r) {
            { $_ -lt 4 } { Invoke-WebRequest "$BaseUrl/api/items" -UseBasicParsing | Out-Null }
            { $_ -in 4,5 } { Invoke-WebRequest "$BaseUrl/api/items" -Method Post -ContentType 'application/json' -Body (@{name="task $i"} | ConvertTo-Json) -UseBasicParsing | Out-Null }
            6 { Invoke-WebRequest "$BaseUrl/api/items" -Method Post -ContentType 'application/json' -Body '{"name":""}' -UseBasicParsing | Out-Null }  # 400
            7 { Invoke-WebRequest "$BaseUrl/does-not-exist" -UseBasicParsing | Out-Null }                                                          # 404
            8 { Invoke-WebRequest "$BaseUrl/api/flags/dark_mode" -Method Put -UseBasicParsing | Out-Null }                                          # 401
            default { Invoke-WebRequest "$BaseUrl/" -UseBasicParsing | Out-Null }
        }
        $ok++
    } catch { $err++ }
}
"Sent $Count requests: $ok succeeded, $err returned 4xx/5xx"
