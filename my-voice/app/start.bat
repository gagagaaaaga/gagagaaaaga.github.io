@echo off
title My Voice
cd /d "%~dp0"
if not exist "start.py" goto not_unzipped
if not exist "requirements.txt" goto not_unzipped
if not exist "server.py" goto not_unzipped
py -3.11 --version >nul 2>&1
if errorlevel 1 goto no_python
py -3.11 start.py %*
if errorlevel 1 pause
exit /b

:not_unzipped
echo The rest of My Voice isn't next to this file, so it can't start.
echo This happens when start.bat is opened from inside the zip.
echo.
echo Right-click my-voice.zip, choose Extract All, then open the new
echo my-voice folder and double-click start.bat in there.
echo.
pause
exit /b 1

:no_python
echo My Voice needs Python 3.11, and this computer doesn't have it yet.
echo To get it, open Terminal and run:   winget install Python.Python.3.11
echo Then double-click start.bat again.
echo.
pause
exit /b 1
