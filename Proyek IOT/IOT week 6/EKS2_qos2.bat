@echo off
title [EKS-2] Simulator QoS 2 - Lab-4 IoT FT UNIB
echo ============================================================
echo   EKSPERIMEN 2 - Publikasi QoS 2 (Exactly Once)
echo   Jabat tangan: PUBLISH - PUBREC - PUBREL - PUBCOMP
echo ============================================================
echo.

cd /d "%~dp0"
python python_tools\mqtt_device_sim.py --qos 2 --count 5 --interval 2

pause
