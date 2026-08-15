# 1. CORS Preflight Check
Write-Host "=== 1. Testing CORS Preflight (OPTIONS /api/upload/documents) ==="
$corsRes = curl.exe -s -i -X OPTIONS http://localhost:8000/api/upload/documents `
  -H "Origin: http://localhost:3000" `
  -H "Access-Control-Request-Method: GET" `
  -H "Access-Control-Request-Headers: authorization,content-type"
Write-Host ($corsRes -join "`n")

# 2. Register & Login
$testEmail = "archival_user_$([guid]::NewGuid().ToString().Substring(0,8))@example.com"
$testPass = "SecurePass123!"
Write-Host "`n=== 2. Registering & Logging In ($testEmail) ==="
$regRes = Invoke-RestMethod -Uri "http://localhost:8000/api/auth/register" -Method Post -ContentType "application/json" -Body (@{email=$testEmail; password=$testPass} | ConvertTo-Json)
Write-Host "Registered User ID:" $regRes.id

$loginRes = Invoke-RestMethod -Uri "http://localhost:8000/api/auth/login" -Method Post -Body @{username=$testEmail; password=$testPass}
$token = $loginRes.access_token
Write-Host "Obtained JWT Token:" ($token.Substring(0,25) + "...")

# 3. GET /api/upload/documents (Initial Empty List)
Write-Host "`n=== 3. GET /api/upload/documents (Empty State) ==="
$headers = @{Authorization = "Bearer $token"}
$docsEmpty = Invoke-RestMethod -Uri "http://localhost:8000/api/upload/documents" -Method Get -Headers $headers
Write-Host "Documents count:" $docsEmpty.Count
Write-Host ($docsEmpty | ConvertTo-Json)

# 4. Upload attention_is_all_you_need.pdf
Write-Host "`n=== 4. POST /api/upload (Real Multipart Upload) ==="
$uploadRes = curl.exe -s -X POST http://localhost:8000/api/upload/ `
  -H "Authorization: Bearer $token" `
  -F "file=@attention_is_all_you_need.pdf"
Write-Host "Upload Response:" $uploadRes
$uploadJson = $uploadRes | ConvertFrom-Json
$docId = $uploadJson.document_id

# 5. GET /api/upload/status/{docId}
Write-Host "`n=== 5. GET /api/upload/status/$docId ==="
$statusRes = Invoke-RestMethod -Uri "http://localhost:8000/api/upload/status/$docId" -Method Get -Headers $headers
Write-Host ($statusRes | ConvertTo-Json -Depth 5)

# 6. GET /api/upload/documents (Populated State)
Write-Host "`n=== 6. GET /api/upload/documents (Populated List) ==="
$docsPop = Invoke-RestMethod -Uri "http://localhost:8000/api/upload/documents" -Method Get -Headers $headers
Write-Host ($docsPop | ConvertTo-Json -Depth 5)
