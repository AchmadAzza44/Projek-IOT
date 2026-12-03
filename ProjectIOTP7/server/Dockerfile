# Dockerfile — Image Lab-5 (Python + aiocoap + httpx + paho-mqtt + iproute2)
# Lab-5 Teknologi IoT — Prodi S1 Informatika FT UNIB

FROM python:3.11-slim

# iproute2 diperlukan untuk tc netem (NET_ADMIN) di bench-client
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        iproute2 \
        autoconf \
        automake \
        libtool \
        build-essential \
        libssl-dev && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Default: tidak ada CMD — ditentukan oleh docker-compose.yml per layanan
