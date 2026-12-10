@echo off
cd /d "%~dp0"
echo === Instal paket Python ===
python -m pip install -r requirements.txt
echo.
echo === Login Copernicus Marine (sekali saja) ===
python -c "import copernicusmarine; copernicusmarine.login()"
echo.
echo Jangan lupa buat berkas %USERPROFILE%\.cdsapirc untuk ERA5 (lihat README).
pause
