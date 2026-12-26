@echo off
setlocal
set "UV_DEFAULT_INDEX=https://pypi.org/simple"
cd /d "%~dp0"
if not exist ".env.db" call setup-platform.cmd
if errorlevel 1 exit /b 1
docker compose --env-file .env.db up -d --wait db || exit /b 1
echo Mock platform: http://127.0.0.1:8001/docs
uv run --frozen uvicorn mock_platform.main:app --host 127.0.0.1 --port 8001 --no-access-log
if errorlevel 1 pause
