@echo off
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
python -m pip install --quiet tifffile
echo === Olah citra SAR 11 Nov (puncak paket) ===
python 08_olah_sar.py
echo === Puncak paket semua tanggal ===
python 08b_puncak_sar_semua.py
echo === Overlay semua citra SAR untuk peta ===
python 09_overlay_sar.py
echo === Olah hitungan H1-H5 ===
python 10_olah_hitungan.py
pause
