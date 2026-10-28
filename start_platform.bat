@echo off
rem Datum platform launcher. ASCII only on purpose: UTF-8 Korean text breaks cmd.exe on Korean Windows (cp949).
rem Usage: start_platform.bat [port] [nobrowser]
setlocal
cd /d "%~dp0"
set "PORT=8780"
if not "%~1"=="" set "PORT=%~1"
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

rem If a server is already listening on the port, do not start another one.
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort %PORT% -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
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
