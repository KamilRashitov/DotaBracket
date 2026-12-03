param([int]$Count = 3)
$ErrorActionPreference = "Stop"

$auth = "http://localhost:8001"
$base = "http://localhost:8002"

function Get-BotToken($i) {
    $body = @{ email = "bot$i@gmail.com"; password = "password123" } | ConvertTo-Json
    try {
        Invoke-RestMethod -Method Post -Uri "$auth/auth/register" -ContentType "application/json" -Body $body | Out-Null
    } catch { }  # 409: бот уже существует
    (Invoke-RestMethod -Method Post -Uri "$auth/auth/login" -ContentType "application/json" -Body $body).access_token
}

function New-Member($nickname, $role) {
    @{
        nickname   = $nickname
        role       = $role
        mechanics  = Get-Random -Minimum 30 -Maximum 96
        laning     = Get-Random -Minimum 30 -Maximum 96
        teamfight  = Get-Random -Minimum 30 -Maximum 96
        game_sense = Get-Random -Minimum 30 -Maximum 96
        teamwork   = Get-Random -Minimum 30 -Maximum 96
    } | ConvertTo-Json
}

for ($i = 1; $i -le $Count; $i++) {
    $h = @{ Authorization = "Bearer $(Get-BotToken $i)" }
    $me = Invoke-RestMethod -Uri "$auth/auth/me" -Headers $h
    $full = @((Invoke-RestMethod -Uri "$base/teams?owner_id=$($me.id)") | Where-Object { $_.members.Count -eq 6 })
    if ($full.Count -gt 0) {
        Write-Host "bot$i already has a team: $($full[0].name)"
        continue
    }

    $name = "Team $(Get-Random -Minimum 1000 -Maximum 9999)"
    $team = Invoke-RestMethod -Method Post -Uri "$base/teams" -Headers $h -ContentType "application/json" -Body (@{ name = $name } | ConvertTo-Json)
    1..5 | ForEach-Object {
        Invoke-RestMethod -Method Post -Uri "$base/teams/$($team.id)/members" -Headers $h -ContentType "application/json" -Body (New-Member "$name p$_" "player") | Out-Null
    }
    Invoke-RestMethod -Method Post -Uri "$base/teams/$($team.id)/members" -Headers $h -ContentType "application/json" -Body (New-Member "$name coach" "coach") | Out-Null
    Write-Host "Created: $name (bot$i)"
}