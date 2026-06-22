@echo off
chcp 65001 >nul
title Smart Agent Console

cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    echo Using venv Python...
    ".venv\Scripts\python.exe" gui_app.py
) else (
    echo [ERROR] Virtual environment not found
    echo Please run: uv sync
    pause
)

if errorlevel 1 (
    echo.
    echo Program exited with error
    pause
)