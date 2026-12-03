param([Parameter(Mandatory = $true)][string]$TournamentId)
$ErrorActionPreference = "Stop"

$body = @{ email = "user1@gmail.com"; password = "password123" } | ConvertTo-Json
$token = (Invoke-RestMethod -Headers $h -Method Post -Uri http://localhost:8001/auth/login -ContentType "application/json" -Body $body).access_token
$h = @{ Authorization = "Bearer $token" }
$base = "http://localhost:8003/tournaments/$TournamentId"

do {
    $b = Invoke-RestMethod -Method Post -Uri "$base/play-round" -Headers $h
    Write-Host "Round played. Tournament status: $($b.status)"
} while ($b.status -eq "in_progress")

$b.slots | Format-Table bracket, round_number, slot_number, team1_name, team1_score, team2_score, team2_name, winner_name
Write-Host "Champion: $($b.champion_name)"
(Invoke-RestMethod -Headers $h -Uri "$base/standings") | Format-Table place, team_name, matches_played, wins, losses, is_champion