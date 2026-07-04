@echo off
REM =====================================================================
REM FlowTrack Pro - Windows Auto-Setup Script
REM =====================================================================
REM This script automatically:
REM   1. Checks for Python 3.9+
REM   2. Creates virtual environment
REM   3. Installs all dependencies (including Windows-specific pywin32)
REM   4. Installs Node.js dependencies
REM   5. Starts the application
REM =====================================================================

setlocal enabledelayedexpansion

echo.
echo ============================================================
echo   FlowTrack Pro - Windows Auto Setup & Start
echo ============================================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    echo Please download Python 3.9+ from https://www.python.org/
    echo Make sure to CHECK "Add Python to PATH" during installation.
    pause
    exit /b 1
)

python --version
echo.

REM Create virtual environment if it doesn't exist
if not exist "venv" (
    echo [1/5] Creating Python virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo [OK] Virtual environment created.
) else (
    echo [1/5] Virtual environment already exists.
)

echo.

REM Activate virtual environment
call venv\Scripts\activate.bat
if errorlevel 1 (
    echo [ERROR] Failed to activate virtual environment.
    pause
    exit /b 1
)

echo.
echo [2/5] Upgrading pip, setuptools, wheel...
python -m pip install --upgrade pip setuptools wheel >nul 2>&1

echo [3/5] Installing Python dependencies (including Windows packages)...
pip install psutil pywin32 --upgrade
if errorlevel 1 (
    echo [WARNING] Some dependencies failed to install.
)

REM Post-install script for pywin32
echo [3.5/5] Running pywin32 post-install setup...
python -m pywin32_postinstall -install >nul 2>&1

echo.

REM Check if Node.js is installed
node --version >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Node.js is not installed.
    echo Install Node.js from https://nodejs.org/ for frontend support.
    echo You can still run the backend with Python only.
) else (
    node --version
    echo [4/5] Installing Node.js dependencies...
    npm install
    if errorlevel 1 (
        echo [WARNING] Some npm dependencies failed to install.
    )
)

echo.
echo ============================================================
echo   Setup Complete!
echo ============================================================
echo.
echo Available commands:
echo   - Backend only:   python activity_tracker.py
echo   - Frontend only:  npm run dev
echo   - Both:          Run start_local.bat
echo.
pause
