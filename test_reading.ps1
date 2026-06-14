# test_reading.ps1 — Send a simulated ESP32 reading to the local Edge Server
# Run from the edge_server directory while the server is running.

$body = @{
    device_id        = "ESP32_001"
    patient_id       = 15
    timestamp        = (Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ")
    uptime_ms        = 900000
    firmware_version = "1.0.0"
    readings         = @{
        temperature_c    = 36.8
        humidity_percent = 62.0
        pulse_raw        = 1900
        heart_rate_bpm   = 88
    }
    device_status    = @{
        local_alarm_active = $false
        wifi_rssi          = -55
        battery_percent    = $null
    }
} | ConvertTo-Json -Depth 5

Write-Host "Sending normal reading..." -ForegroundColor Cyan
$response = Invoke-RestMethod `
    -Uri "http://localhost:8000/api/iot/readings" `
    -Method POST `
    -ContentType "application/json" `
    -Headers @{ "X-Device-Token" = "change-me-in-production" } `
    -Body $body

Write-Host "Response:" -ForegroundColor Green
$response | ConvertTo-Json
