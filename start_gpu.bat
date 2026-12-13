@echo off
setlocal
cd /d "%~dp0"

set "PYTHON="
if exist "%~dp0.venv\Scripts\python.exe" set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not defined PYTHON if exist "%~dp0..\..\.venv\Scripts\python.exe" set "PYTHON=%~dp0..\..\.venv\Scripts\python.exe"
if not defined PYTHON set "PYTHON=python"

"%PYTHON%" -c "import moderngl, pygame, numpy, PIL, imageio_ffmpeg" >nul 2>&1
if errorlevel 1 (
    echo Missing one or more required packages. Installing from requirements.txt...
    "%PYTHON%" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 (
        echo Dependency installation failed. Please run:
        echo   pip install -r requirements.txt
        pause
        exit /b 1
    )
)

"%PYTHON%" "%~dp0world_execute_me_gpu.py" %*
if errorlevel 1 pause
