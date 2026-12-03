param(
  [string]$LanIp = "192.168.1.100",
  [switch]$ForceAll
)

$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$CertsDir = Join-Path $RootDir "certs"
New-Item -ItemType Directory -Force -Path $CertsDir | Out-Null

function Invoke-OpenSsl {
  param([string[]]$ArgsList)
  & openssl @ArgsList
  if ($LASTEXITCODE -ne 0) {
    throw "OpenSSL command failed with exit code ${LASTEXITCODE}"
  }
}

$CaConfPath = Join-Path $CertsDir "ca.cnf"
$SanConfPath = Join-Path $CertsDir "server_san.cnf"
$BackendConfPath = Join-Path $CertsDir "backend.cnf"
$Esp32ConfPath = Join-Path $CertsDir "esp32.cnf"

$ServerSanConfig = @"
[req]
distinguished_name = req_distinguished_name
req_extensions = v3_req
prompt = no

[req_distinguished_name]
CN = smr-iot-server

[v3_req]
subjectAltName = @alt_names
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth

[alt_names]
DNS.1 = localhost
DNS.2 = mosquitto
DNS.3 = backend
DNS.4 = frontend
IP.1 = 127.0.0.1
IP.2 = $LanIp
"@

$ServerSanConfig | Set-Content -Path $SanConfPath -Encoding ASCII

$HasExistingCa = (Test-Path "$CertsDir\ca.crt") -and (Test-Path "$CertsDir\ca.key")

if ($ForceAll -or -not $HasExistingCa) {
  Write-Host "Generating Root CA and client certificates in $CertsDir..."

  $CaConfig = @"
[req]
distinguished_name = req_distinguished_name
x509_extensions = v3_ca
prompt = no

[req_distinguished_name]
CN = SmartMosquito-Root-CA

[v3_ca]
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always,issuer
basicConstraints = critical, CA:true
keyUsage = critical, digitalSignature, cRLSign, keyCertSign
"@

  $BackendConfig = @"
[req]
distinguished_name = req_distinguished_name
req_extensions = v3_client
prompt = no

[req_distinguished_name]
CN = smr-fastapi-backend

[v3_client]
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = clientAuth
"@

  $Esp32Config = @"
[req]
distinguished_name = req_distinguished_name
req_extensions = v3_client
prompt = no

[req_distinguished_name]
CN = ESP32-SMR-001

[v3_client]
keyUsage = digitalSignature, keyEncipherment
extendedKeyUsage = clientAuth
"@

  $CaConfig | Set-Content -Path $CaConfPath -Encoding ASCII
  $BackendConfig | Set-Content -Path $BackendConfPath -Encoding ASCII
  $Esp32Config | Set-Content -Path $Esp32ConfPath -Encoding ASCII

  # 1. Root CA
  Invoke-OpenSsl @("genrsa", "-out", "$CertsDir\ca.key", "4096")
  Invoke-OpenSsl @("req", "-x509", "-new", "-nodes", "-key", "$CertsDir\ca.key", "-sha256", "-days", "3650", "-config", $CaConfPath, "-extensions", "v3_ca", "-out", "$CertsDir\ca.crt")

  # 3. Backend Client Certificate (mTLS)
  Invoke-OpenSsl @("genrsa", "-out", "$CertsDir\backend.key", "2048")
  Invoke-OpenSsl @("req", "-new", "-key", "$CertsDir\backend.key", "-out", "$CertsDir\backend.csr", "-config", $BackendConfPath)
  Invoke-OpenSsl @("x509", "-req", "-in", "$CertsDir\backend.csr", "-CA", "$CertsDir\ca.crt", "-CAkey", "$CertsDir\ca.key", "-CAcreateserial", "-out", "$CertsDir\backend.crt", "-days", "825", "-sha256", "-extensions", "v3_client", "-extfile", $BackendConfPath)

  # 4. ESP32 Client Certificate (mTLS)
  Invoke-OpenSsl @("genrsa", "-out", "$CertsDir\esp32.key", "2048")
  Invoke-OpenSsl @("req", "-new", "-key", "$CertsDir\esp32.key", "-out", "$CertsDir\esp32.csr", "-config", $Esp32ConfPath)
  Invoke-OpenSsl @("x509", "-req", "-in", "$CertsDir\esp32.csr", "-CA", "$CertsDir\ca.crt", "-CAkey", "$CertsDir\ca.key", "-CAcreateserial", "-out", "$CertsDir\esp32.crt", "-days", "825", "-sha256", "-extensions", "v3_client", "-extfile", $Esp32ConfPath)
} else {
  Write-Host "Keeping existing ca.crt, backend.*, and esp32.* (pass -ForceAll to regenerate all)."
}

# 2. Server Certificate (Mosquitto + Nginx HTTPS) updated with new LAN IP
Write-Host "Generating server.crt / server.key for SAN IP: $LanIp..."
Invoke-OpenSsl @("genrsa", "-out", "$CertsDir\server.key", "2048")
Invoke-OpenSsl @("req", "-new", "-key", "$CertsDir\server.key", "-out", "$CertsDir\server.csr", "-config", $SanConfPath)
Invoke-OpenSsl @("x509", "-req", "-in", "$CertsDir\server.csr", "-CA", "$CertsDir\ca.crt", "-CAkey", "$CertsDir\ca.key", "-CAcreateserial", "-out", "$CertsDir\server.crt", "-days", "825", "-sha256", "-extensions", "v3_req", "-extfile", $SanConfPath)

Remove-Item -ErrorAction SilentlyContinue "$CertsDir\*.csr", "$CertsDir\*.srl", "$CertsDir\*.cnf"

Write-Host "Done! Certificates ready in $CertsDir"
