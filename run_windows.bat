@echo off
cd backend
echo Starting Dog Monitor System...

:: Start Monitor Engine (Keep window open on error)
start "Monitor" cmd /k python monitor.py

:: Start Web Server (Keep window open on error)
start "WebServer" cmd /k python server.py

echo System started!
echo ---------------------------------------
echo Web Interface: http://localhost:8002
echo ---------------------------------------
echo If a window closes immediately, check the error message inside it.
pause
