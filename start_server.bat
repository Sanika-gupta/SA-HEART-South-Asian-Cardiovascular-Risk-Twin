@echo off
echo ============================================
echo   CAD PulseDigitalTwin - Starting Server
echo ============================================
echo.
echo Starting FastAPI server...
echo.
echo   App UI:    http://localhost:8000/
echo   Swagger:   http://localhost:8000/docs
echo   Health:    http://localhost:8000/api/health
echo.
setlocal
set "PY_EXE=%~dp0venv\Scripts\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"
"%PY_EXE%" -m uvicorn app.backend.main:app --host 0.0.0.0 --port 8000 --reload
pause
