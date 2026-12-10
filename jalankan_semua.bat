@echo off
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo === D10 indeks iklim ===
python 07_indeks_iklim.py
echo === D8 batimetri ===
python 04_batimetri.py
echo === SAR daftar scene + 60 quicklook ===
python 06_sentinel1_cari.py --quicklook 60
echo === D7 ERA5 ===
python 02_era5.py
echo === D2 arus pasut CMEMS + analisis harmonik ===
python 05b_pasut_cmems.py
echo === D9 Argo ===
python 03_argo.py
echo === D6 GLORYS (paling lama) ===
python 01_glorys.py
echo.
echo SELESAI. Cek data_manifest.csv dan folder data\raw
pause
