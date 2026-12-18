@echo off
cd /d "%~dp0"
start /min "Classmate AI Backend" cmd /c "cd backend && .\.venv\Scripts\uvicorn.exe main:app --host 0.0.0.0 --port 8000"
start /min "Classmate AI Frontend" cmd /c "cd frontend && npm.cmd run dev"

:wait_backend
powershell -Command "try { Invoke-WebRequest -Uri http://localhost:8000/health -UseBasicParsing | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
  timeout /t 1 /nobreak >nul
  goto wait_backend
)

:wait_frontend
powershell -Command "try { Invoke-WebRequest -Uri http://localhost:5173 -UseBasicParsing | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
  timeout /t 1 /nobreak >nul
  goto wait_frontend
)

start http://localhost:5173
