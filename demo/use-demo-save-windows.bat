@echo off
rem Put the shared demo save (demo\cheat_save.json) in Save 1. See demo\README.md.
chcp 65001 > nul
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0.."

set "VISIONPAD_PYTHON=.venv\Scripts\python.exe"
if not exist "%VISIONPAD_PYTHON%" set "VISIONPAD_PYTHON=venv\Scripts\python.exe"
if not exist "%VISIONPAD_PYTHON%" (
    echo 먼저 install-windows.bat를 실행해 주세요.
    pause
    exit /b 1
)

"%VISIONPAD_PYTHON%" engine\tools\demo_save.py install
pause
endlocal
