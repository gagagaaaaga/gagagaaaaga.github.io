@echo off
title My Voice - shared link
cd /d "%~dp0"
if not exist ".venv\ready.txt" goto not_ready
if not exist "%ProgramFiles%\Tailscale\tailscale.exe" goto no_tailscale
echo Starting My Voice as a website, from this computer.
echo.
echo Anyone you give the link to can copy a voice using your graphics card.
echo Close the other My Voice window first, so there is room for this one.
echo Keep this window open while people use the link. Close it to stop sharing.
echo The link appears under "Available on the internet", and stays the same each time.
echo.
".venv\Scripts\python.exe" web\app.py --share
pause
exit /b

:not_ready
echo Run start.bat once first, so My Voice can set itself up.
echo.
pause
exit /b 1

:no_tailscale
echo Sharing needs Tailscale, which is free. Install it and sign in, then open this again:
echo https://tailscale.com/download
echo.
pause
exit /b 1
