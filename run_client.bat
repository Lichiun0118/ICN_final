@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe -m client.main %*
) else (
  python -m client.main %*
)
if errorlevel 1 pause
