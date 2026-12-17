@echo off
chcp 65001 > nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Сначала запустите run.bat - он создаст виртуальное окружение.
    pause
    exit /b
)

".venv\Scripts\python.exe" -m pytest -v
pause
