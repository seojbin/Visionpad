@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONPATH="
cd /d "%~dp0"
set "HCI_PYTHON="
where py >nul 2>&1
if errorlevel 1 goto try_python
py -3.12 -c "import struct; assert struct.calcsize('P') == 8" >nul 2>&1
if not errorlevel 1 (
  set "HCI_PYTHON=py -3.12"
  goto python_ready
)
py -3.11 -c "import struct; assert struct.calcsize('P') == 8" >nul 2>&1
if not errorlevel 1 (
  set "HCI_PYTHON=py -3.11"
  goto python_ready
)
:try_python
python -c "import sys,struct; assert sys.version_info[:2] in ((3,11),(3,12)) and struct.calcsize('P') == 8" >nul 2>&1
if not errorlevel 1 (
  set "HCI_PYTHON=python"
  goto python_ready
)
echo Install Python 3.12 or 3.11 64-bit, then run this file again.
pause
exit /b 1
:python_ready
%HCI_PYTHON% launcher\start.py %*
set "HCI_RESULT=%errorlevel%"
pause
exit /b %HCI_RESULT%
