@echo off
title [EKS-3] Crash LWT Test - Lab-4 IoT FT UNIB
echo ============================================================
echo   EKSPERIMEN 3 - Uji Retained dan LWT Crash
echo   Keep-Alive = 10s, Crash setelah 15s
echo   LWT akan terpicu setelah ~15s (1.5 x Keep-Alive)
echo ============================================================
echo.
echo Jalankan EKS1_monitor_wildcard.bat di terminal lain dulu!
echo Lalu tekan Enter untuk memulai crash test...
pause

cd /d "%~dp0"
python python_tools\mqtt_device_sim.py --qos 1 --keepalive 10 --crash-after 15

pause
