$ErrorActionPreference = 'Stop'

Write-Host "--- a. POST /api/auth/register ---"
try {
    $registerResponse = Invoke-WebRequest -Uri "http://localhost:8000/api/auth/register" -Method POST -Headers @{"Content-Type"="application/json"} -Body '{"email":"test2@example.com","password":"testpassword123"}' -UseBasicParsing
    Write-Host "Status: $($registerResponse.StatusCode)"
    Write-Host "Body: $($registerResponse.Content)"
} catch {
    Write-Host "Status: $($_.Exception.Response.StatusCode.value__)"
    $stream = $_.Exception.Response.GetResponseStream()
    if ($stream) {
        $reader = New-Object System.IO.StreamReader($stream)
        $responseBody = $reader.ReadToEnd()
        Write-Host "Body: $responseBody"
    }
}
Write-Host ""

Write-Host "--- b. POST /api/auth/login ---"
try {
    $loginResponse = Invoke-WebRequest -Uri "http://localhost:8000/api/auth/login" -Method POST -Body @{"username"="test2@example.com";"password"="testpassword123"} -UseBasicParsing
    Write-Host "Status: $($loginResponse.StatusCode)"
    Write-Host "Body: $($loginResponse.Content)"
    $tokenObj = $loginResponse.Content | ConvertFrom-Json
    $global:token = $tokenObj.access_token
} catch {
    Write-Host "Status: $($_.Exception.Response.StatusCode.value__)"
}
Write-Host ""

Write-Host "--- c. GET /api/auth/profile with token ---"
try {
    $profileResponse = Invoke-WebRequest -Uri "http://localhost:8000/api/auth/profile" -Method GET -Headers @{"Authorization"="Bearer $($global:token)"} -UseBasicParsing
    Write-Host "Status: $($profileResponse.StatusCode)"
    Write-Host "Body: $($profileResponse.Content)"
} catch {
    Write-Host "Status: $($_.Exception.Response.StatusCode.value__)"
}
Write-Host ""

Write-Host "--- d. GET /api/auth/profile without token ---"
try {
    $noTokenResponse = Invoke-WebRequest -Uri "http://localhost:8000/api/auth/profile" -Method GET -UseBasicParsing
    Write-Host "Status: $($noTokenResponse.StatusCode)"
    Write-Host "Body: $($noTokenResponse.Content)"
} catch {
    Write-Host "Status: $($_.Exception.Response.StatusCode.value__)"
    $stream = $_.Exception.Response.GetResponseStream()
    if ($stream) {
        $reader = New-Object System.IO.StreamReader($stream)
        $responseBody = $reader.ReadToEnd()
        Write-Host "Body: $responseBody"
    }
}
Write-Host ""

Write-Host "--- e. POST /api/auth/logout ---"
try {
    $logoutResponse = Invoke-WebRequest -Uri "http://localhost:8000/api/auth/logout" -Method POST -UseBasicParsing
    Write-Host "Status: $($logoutResponse.StatusCode)"
    Write-Host "Body: $($logoutResponse.Content)"
} catch {
    Write-Host "Status: $($_.Exception.Response.StatusCode.value__)"
}
Write-Host ""

Write-Host "--- 4. Query Postgres users table ---"
docker exec visidoc-db-1 psql -U visidoc -d visidoc -c "SELECT id, email, is_active FROM users;"
Write-Host ""

Write-Host "--- 5. Test Redis and Qdrant connectivity from API container ---"
$pythonTest = @"
import socket
import sys
try:
    s = socket.socket()
    s.connect(('redis', 6379))
    print('Redis: REACHABLE')
    s.close()
except Exception as e:
    print(f'Redis: UNREACHABLE ({e})')

try:
    s2 = socket.socket()
    s2.connect(('qdrant', 6333))
    print('Qdrant: REACHABLE')
    s2.close()
except Exception as e:
    print(f'Qdrant: UNREACHABLE ({e})')
"@
docker exec visidoc-api-1 python -c $pythonTest
Write-Host ""
