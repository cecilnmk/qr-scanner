@echo off
title Web QR Code Scanner Server
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" "serve_web.py"
) else (
    python serve_web.py
)
