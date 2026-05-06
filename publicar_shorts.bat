@echo off
setlocal
cd /d "%~dp0"

python autopublisher.py

echo.
echo Proceso finalizado. Presiona una tecla para cerrar...
pause >nul
