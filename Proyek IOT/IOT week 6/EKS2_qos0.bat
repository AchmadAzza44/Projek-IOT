@echo off
title [EKS-2] Simulator QoS 0 - Lab-4 IoT FT UNIB
echo ============================================================
echo   EKSPERIMEN 2 - Publikasi QoS 0 (Fire and Forget)
echo   Tidak ada ACK -- 1 paket per pesan
echo ============================================================
echo.

cd /d "%~dp0"
python python_tools\mqtt_device_sim.py --qos 0 --count 5 --interval 2

pause
