@echo off
title [EKS-1] Monitor Subscriber Wildcard - Lab-4 IoT FT UNIB
echo ============================================================
echo   EKSPERIMEN 1 - Monitor Subscriber Wildcard (#)
echo   Subscribe: unib/rejang-lebong/kebun-kopi/#  QoS=2
echo ============================================================
echo.
echo Pastikan broker sudah berjalan (START_BROKER.bat)
echo Tekan Ctrl+C untuk keluar.
echo.

cd /d "%~dp0"
python python_tools\mqtt_monitor_sub.py --topic "unib/rejang-lebong/kebun-kopi/#" --qos 2

pause
