@echo off
title My Voice - shared link
cd /d "%~dp0"
if not exist ".venv\ready.txt" goto not_ready
echo Starting My Voice as a website, from this computer.
echo.
echo Anyone you give the link to can copy a voice using your graphics card.
echo Close the other My Voice window first, so there is room for this one.
echo Keep this window open while people use the link. Close it to stop sharing.
echo The link is the "public URL" below. You get a new one each time.
echo.
".venv\Scripts\python.exe" web\app.py --share
pause
exit /b

:not_ready
echo Run start.bat once first, so My Voice can set itself up.
echo.
pause
exit /b 1
