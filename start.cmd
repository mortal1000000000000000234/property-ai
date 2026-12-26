@echo off
setlocal
set "UV_DEFAULT_INDEX=https://pypi.org/simple"
cd /d "%~dp0"
echo Property AI: http://127.0.0.1:8000/
uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
if errorlevel 1 pause

