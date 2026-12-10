@echo off
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo === Hitung ulang arus pasut di titik-titik baru (tanpa unduh ulang) ===
python 05b_pasut_cmems.py
pause
