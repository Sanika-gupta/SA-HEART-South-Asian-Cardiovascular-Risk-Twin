@echo off
echo ============================================
echo   CAD PulseDigitalTwin - Starting Server
echo ============================================
echo.
echo Starting FastAPI server...
echo.
echo   Dashboard: http://localhost:8001/docs
echo   Health:    http://localhost:8001/api/health
echo.
C:\CAD_PulseDigitalTwin\venv\Scripts\python.exe -m uvicorn app.backend.main:app --host 0.0.0.0 --port 8001 --reload
pause
