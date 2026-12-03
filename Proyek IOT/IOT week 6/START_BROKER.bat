@echo off
title Mosquitto Broker - Lab-4 IoT FT UNIB
echo ============================================================
echo   Eclipse Mosquitto 2.0 Broker - Praktikum Minggu 6
echo   Port 1883 (MQTT TCP) + 9001 (WebSocket)
echo ============================================================
echo.

REM Matikan instance broker lama jika ada
taskkill /IM mosquitto.exe /F >nul 2>&1
timeout /t 1 /nobreak >nul

REM Jalankan broker
"C:\Program Files\mosquitto\mosquitto.exe" -c "mosquitto\config\mosquitto.conf" -v

pause
