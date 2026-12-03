$gw = "http://localhost:8000"

function Check($name, $expected, $method, $path, $headers = @{}, $body = $null) {
    try {
        $p = @{ Method = $method; Uri = "$gw$path"; Headers = $headers; UseBasicParsing = $true }
        if ($body) { $p.Body = $body; $p.ContentType = "application/json" }
        $r = Invoke-WebRequest @p
        $code = [int]$r.StatusCode
        $text = $r.Content
    } catch {
        $code = [int]$_.Exception.Response.StatusCode
        $text = $_.ErrorDetails.Message
    }
    $ok = if ($code -eq $expected) { "OK  " } else { "FAIL" }
    $color = if ($code -eq $expected) { "Green" } else { "Red" }
    Write-Host ("{0} {1,-48} got {2}, expected {3}" -f $ok, $name, $code, $expected) -ForegroundColor $color
    [pscustomobject]@{ Code = $code; Body = $text }
}

$user = (Check "login user1" 200 POST "/auth/login" @{} '{"email":"user1@gmail.com","password":"password123"}').Body | ConvertFrom-Json
$org  = (Check "login organizer" 200 POST "/auth/login" @{} '{"email":"player@gmail.com","password":"password123"}').Body | ConvertFrom-Json
$hu = @{ Authorization = "Bearer $($user.access_token)" }
$ho = @{ Authorization = "Bearer $($org.access_token)" }

Check "health"                          200 GET  "/health" | Out-Null
Check "GET /teams without token"        200 GET  "/teams" | Out-Null
Check "GET /tournaments without token"  200 GET  "/tournaments" | Out-Null
Check "GET /matches without token"      200 GET  "/matches" | Out-Null
Check "POST /teams without token"       401 POST "/teams" @{} '{"name":"No Token Team"}' | Out-Null
Check "POST /teams with fake token"     401 POST "/teams" @{ Authorization = "Bearer abc.def.ghi" } '{"name":"Fake Team"}' | Out-Null
Check "POST /teams with token"          201 POST "/teams" $hu ('{"name":"GW Team ' + (Get-Random -Maximum 99999) + '"}') | Out-Null
Check "GET /auth/me without token"      401 GET  "/auth/me" | Out-Null
Check "GET /auth/me with token"         200 GET  "/auth/me" $hu | Out-Null
Check "POST /tournaments as user"       403 POST "/tournaments" $hu '{"name":"Cup","team_count":4,"best_of":3}' | Out-Null
Check "POST /tournaments as organizer"  201 POST "/tournaments" $ho '{"name":"Gateway Cup","team_count":4,"best_of":3}' | Out-Null
Check "POST /matches (internal only)"   405 POST "/matches" $ho '{}' | Out-Null
Check "GET /unknown"                    404 GET  "/unknown" | Out-Null