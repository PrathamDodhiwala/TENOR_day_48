@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel% equ 0 (
    py -3.12 --version >nul 2>nul
    if not errorlevel 1 (
        py -3.12 -m venv .venv
        goto install
    )
)
python -m venv .venv
:install
if not exist .venv\Scripts\python.exe goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe app.py
pause
exit /b
:failed
echo Installation failed. Install Python 3.12 or 3.13 and retry.
pause
