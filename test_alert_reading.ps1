# test_alert_reading.ps1 — Send a reading with HIGH heart rate to trigger an alert.
# Run MULTIPLE TIMES (3+) to trigger the HIGH_HEART_RATE rule (window=3).

$body = @{
    device_id        = "ESP32_001"
    patient_id       = 15
    timestamp        = (Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ")
    uptime_ms        = 950000
    firmware_version = "1.0.0"
    readings         = @{
        temperature_c    = 37.2
        humidity_percent = 60.0
        pulse_raw        = 3500
        heart_rate_bpm   = 118      # Above HIGH_BPM_THRESHOLD (110)
    }
    device_status    = @{
        local_alarm_active = $true
        wifi_rssi          = -58
        battery_percent    = $null
    }
} | ConvertTo-Json -Depth 5

Write-Host "Sending HIGH BPM reading (repeat 3x to trigger alert)..." -ForegroundColor Red
$response = Invoke-RestMethod `
    -Uri "http://localhost:8000/api/iot/readings" `
    -Method POST `
    -ContentType "application/json" `
    -Headers @{ "X-Device-Token" = "change-me-in-production" } `
    -Body $body

Write-Host "Response:" -ForegroundColor Yellow
$response | ConvertTo-Json

if ($response.alert_generated) {
    Write-Host "ALERT GENERATED! Check Django logs." -ForegroundColor Red
}
