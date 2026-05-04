@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "PROJECT_ROOT=%SCRIPT_DIR%.."
set "CARLA_ROOT=D:\Software\CARLA_0.9.13\WindowsNoEditor"

if exist "%SCRIPT_DIR%runtime\python37\python.exe" (
    set "PYTHON_EXE=%SCRIPT_DIR%runtime\python37\python.exe"
) else if exist "%PROJECT_ROOT%\.venv-carla-0913\Scripts\python.exe" (
    set "PYTHON_EXE=%PROJECT_ROOT%\.venv-carla-0913\Scripts\python.exe"
) else (
    echo ERROR: Python 3.7 runtime was not found.
    echo Expected one of:
    echo   %SCRIPT_DIR%runtime\python37\python.exe
    echo   %PROJECT_ROOT%\.venv-carla-0913\Scripts\python.exe
    echo.
    echo Install Python 3.7 or prepare the portable runtime first.
    pause
    exit /b 1
)

"%PYTHON_EXE%" "%SCRIPT_DIR%check_environment.py" --carla-root "%CARLA_ROOT%"
if errorlevel 1 (
    echo.
    echo Environment check failed.
    pause
    exit /b 1
)

"%PYTHON_EXE%" "%SCRIPT_DIR%run_straight_avoidance.py" --carla-root "%CARLA_ROOT%" --port 2000 --map Town03
pause
