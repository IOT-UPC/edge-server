# test_backend_sync.ps1 — Simulate what the Edge Server sends to the Central Backend.
# Useful to test the Spring Boot endpoints independently.

$backendBase = "http://localhost:8080"
$serviceToken = "replace-with-service-token"

# ─── POST Alert ───────────────────────────────────────────────────────────────
$alertBody = @{
    edge_event_id = "edge-alert-test-001"
    device_id     = "ESP32_001"
    patient_id    = 15
    type          = "HIGH_HEART_RATE"
    severity      = "high"
    message       = "Frecuencia cardiaca elevada durante 3 lecturas consecutivas (simulado)"
    detected_at   = (Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ")
    metrics       = @{
        heart_rate_bpm  = 118
        temperature_c   = 36.8
        humidity_percent = 62.0
    }
} | ConvertTo-Json -Depth 5

Write-Host "Sending alert to Central Backend..." -ForegroundColor Cyan
try {
    $alertResponse = Invoke-RestMethod `
        -Uri "$backendBase/api/iot/alerts" `
        -Method POST `
        -ContentType "application/json" `
        -Headers @{ "Authorization" = "Bearer $serviceToken" } `
        -Body $alertBody
    Write-Host "Alert stored. ID: $($alertResponse.alert_id)" -ForegroundColor Green
} catch {
    Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
}

# ─── POST Daily Summary ───────────────────────────────────────────────────────
$summaryBody = @{
    edge_summary_id = "edge-summary-$(Get-Date -Format 'yyyy-MM-dd')-15"
    patient_id      = 15
    date            = (Get-Date -Format "yyyy-MM-dd")
    risk_level      = "watch"
    summary_text    = "Se detectaron alertas de frecuencia cardiaca elevada durante el día (simulado)."
    metrics         = @{
        total_readings       = 150
        valid_readings       = 148
        avg_heart_rate       = 85
        max_heart_rate       = 118
        avg_temperature_c    = 36.6
        alert_count          = 3
        disconnected_minutes = 5
    }
} | ConvertTo-Json -Depth 5

Write-Host "Sending daily summary to Central Backend..." -ForegroundColor Cyan
try {
    $summaryResponse = Invoke-RestMethod `
        -Uri "$backendBase/api/iot/daily-summary" `
        -Method POST `
        -ContentType "application/json" `
        -Headers @{ "Authorization" = "Bearer $serviceToken" } `
        -Body $summaryBody
    Write-Host "Summary stored. ID: $($summaryResponse.daily_summary_id)" -ForegroundColor Green
} catch {
    Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
}

Write-Host ""
Write-Host "Dashboard test: GET $backendBase/api/patient/15/dashboard" -ForegroundColor Cyan
