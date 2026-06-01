@echo off
echo Starting Stock Evaluation Dashboard...
echo.

echo [1/2] Starting FastAPI backend on port 8001...
start "Stock Evaluator Backend" cmd /k "cd /d %~dp0backend && python main.py"

echo [2/2] Starting React frontend on port 3000...
timeout /t 2 /noisy >nul
start "Stock Evaluator Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo Dashboard will be available at: http://localhost:3000
echo Backend API at:                 http://localhost:8001
echo.
echo Close both cmd windows to stop.
