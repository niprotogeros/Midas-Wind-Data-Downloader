@echo off
setlocal

REM Determine repository root (parent folder of this script).
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "ROOT=%%~fI"
cd /d "%ROOT%"

REM Optionally create the virtual environment if it doesn't exist.
if not exist "venv\Scripts\activate.bat" (
    echo Virtual environment not found. Creating one now...
    py -3 -m venv venv 2>nul || python -m venv venv
)

REM Activate the virtual environment.
call "venv\Scripts\activate.bat"

REM Install requirements on first run or if dependencies are missing.
set "NEED_INSTALL=0"
python -c "import requests, tkintermapview" 1>nul 2>nul
if errorlevel 1 set "NEED_INSTALL=1"
if not exist ".first_run_complete" set "NEED_INSTALL=1"

if "%NEED_INSTALL%"=="1" (
    echo Installing requirements...
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    echo done> .first_run_complete
)

REM Run the GUI tool.
start pythonw midas_wind_gui.py

REM The GUI is now running, batch file exits.
