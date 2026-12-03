param([int]$Count = 4)
$ErrorActionPreference = "Stop"

$auth = "http://localhost:8001"
$base = "http://localhost:8002"

# Регистрирует пользователя (если его нет), логинит и задаёт ник. Возвращает заголовок авторизации
function Get-Auth($email, $nick) {
    $body = @{ email = $email; password = "password123" } | ConvertTo-Json
    try {
        Invoke-RestMethod -Method Post -Uri "$auth/auth/register" -ContentType "application/json" -Body $body | Out-Null
    } catch { }  # 409: уже существует
    $token = (Invoke-RestMethod -Method Post -Uri "$auth/auth/login" -ContentType "application/json" -Body $body).access_token
    $h = @{ Authorization = "Bearer $token" }
    Invoke-RestMethod -Method Put -Uri "$auth/auth/me/profile" -Headers $h -ContentType "application/json" -Body (@{ nickname = $nick } | ConvertTo-Json) | Out-Null
    return $h
}

for ($t = 1; $t -le $Count; $t++) {
    $cap = Get-Auth "rt${t}cap@gmail.com" "rt${t}_cap"
    $me = Invoke-RestMethod -Uri "$auth/auth/me" -Headers $cap
    $existing = @((Invoke-RestMethod -Uri "$base/teams?owner_id=$($me.id)&mode=real"))
    if ($existing.Count -gt 0) {
        Write-Host "Real Team $t already exists"
        continue
    }

    $team = Invoke-RestMethod -Method Post -Uri "$base/teams" -Headers $cap -ContentType "application/json" -Body (@{ name = "Real Team $t"; mode = "real" } | ConvertTo-Json)

    foreach ($k in @("p1", "p2", "p3", "p4", "p5", "coach")) {
        $role = if ($k -eq "coach") { "coach" } else { "player" }
        $player = Get-Auth "rt${t}${k}@gmail.com" "rt${t}_${k}"

        Invoke-RestMethod -Method Post -Uri "$base/teams/$($team.id)/invitations" -Headers $cap -ContentType "application/json" -Body (@{ nickname = "rt${t}_${k}"; role = $role } | ConvertTo-Json) | Out-Null
        $inv = @((Invoke-RestMethod -Uri "$base/invitations/mine" -Headers $player))
        Invoke-RestMethod -Method Post -Uri "$base/invitations/$($inv[0].id)/accept" -Headers $player | Out-Null
    }
    Write-Host "Created: Real Team $t (captain rt${t}cap@gmail.com)"
}