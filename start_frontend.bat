@echo off
title SentinelMind Vite Frontend
echo ========================================================
echo  Starting SentinelMind Industrial React/Vite Frontend
echo  Light Sovereign Industrial Control-Room UI
echo ========================================================
set "PATH=C:\Users\iamsa\AppData\Local\Programs\Python\Python312;C:\Users\iamsa\AppData\Local\Programs\Python\Python312\Scripts;C:\Users\iamsa\AppData\Local\Microsoft\WinGet\Packages\OpenJS.NodeJS.LTS_Microsoft.Winget.Source_8wekyb3d8bbwe\node-v24.20.0-win-x64;C:\Users\iamsa\AppData\Local\Programs\Ollama;C:\Users\iamsa\.gemini\antigravity\bin;%PATH%"
cd /d "%~dp0sentinelmind\frontend"
npm run dev
