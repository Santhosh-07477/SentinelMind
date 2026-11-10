@echo off
title SentinelMind Backend Server
echo ========================================================
echo  Starting SentinelMind Sovereign Backend on Port 8000
echo  Target: MRPL (Mangalore Refinery and Petrochemicals Limited)
echo  Tagline: "Bring AI to the Data - Not Data to AI"
echo ========================================================
set "PATH=C:\Users\iamsa\AppData\Local\Programs\Python\Python312;C:\Users\iamsa\AppData\Local\Programs\Python\Python312\Scripts;C:\Users\iamsa\AppData\Local\Microsoft\WinGet\Packages\OpenJS.NodeJS.LTS_Microsoft.Winget.Source_8wekyb3d8bbwe\node-v24.20.0-win-x64;C:\Users\iamsa\AppData\Local\Programs\Ollama;C:\Users\iamsa\.gemini\antigravity\bin;%PATH%"
cd /d "%~dp0sentinelmind\backend"
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
