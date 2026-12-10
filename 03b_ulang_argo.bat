@echo off
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
python -m pip install truststore
echo === D9 Argo (ulang) ===
python 03_argo.py
pause
