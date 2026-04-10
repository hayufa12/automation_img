@echo off
REM start-all.bat — launch Chrome, backend, and frontend in separate windows

echo Starting Chrome...
call start-chrome.bat

echo Starting backend...
start "Backend" cmd /k "python main.py"

echo Starting frontend...
start "Frontend" cmd /k "cd frontend && npm run dev"

echo All services started.
