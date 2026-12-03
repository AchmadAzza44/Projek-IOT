#!/usr/bin/env bash
set -euo pipefail

LAN_IP="${1:-192.168.1.100}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CERTS_DIR="${ROOT_DIR}/certs"
mkdir -p "${CERTS_DIR}"

cat > "${CERTS_DIR}/server_san.cnf" <<EOF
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
IP.2 = ${LAN_IP}
EOF

openssl genrsa -out "${CERTS_DIR}/ca.key" 4096
openssl req -x509 -new -nodes -key "${CERTS_DIR}/ca.key" -sha256 -days 3650 \
  -subj "/CN=SmartMosquito-Root-CA" -out "${CERTS_DIR}/ca.crt"

openssl genrsa -out "${CERTS_DIR}/server.key" 2048
openssl req -new -key "${CERTS_DIR}/server.key" -out "${CERTS_DIR}/server.csr" -config "${CERTS_DIR}/server_san.cnf"
openssl x509 -req -in "${CERTS_DIR}/server.csr" -CA "${CERTS_DIR}/ca.crt" -CAkey "${CERTS_DIR}/ca.key" \
  -CAcreateserial -out "${CERTS_DIR}/server.crt" -days 825 -sha256 -extensions v3_req -extfile "${CERTS_DIR}/server_san.cnf"

openssl genrsa -out "${CERTS_DIR}/backend.key" 2048
openssl req -new -key "${CERTS_DIR}/backend.key" -subj "/CN=smr-fastapi-backend" -out "${CERTS_DIR}/backend.csr"
openssl x509 -req -in "${CERTS_DIR}/backend.csr" -CA "${CERTS_DIR}/ca.crt" -CAkey "${CERTS_DIR}/ca.key" \
  -CAcreateserial -out "${CERTS_DIR}/backend.crt" -days 825 -sha256

openssl genrsa -out "${CERTS_DIR}/esp32.key" 2048
openssl req -new -key "${CERTS_DIR}/esp32.key" -subj "/CN=ESP32-SMR-001" -out "${CERTS_DIR}/esp32.csr"
openssl x509 -req -in "${CERTS_DIR}/esp32.csr" -CA "${CERTS_DIR}/ca.crt" -CAkey "${CERTS_DIR}/ca.key" \
  -CAcreateserial -out "${CERTS_DIR}/esp32.crt" -days 825 -sha256

rm -f "${CERTS_DIR}"/*.csr "${CERTS_DIR}"/*.srl "${CERTS_DIR}/server_san.cnf"
echo "Certificates generated in ${CERTS_DIR}"

