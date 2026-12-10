@echo off
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo === D2 arus pasut CMEMS (titik baru + tanggal kejadian) ===
python 05b_pasut_cmems.py
echo === D6 GLORYS / CMEMS harian tanggal kejadian ===
python 01_glorys.py
echo.
echo SELESAI.
pause
