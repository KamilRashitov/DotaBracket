param([int]$Teams = 4, [int]$BestOf = 3, [string]$Format = "single")
$ErrorActionPreference = "Stop"

$auth = "http://localhost:8001"

function Get-Token($email) {
    $body = @{ email = $email; password = "password123" } | ConvertTo-Json
    (Invoke-RestMethod -Method Post -Uri "$auth/auth/login" -ContentType "application/json" -Body $body).access_token
}

$org = @{ Authorization = "Bearer $(Get-Token 'player@gmail.com')" }  # organizer

$body = @{
    name       = "Real Cup $(Get-Random -Maximum 9999)"
    team_count = $Teams
    best_of    = $BestOf
    mode       = "real"
    format     = $Format
} | ConvertTo-Json
$t = Invoke-RestMethod -Method Post -Uri http://localhost:8003/tournaments -Headers $org -ContentType "application/json" -Body $body
Write-Host "Tournament: $($t.name) ($($t.id)), format: $($t.format)"

for ($i = 1; $i -le $Teams; $i++) {
    $h = @{ Authorization = "Bearer $(Get-Token "rt${i}cap@gmail.com")" }
    $me = Invoke-RestMethod -Uri "$auth/auth/me" -Headers $h
    $team = @((Invoke-RestMethod -Uri "http://localhost:8002/teams?owner_id=$($me.id)&mode=real" -Headers $h))[0]
    $reg = @{ team_id = $team.id } | ConvertTo-Json
    Invoke-RestMethod -Method Post -Uri "http://localhost:8003/tournaments/$($t.id)/teams" -Headers $h -ContentType "application/json" -Body $reg | Out-Null
    Write-Host "Registered: $($team.name)"
}

Invoke-RestMethod -Method Post -Uri "http://localhost:8003/tournaments/$($t.id)/start" -Headers $org | Out-Null
Write-Host "Started. Open the tournament in the browser as player@gmail.com (Реальные игроки -> Турниры)."