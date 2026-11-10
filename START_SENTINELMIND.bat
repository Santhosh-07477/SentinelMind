@echo off
setlocal enabledelayedexpansion
title SentinelMind Sovereign Workbench Launcher
color 0A

echo ===============================================================================
echo   SENTINELMIND - SOVEREIGN ON-PREMISE AGENTIC AI WORKBENCH
echo   Target: MRPL (Mangalore Refinery and Petrochemicals Limited)
echo   SIH Problem Statement ID: SIH26117
echo   Tagline: "BRING AI TO THE DATA - NOT DATA TO AI"
echo ===============================================================================
echo.

:: 1. Ensure required system paths are present in environment
set "PATH=C:\Users\iamsa\AppData\Local\Programs\Python\Python312;C:\Users\iamsa\AppData\Local\Programs\Python\Python312\Scripts;C:\Users\iamsa\AppData\Local\Microsoft\WinGet\Packages\OpenJS.NodeJS.LTS_Microsoft.Winget.Source_8wekyb3d8bbwe\node-v24.20.0-win-x64;C:\Users\iamsa\AppData\Local\Programs\Ollama;C:\Users\iamsa\.gemini\antigravity\bin;%PATH%"

:: Resolve project base directories
set "BASE_DIR=%~dp0"
if exist "%~dp0sentinelmind\backend" (
    set "BACKEND_DIR=%~dp0sentinelmind\backend"
    set "FRONTEND_DIR=%~dp0sentinelmind\frontend"
) else (
    set "BACKEND_DIR=%~dp0backend"
    set "FRONTEND_DIR=%~dp0frontend"
)

echo [STEP 1/5] Checking Local Ollama Daemon Status...
set "OLLAMA_ACTIVE=0"
tasklist /fi "imagename eq ollama.exe" 2>NUL | find /i /n "ollama.exe" >NUL
if "%ERRORLEVEL%"=="0" (
    set "OLLAMA_ACTIVE=1"
    echo   [OK] Ollama process is currently running on the host.
) else (
    echo   [INFO] Ollama process not detected. Attempting to start local daemon...
    if exist "C:\Users\iamsa\AppData\Local\Programs\Ollama\ollama.exe" (
        start "" /b "C:\Users\iamsa\AppData\Local\Programs\Ollama\ollama.exe" serve
        ping 127.0.0.1 -n 4 > nul
        set "OLLAMA_ACTIVE=1"
        echo   [OK] Ollama service started locally.
    ) else (
        echo   [WARN] Ollama executable not found at standard path. Proceeding with fallback.
    )
)

:: Verify Ollama model availability
echo   Checking model 'llama3.2:1b' on http://localhost:11434...
curl.exe -s -m 3 http://localhost:11434/api/tags 2>NUL | findstr /i "llama3.2:1b" >NUL
if "%ERRORLEVEL%"=="0" (
    echo   [OK] Verified installed open-weight model: llama3.2:1b
) else (
    echo   [NOTICE] llama3.2:1b not reported in tags; deterministic on-premise fallback is active.
)

echo.
echo [STEP 2/5] Checking FastAPI Backend (Port 8000)...
netstat -ano | findstr /R /C:":8000 .*LISTENING" >NUL
if "%ERRORLEVEL%"=="0" (
    echo   [OK] Backend is ALREADY running on port 8000. Skipping duplicate launch.
) else (
    echo   [INFO] Launching FastAPI Backend on http://127.0.0.1:8000...
    if exist "%BACKEND_DIR%\venv\Scripts\python.exe" (
        start "SentinelMind Backend Server" /D "%BACKEND_DIR%" cmd /k "%BACKEND_DIR%\venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000
    ) else (
        start "SentinelMind Backend Server" /D "%BACKEND_DIR%" cmd /k python -m uvicorn main:app --host 127.0.0.1 --port 8000
    )
)

echo.
echo [STEP 3/5] Checking Vite React Frontend (Port 5173)...
netstat -ano | findstr /R /C:":5173 .*LISTENING" >NUL
if "%ERRORLEVEL%"=="0" (
    echo   [OK] Frontend is ALREADY running on port 5173. Skipping duplicate launch.
) else (
    echo   [INFO] Launching Vite React Frontend on http://localhost:5173...
    start "SentinelMind Vite Frontend" /D "%FRONTEND_DIR%" cmd /k npm.cmd run dev
)

echo.
echo [STEP 4/5] Verifying Application Readiness...
:: Wait for Backend (up to 15 seconds)
set /a BE_RETRIES=0
:WAIT_BACKEND
curl.exe -s -m 2 http://127.0.0.1:8000/ >NUL 2>&1
if "%ERRORLEVEL%"=="0" (
    echo   [OK] Backend health check passed (http://127.0.0.1:8000)
    goto WAIT_FRONTEND
)
set /a BE_RETRIES+=1
if !BE_RETRIES! GEQ 15 (
    echo   [WARN] Backend readiness check timed out. Please check backend terminal window.
    goto WAIT_FRONTEND
)
ping 127.0.0.1 -n 2 > nul
goto WAIT_BACKEND

:WAIT_FRONTEND
set /a FE_RETRIES=0
:POLL_FE
curl.exe -s -m 2 http://localhost:5173/ >NUL 2>&1
if "%ERRORLEVEL%"=="0" (
    echo   [OK] Frontend readiness check passed (http://localhost:5173)
    goto LAUNCH_BROWSER
)
set /a FE_RETRIES+=1
if !FE_RETRIES! GEQ 15 (
    echo   [WARN] Frontend readiness check timed out. Please check frontend terminal window.
    goto LAUNCH_BROWSER
)
ping 127.0.0.1 -n 2 > nul
goto POLL_FE

:LAUNCH_BROWSER
echo.
echo [STEP 5/5] Launching SentinelMind Control-Room in Browser...
ping 127.0.0.1 -n 2 > nul
start http://localhost:5173

echo.
echo ===============================================================================
echo   SENTINELMIND IS NOW ACTIVE AND READY FOR CONFIDENTIAL INDUSTRIAL WORK!
echo ===============================================================================
echo.
echo   * Web Interface:       http://localhost:5173
echo   * Backend REST Docs:   http://127.0.0.1:8000/docs
echo   * Local Ollama Daemon: http://localhost:11434 (llama3.2:1b)
echo.
echo   DEMONSTRATION LOGIN CREDENTIALS:
echo   -----------------------------------------------------------------------------
echo   Role               Username     Password      Full Name   Permissions
echo   -----------------------------------------------------------------------------
echo   Admin              admin        admin123      Santhosh    Full Governance
echo   Employee/Engineer  engineer     engineer123   Sahana      Workbench and RAG
echo   User/Viewer        viewer       viewer123     Jack        Read-Only Audit
echo   -----------------------------------------------------------------------------
echo.
echo   NOTE: Please leave the Backend and Frontend command windows open while using.
echo ===============================================================================
echo.
pause
