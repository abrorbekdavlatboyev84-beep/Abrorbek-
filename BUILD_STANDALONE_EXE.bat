@echo off
setlocal
cd /d "%~dp0source"
title ABROR AI v7.0 - Standalone Windows build
echo Build a single Windows EXE on your own computer.
echo Python is needed for building, not for running the resulting EXE.
echo Ollama and a local model are still required for AI.
echo New unsigned EXEs may trigger Windows security reputation checks.
choice /C YN /M "Install build dependencies and generate EXE"
if errorlevel 2 exit /b
where python >nul 2>&1
if errorlevel 1 goto usepy
python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto usepy
set "PY=python"
goto build
:usepy
set "PY=py -3"
:build
%PY% -m pip install --upgrade "pyinstaller>=6.16" edge-tts
if errorlevel 1 goto fail
set "PDFARG="
%PY% -m pip install reportlab
%PY% -c "import reportlab" >nul 2>&1
if not errorlevel 1 set "PDFARG=--collect-all reportlab"
%PY% -m PyInstaller --noconfirm --clean --onefile --console --name ABROR_AI_v7 --add-data "interface.html;." --add-data "mobile.html;." --add-data "mobile.webmanifest;." --add-data "mobile_sw.js;." --add-data "mobile_192.png;." --add-data "mobile_512.png;." --collect-all pypdf --collect-all edge_tts %PDFARG% --distpath "..\dist" main.py
if errorlevel 1 goto fail
if not exist "..\dist\ABROR_AI_v7.exe" goto fail
echo.
echo SUCCESS: dist\ABROR_AI_v7.exe
echo The EXE bundles Python. Do not disable Windows security to run it.
pause
exit /b 0
:fail
echo Build failed. START_V7.bat remains available.
pause
exit /b 1
