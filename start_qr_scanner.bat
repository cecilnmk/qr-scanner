@echo off
title Windows QR Code Scanner Pro
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    start "" ".venv\Scripts\python.exe" "main.py"
) else (
    echo [Error] Virtual environment not found. Please run setup first.
    pause
)
