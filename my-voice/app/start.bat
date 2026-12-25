@echo off
title My Voice
cd /d "%~dp0"
py -3.11 --version >nul 2>&1
if errorlevel 1 goto no_python
py -3.11 start.py %*
if errorlevel 1 pause
exit /b

:no_python
echo My Voice needs Python 3.11, and this computer doesn't have it yet.
echo To get it, open Terminal and run:   winget install Python.Python.3.11
echo Then double-click start.bat again.
echo.
pause
exit /b 1
