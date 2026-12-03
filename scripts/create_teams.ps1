param([int]$Count = 4)
$ErrorActionPreference = "Stop"

$auth = "http://localhost:8001"
$base = "http://localhost:8002"

$body = @{ email = "user1@gmail.com"; password = "password123" } | ConvertTo-Json
$h = @{ Authorization = "Bearer $((Invoke-RestMethod -Method Post -Uri "$auth/auth/login" -ContentType "application/json" -Body $body).access_token)" }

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
    $name = "Team $(Get-Random -Minimum 1000 -Maximum 9999)"
    $team = Invoke-RestMethod -Method Post -Uri "$base/teams" -Headers $h -ContentType "application/json" -Body (@{ name = $name } | ConvertTo-Json)
    1..5 | ForEach-Object {
        Invoke-RestMethod -Method Post -Uri "$base/teams/$($team.id)/members" -Headers $h -ContentType "application/json" -Body (New-Member "$name p$_" "player") | Out-Null
    }
    Invoke-RestMethod -Method Post -Uri "$base/teams/$($team.id)/members" -Headers $h -ContentType "application/json" -Body (New-Member "$name coach" "coach") | Out-Null
    Write-Host "Created: $name"
}