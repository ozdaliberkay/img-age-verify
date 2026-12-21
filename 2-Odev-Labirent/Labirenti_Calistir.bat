@echo off
setlocal
cd /d "%~dp0labirent"

set "PYTHON_CMD="
py -3.11 -c "import pygame" >nul 2>&1
if not errorlevel 1 set "PYTHON_CMD=py -3.11"

if not defined PYTHON_CMD (
    python -c "import pygame" >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=python"
)

if not defined PYTHON_CMD (
    echo.
    echo Python veya pygame bulunamadi.
    echo.
    echo Kurulum icin:
    echo   py -3.11 -m pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

if "%PYTHON_CMD%"=="py -3.11" (
    py -3.11 game.py
) else (
    python game.py
)

if errorlevel 1 (
    echo.
    echo Oyun baslatilamadi.
    echo Kutuphane kurmak icin: py -3.11 -m pip install -r requirements.txt
    pause
)
