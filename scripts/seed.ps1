$ErrorActionPreference = "Stop"
$auth = "http://localhost:8001"

# Код организатора читаем из .env
$code = (Get-Content .env | Where-Object { $_ -match "^ORGANIZER_INVITE_CODE=" }) -replace "^ORGANIZER_INVITE_CODE=", ""

function Ensure-User($email, $organizerCode) {
    $b = @{ email = $email; password = "password123" }
    if ($organizerCode) { $b.organizer_code = $organizerCode }
    try {
        Invoke-RestMethod -Method Post -Uri "$auth/auth/register" -ContentType "application/json" -Body ($b | ConvertTo-Json) | Out-Null
        Write-Host "Created user: $email"
    } catch {
        Write-Host "User exists: $email"
    }
}

Ensure-User "user1@gmail.com" $null
Ensure-User "player@gmail.com" $code

& powershell -ExecutionPolicy Bypass -File scripts\create_teams.ps1 -Count 8
& powershell -ExecutionPolicy Bypass -File scripts\demo_tournament.ps1 -Teams 8 -Format double

Write-Host ""
Write-Host "Done. Open http://localhost:3000 and log in as user1@gmail.com / password123"