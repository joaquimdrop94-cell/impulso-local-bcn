@echo off
title Impulso Local BCN - Aplicacion
cd /d "C:\Users\jmoli\.gemini\antigravity\scratch\agencia-local-bcn"
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8765 " ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1
python app.py
pause
