@echo off
setlocal enabledelayedexpansion
title FlowTrack Pro - Launcher
color 0B

echo ============================================================
echo          FlowTrack Pro - Smart Launcher v3.7
echo ============================================================
echo.

set "FRONTEND_PORT=5173"
set "BACKEND_PORT=5001"
set "NODE_MIN_MAJOR=18"

:: Change directory safely
cd /d "%~dp0"

:: 1. Check Node.js
echo [1/7] Checking Node.js...
node --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Node.js is NOT installed!
    pause
    exit /b 1
)

for /f "tokens=1 delims=." %%a in ('node --version') do set "NODE_VER=%%a"
set "NODE_VER=!NODE_VER:v=!"
if !NODE_VER! LSS %NODE_MIN_MAJOR% (
    echo [WARN] Node.js v!NODE_VER! found. Recommended: v%NODE_MIN_MAJOR%+
) else (
    for /f "delims=" %%i in ('node --version') do echo [OK] Node.js %%i
)

:: 2. Check Python
echo [2/7] Checking Python...
set "PYTHON_OK=0"
python --version >nul 2>&1
if %errorlevel% equ 0 (
    set "PYTHON_OK=1"
    for /f "delims=" %%i in ('python --version') do echo [OK] %%i
) else (
    echo [WARN] Python not found. Backend will be skipped.
)

:: 3. Setup Python venv + deps
set "BACKEND_READY=0"
if "%PYTHON_OK%"=="1" (
    echo [3/7] Setting up Python environment...

    if not exist ".venv" (
        echo Creating virtual environment...
        python -m venv .venv >nul 2>&1
        if !errorlevel! neq 0 (
            echo [WARN] Failed to create venv. Skipping backend.
            goto :skip_backend
        )
    )

    echo Installing dependencies...
    .venv\Scripts\python.exe -m pip install --quiet --upgrade pip setuptools wheel >nul 2>&1
    .venv\Scripts\pip.exe install --quiet --upgrade pywin32 psutil >nul 2>&1
    if !errorlevel! neq 0 (
        echo [WARN] Some Python packages failed to install.
    ) else (
        echo [OK] Python packages ready
    )

    :: 4. Start Backend
    echo [4/7] Starting backend server...

    :: Kill any existing backend on the port
    for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%BACKEND_PORT% " ^| findstr "LISTENING" 2^>nul') do (
        echo Stopping old process on port %BACKEND_PORT%...
        taskkill /PID %%a /F >nul 2>&1
    )

    :: Start backend (Direct execution - inherits CWD safely)
    start "FlowTrack Backend" /MIN .venv\Scripts\python.exe activity_tracker.py --poll 2 --idle 300

    :: 5. Wait for backend to be ready
    echo [5/7] Waiting for backend to be ready...
    set "BACKEND_ATTEMPTS=0"
    
    :check_backend
    set /a BACKEND_ATTEMPTS+=1
    if !BACKEND_ATTEMPTS! GTR 15 (
        echo [WARN] Backend did not respond. Continuing...
        goto :skip_backend
    )

    :: Check using socket connection check
    .venv\Scripts\python.exe -c "import socket; s = socket.socket(); s.settimeout(1); s.connect(('127.0.0.1', %BACKEND_PORT%)); s.close()" >nul 2>&1
    if !errorlevel! neq 0 (
        echo Attempt !BACKEND_ATTEMPTS!/15 - waiting...
        ping -n 2 127.0.0.1 >nul
        goto :check_backend
    )

    echo [OK] Backend is LIVE on http://localhost:%BACKEND_PORT%
    set "BACKEND_READY=1"
) else (
    echo [3/7] Skipping Python setup
    echo [4/7] Skipping backend
    echo [5/7] Skipping backend health check
)

:skip_backend

:: 6. Check Node.js dependencies (No parenthesis inside blocks!)
echo [6/7] Checking Node.js dependencies...
if not exist "node_modules" (
    echo Running npm install first time setup...
    call npm install
    if !errorlevel! neq 0 (
        echo [ERROR] npm install failed!
        pause
        exit /b 1
    )
    echo [OK] npm packages installed
) else (
    echo [OK] node_modules found
)

:: 7. Start Frontend
echo [7/7] Starting frontend dev server...
echo.
echo ============================================================
echo  FlowTrack Pro is starting!
if "%BACKEND_READY%"=="1" (
echo  Backend:  http://localhost:%BACKEND_PORT%  [RUNNING]
) else (
echo  Backend:  OFFLINE
)
echo  Frontend: http://localhost:%FRONTEND_PORT%  [STARTING...]
echo  Browser will open automatically when ready.
echo  Press Ctrl+C to stop.
echo ============================================================
echo.

call npm run dev -- --open --port %FRONTEND_PORT%

:: Cleanup on exit
echo.
echo [INFO] Cleaning up...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%BACKEND_PORT% " ^| findstr "LISTENING" 2^>nul') do (
    taskkill /PID %%a /F >nul 2>&1
)

pause
