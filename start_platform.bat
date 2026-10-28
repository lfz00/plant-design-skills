@echo off
rem Datum platform launcher. ASCII only on purpose: UTF-8 Korean text breaks cmd.exe on Korean Windows (cp949).
rem Usage: start_platform.bat [port] [nobrowser]
rem Port order: argument, then DATUM_PORT in .env, then 8780. The Cloudflare tunnel for test.turnonagi.com points at the .env port,
rem so do not hard-code another one here. server.py refuses ports used by turnonagi.com (nginx 80, 3001-3003, 5001-5003, ...).
setlocal
cd /d "%~dp0"
set "PORT="
if not "%~1"=="" set "PORT=%~1"
if not defined PORT if exist ".env" for /f "tokens=2 delims==" %%A in ('findstr /b /c:"DATUM_PORT=" ".env"') do set "PORT=%%A"
if not defined PORT set "PORT=8780"
set "PORT=%PORT: =%"
set "DATUM_PORT=%PORT%"
title Datum Platform Server

set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  echo [ERROR] Python was not found. Install Python 3 from python.org and run this file again.
  pause
  exit /b 1
)
if not exist "server.py" (
  echo [ERROR] server.py was not found next to this file.
  pause
  exit /b 1
)
if not exist ".env" (
  echo [WARN] .env was not found. Copy .env.example to .env and set GEMINI_API_KEY.
)

rem Port check. exit 0 = Datum is already running, 1 = port is free, 2 = some other program holds it (never open the browser or touch it).
powershell -NoProfile -Command "$c = Get-NetTCPConnection -LocalPort %PORT% -State Listen -ErrorAction SilentlyContinue; if (-not $c) { exit 1 }; try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 http://127.0.0.1:%PORT%/api/status; if ($r.Content -match 'scheduler') { exit 0 } } catch { }; $p = Get-Process -Id $c[0].OwningProcess -ErrorAction SilentlyContinue; Write-Host ('[ERROR] Port %PORT% is used by ' + $p.ProcessName + ' (pid ' + $c[0].OwningProcess + '), not by Datum.'); exit 2"
if errorlevel 2 (
  echo Datum was NOT started. Stop that program or set another DATUM_PORT in .env.
  pause
  exit /b 1
)
if not errorlevel 1 (
  echo A server is already running on http://127.0.0.1:%PORT%
  if /i not "%~2"=="nobrowser" start "" "http://127.0.0.1:%PORT%/#app"
  ping -n 5 127.0.0.1 >nul
  exit /b 0
)

echo Starting the Datum platform server on http://127.0.0.1:%PORT%
echo Close this window or press Ctrl+C to stop it.
if /i not "%~2"=="nobrowser" start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 3; Start-Process 'http://127.0.0.1:%PORT%/#app'"
%PY% server.py

echo.
echo The server has stopped.
pause
