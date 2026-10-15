@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First create .venv and install dependencies. See README.md.
  pause
  exit /b 1
)
echo Open http://127.0.0.1:8766 and press Start Camera.
".venv\Scripts\python.exe" -m hand_input --config config.toml
pause
