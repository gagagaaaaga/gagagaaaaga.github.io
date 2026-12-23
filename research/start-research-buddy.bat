@echo off
rem Double-click to start. The first run takes a minute to set itself up.
cd /d "%~dp0"
set "PATH=%PATH%;%USERPROFILE%\.local\bin"
if not exist ".venv\ready" (
  echo Setting up, first time only...
  python -m venv .venv || goto failed
  ".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt || goto failed
  echo ok> ".venv\ready"
)
".venv\Scripts\python.exe" -m buddy %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo.
echo It stopped because of the problem shown above.
pause
exit /b 1
