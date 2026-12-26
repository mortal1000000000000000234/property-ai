@echo off
setlocal
set "UV_DEFAULT_INDEX=https://pypi.org/simple"
cd /d "%~dp0"
uv sync --frozen || goto fail
uv run --frozen --no-sync python -m mock_platform.prepare_db || goto fail
docker compose --env-file .env.db up -d --wait db || goto fail
uv run --frozen --no-sync alembic upgrade head || goto fail
uv run --frozen --no-sync python -m mock_platform.seed || goto fail
echo Database ready. Run start-platform.cmd for the API.
exit /b 0
:fail
echo Setup failed.
pause
exit /b 1
