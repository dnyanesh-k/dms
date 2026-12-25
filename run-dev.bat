
@echo off
title DMS Development Environment

cd /d "%~dp0"

echo Starting Docker infrastructure...
docker compose up -d

if errorlevel 1 (
    echo Docker Compose failed. Check the error above.
    pause
    exit /b 1
)

echo.
echo Starting DMS application processes...

start "DMS API" /D "%~dp0" cmd /k "uv run uvicorn dms.main:app --reload"

start "DMS Celery Worker" /D "%~dp0" cmd /k "uv run celery -A dms.tasks.celery_app:celery_app worker --loglevel=info --pool=solo"

start "DMS Outbox Dispatcher" /D "%~dp0" cmd /k "uv run python scripts/run_outbox_dispatcher.py"

start "DMS Lease Recovery" /D "%~dp0" cmd /k "uv run python scripts/run_lease_recovery.py"

echo.
echo All DMS processes have been launched.
echo Docker infrastructure and 4 application processes are running.
