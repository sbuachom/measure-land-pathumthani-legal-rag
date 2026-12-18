@echo off
setlocal

set "APP_DIR=%~dp0"
set "PYTHON_EXE=%APP_DIR%.venv\Scripts\python.exe"

if not exist "%PYTHON_EXE%" (
    echo Python environment was not found:
    echo %PYTHON_EXE%
    echo.
    echo Please create the .venv environment before running this file.
    pause
    exit /b 1
)

where npm >nul 2>nul
if errorlevel 1 (
    echo npm was not found. Please install or configure Node.js first.
    pause
    exit /b 1
)

if not exist "%APP_DIR%node_modules" (
    echo JavaScript packages are not installed.
    echo Run npm install in this folder first.
    pause
    exit /b 1
)

start "Land Measure - Python Server" /D "%APP_DIR%" cmd /k .venv\Scripts\python.exe selenium_dpt_server.py

ping 127.0.0.1 -n 4 >nul

start "Land Measure - React" /D "%APP_DIR%" cmd /k node node_modules\vite\bin\vite.js --host 127.0.0.1

ping 127.0.0.1 -n 6 >nul
start "" "http://localhost:5173/"

endlocal
