@echo off
setlocal enabledelayedexpansion
title SentinelMind Launcher

echo =======================================================================
echo   SENTINELMIND - Sovereign On-Premise Agentic AI Workbench
echo   Target: MRPL (Mangalore Refinery and Petrochemicals Limited)
echo   SIH Problem Statement ID: SIH26117
echo   Tagline: "BRING AI TO THE DATA - NOT DATA TO AI."
echo =======================================================================
echo.

set "PATH=C:\Users\iamsa\AppData\Local\Programs\Python\Python312;C:\Users\iamsa\AppData\Local\Programs\Python\Python312\Scripts;C:\Users\iamsa\AppData\Local\Microsoft\WinGet\Packages\OpenJS.NodeJS.LTS_Microsoft.Winget.Source_8wekyb3d8bbwe\node-v24.20.0-win-x64;C:\Users\iamsa\AppData\Local\Programs\Ollama;C:\Users\iamsa\.gemini\antigravity\bin;%PATH%"

echo [1/4] Checking Local Ollama Daemon Status...
tasklist /fi "imagename eq ollama.exe" 2>NUL | find /i /n "ollama.exe" >NUL
if "%ERRORLEVEL%"=="0" (
    echo   [OK] Ollama is active on port 11434.
) else (
    echo   [INFO] Starting Ollama daemon in background...
    start "" /b "C:\Users\iamsa\AppData\Local\Programs\Ollama\ollama.exe" serve
    timeout /t 3 /nobreak > nul
)

echo.
echo [2/4] Launching Sovereign Backend Daemon on http://127.0.0.1:8000...
start "SentinelMind Backend Server" cmd /k "cd /d "%~dp0sentinelmind\backend" && python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload"

echo.
echo [3/4] Waiting 3 seconds before starting Frontend UI...
timeout /t 3 /nobreak > nul

echo [4/4] Launching Industrial Frontend on Vite (http://localhost:5173)...
start "SentinelMind Vite Frontend" cmd /k "cd /d "%~dp0sentinelmind\frontend" && npm run dev"

timeout /t 3 /nobreak > nul
start http://localhost:5173

echo.
echo =======================================================================
echo   SentinelMind Subsystems Dispatched Successfully!
echo   Frontend UI:      http://localhost:5173
echo   Backend API Docs: http://127.0.0.1:8000/docs
echo   Ollama Endpoint:  http://127.0.0.1:11434
echo.
echo   Demonstration Credentials:
echo     Admin:    admin    / admin123    (Santhosh - Full Governance)
echo     Engineer: engineer / engineer123 (Sahana   - Operations & Multimodal)
echo     Viewer:   viewer   / viewer123   (Jack     - Read-Only Audit)
echo =======================================================================
echo.
echo Leave the backend and frontend command windows open while using the app.
pause
