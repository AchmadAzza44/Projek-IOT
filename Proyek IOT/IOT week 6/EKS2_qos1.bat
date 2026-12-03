@echo off
title [EKS-2] Simulator QoS 1 - Lab-4 IoT FT UNIB
echo ============================================================
echo   EKSPERIMEN 2 - Publikasi QoS 1 (At Least Once)
echo   Jabat tangan: PUBLISH + PUBACK
echo ============================================================
echo.

cd /d "%~dp0"
python python_tools\mqtt_device_sim.py --qos 1 --count 5 --interval 2

pause
