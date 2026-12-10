@echo off
cd /d "%~dp0"
echo === Login Copernicus Marine (sekali saja) ===
python -c "import copernicusmarine; copernicusmarine.login()"
echo.
echo === Cek berkas .cdsapirc ===
if exist "%USERPROFILE%\.cdsapirc" (echo OK: %USERPROFILE%\.cdsapirc ditemukan) else (echo BELUM ADA: %USERPROFILE%\.cdsapirc - cek nama berkasnya, jangan sampai .cdsapirc.txt)
pause
