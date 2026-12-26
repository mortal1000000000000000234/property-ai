@echo off
setlocal
cd /d "%~dp0frontend"
if not exist node_modules\vite\bin\vite.js call npm.cmd ci --no-audit --no-fund
echo http://127.0.0.1:5173/ui/
node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 5173 --strictPort
if errorlevel 1 pause
