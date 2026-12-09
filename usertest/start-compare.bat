@echo off
rem Start the standalone tactile comparison test (old vs new graphics and icons) on port 8013.
chcp 65001 > nul
setlocal
set "PYTHONUTF8=1"
cd /d "%~dp0"

set "PY=..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=..\venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

echo Tactile comparison test: http://localhost:8013/
echo Chrome 또는 Edge에서 열립니다. 끝내려면 이 창에서 Ctrl+C 를 누르세요.
"%PY%" server.py --port 8013
if errorlevel 1 pause
endlocal
