@echo off
setlocal
cd /d "%~dp0"
title ABROR AI v7.0
where python >nul 2>&1
if not errorlevel 1 (
 python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
 if not errorlevel 1 goto runpython
)
where py >nul 2>&1
if not errorlevel 1 (
 py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
 if not errorlevel 1 goto runpy
)
echo Python 3.10+ is required: https://www.python.org/downloads/windows/
pause
exit /b 1
:runpython
python source\main.py %*
goto finish
:runpy
py -3 source\main.py %*
:finish
if errorlevel 1 pause
