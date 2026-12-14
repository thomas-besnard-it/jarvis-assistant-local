@echo off
wsl.exe -d Ubuntu -- docker info >nul 2>&1
if not errorlevel 1 goto run
start "" "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
set /a n=0
:wait
timeout /t 5 /nobreak >nul
set /a n+=1
wsl.exe -d Ubuntu -- docker info >nul 2>&1
if not errorlevel 1 goto run
if %n% lss 24 goto wait
echo Docker Desktop n'a pas demarre a temps.
pause
exit /b 1
:run
wsl.exe -d Ubuntu -- bash -lc "cd ~/jarvis && docker compose up -d"
