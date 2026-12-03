param([int]$Teams = 4, [int]$BestOf = 3, [string]$Format = "single")
$ErrorActionPreference = "Stop"

$auth = "http://localhost:8001"
$body = @{ email = "user1@gmail.com"; password = "password123" } | ConvertTo-Json
$h = @{ Authorization = "Bearer $((Invoke-RestMethod -Method Post -Uri "$auth/auth/login" -ContentType "application/json" -Body $body).access_token)" }
$me = Invoke-RestMethod -Uri "$auth/auth/me" -Headers $h

$tb = @{ name = "Cup $(Get-Random -Maximum 9999)"; team_count = $Teams; best_of = $BestOf; format = $Format } | ConvertTo-Json
$t = Invoke-RestMethod -Method Post -Uri http://localhost:8003/tournaments -Headers $h -ContentType "application/json" -Body $tb
Write-Host "Tournament: $($t.name) ($($t.id)), format: $($t.format)"

$ready = @((Invoke-RestMethod -Uri "http://localhost:8002/teams?owner_id=$($me.id)&mode=simulation" -Headers $h) | Where-Object { $_.members.Count -eq 6 } | Select-Object -First $Teams)
if ($ready.Count -lt $Teams) { throw "Need $Teams full teams, found $($ready.Count). Run scripts\create_teams.ps1 -Count $Teams" }

foreach ($team in $ready) {
    $reg = @{ team_id = $team.id } | ConvertTo-Json
    Invoke-RestMethod -Method Post -Uri "http://localhost:8003/tournaments/$($t.id)/teams" -Headers $h -ContentType "application/json" -Body $reg | Out-Null
    Write-Host "Registered: $($team.name)"
}

Invoke-RestMethod -Method Post -Uri "http://localhost:8003/tournaments/$($t.id)/start" -Headers $h | Out-Null
$b = Invoke-RestMethod -Uri "http://localhost:8003/tournaments/$($t.id)/bracket" -Headers $h
$b.slots | Format-Table bracket, round_number, slot_number, team1_name, team2_name