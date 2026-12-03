@echo off
title [EKS-4] Persistent Session Subscriber - Lab-4 IoT FT UNIB
echo ============================================================
echo   EKSPERIMEN 4 - Persistent Session Subscriber
echo   Client ID: tim01-sub  clean_session=False
echo ============================================================
echo.
echo Langkah:
echo   1. Jalankan file ini (subscriber persistent)
echo   2. Tekan Ctrl+C untuk matikan subscriber
echo   3. Jalankan EKS4_kirim_offline.bat (kirim 4 pesan QoS 1)
echo   4. Jalankan file ini lagi -- pesan tertunda akan muncul
echo.

cd /d "%~dp0"
python python_tools\mqtt_monitor_sub.py --persistent --client-id tim01-sub --qos 1

pause
