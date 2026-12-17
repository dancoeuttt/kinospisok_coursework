@echo off
chcp 65001 > nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Первый запуск: создаю виртуальное окружение и устанавливаю Flask...
    python -m venv .venv || goto error
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto error
)

".venv\Scripts\python.exe" app.py
pause
exit /b

:error
echo Не удалось подготовить окружение. Проверьте, что установлен Python 3.10 или новее.
pause
