@echo off
REM Inicia el relevo y abre la app en el navegador (prueba local)
cd /d "%~dp0"
start "" cmd /c "timeout /t 3 >nul & start http://localhost:8080"
where python >nul 2>nul
if %errorlevel%==0 (python relevo.py) else (py relevo.py)
pause
