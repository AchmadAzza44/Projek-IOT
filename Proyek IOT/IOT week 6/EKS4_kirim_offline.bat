@echo off
title [EKS-4] Kirim 4 Pesan Saat Subscriber Offline - Lab-4 IoT FT UNIB
echo ============================================================
echo   EKSPERIMEN 4 - Kirim 4 pesan QoS 1 (subscriber offline)
echo   Pesan akan diantrekan oleh broker (Persistent Session)
echo ============================================================
echo.
echo Pastikan EKS4_persistent_sub.bat sudah di-Ctrl+C dulu!
pause

cd /d "%~dp0"
python python_tools\mqtt_device_sim.py --qos 1 --count 4 --interval 1

echo.
echo 4 pesan telah dikirim. Sekarang jalankan EKS4_persistent_sub.bat
echo untuk melihat pesan tertunda muncul saat subscriber terhubung kembali.
pause
