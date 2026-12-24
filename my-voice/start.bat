@echo off
setlocal
title My Voice
cd /d "%~dp0"
if exist ".venv\ready.txt" goto run

echo Setting up My Voice. This happens once and downloads about 4 GB.
if not exist ".venv\Scripts\python.exe" py -3.11 -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo ok> ".venv\ready.txt"

:run
".venv\Scripts\python.exe" server.py %*
if errorlevel 1 pause
exit /b

:failed
echo.
echo Setup did not finish. Copy the last lines above and send them to Claude.
pause
exit /b 1
