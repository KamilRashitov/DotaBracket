param([int]$Teams = 4, [int]$BestOf = 3)
$ErrorActionPreference = "Stop"

$auth = "http://localhost:8001"

function Get-Token($email) {
    $body = @{ email = $email; password = "password123" } | ConvertTo-Json
    (Invoke-RestMethod -Method Post -Uri "$auth/auth/login" -ContentType "application/json" -Body $body).access_token
}

$org = @{ Authorization = "Bearer $(Get-Token 'player@gmail.com')" }   # organizer

$body = @{ name = "Cup $(Get-Random -Maximum 9999)"; team_count = $Teams; best_of = $BestOf } | ConvertTo-Json
$t = Invoke-RestMethod -Method Post -Uri http://localhost:8003/tournaments -Headers $org -ContentType "application/json" -Body $body
Write-Host "Tournament: $($t.name) ($($t.id))"

# Владельцы команд: user1, затем bot1, bot2, ... (у каждого одна команда на турнир)
$owners = @("user1@gmail.com") + (1..($Teams) | ForEach-Object { "bot$_@gmail.com" })
$registered = 0

foreach ($email in $owners) {
    if ($registered -ge $Teams) { break }
    try {
        $h = @{ Authorization = "Bearer $(Get-Token $email)" }
    } catch { continue }  # такого пользователя нет

    $me = Invoke-RestMethod -Uri "$auth/auth/me" -Headers $h
    $team = @((Invoke-RestMethod -Uri "http://localhost:8002/teams?owner_id=$($me.id)") | Where-Object { $_.members.Count -eq 6 }) | Select-Object -First 1
    if (-not $team) { continue }

    $reg = @{ team_id = $team.id } | ConvertTo-Json
    Invoke-RestMethod -Method Post -Uri "http://localhost:8003/tournaments/$($t.id)/teams" -Headers $h -ContentType "application/json" -Body $reg | Out-Null
    $registered++
    Write-Host "Registered: $($team.name) ($email)"
}

if ($registered -lt $Teams) {
    throw "Registered only $registered of $Teams. Run: scripts\create_teams.ps1 -Count $Teams"
}

Invoke-RestMethod -Method Post -Uri "http://localhost:8003/tournaments/$($t.id)/start" -Headers $org | Out-Null
$b = Invoke-RestMethod -Uri "http://localhost:8003/tournaments/$($t.id)/bracket"
$b.slots | Format-Table round_number, slot_number, team1_name, team2_name, next_slot_side