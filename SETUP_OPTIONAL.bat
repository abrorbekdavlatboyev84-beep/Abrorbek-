@echo off
setlocal
cd /d "%~dp0"
title ABROR AI v7.0 - Optional voice and Unicode PDF
echo Optional packages: edge-tts for Madina voice and ReportLab for Unicode PDF.
echo Internet required. Basic chat, Office files and Latin PDF work without these.
choice /C YN /M "Install optional packages"
if errorlevel 2 exit /b
where python >nul 2>&1
if errorlevel 1 goto usepy
python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1
if errorlevel 1 goto usepy
set "PY=python"
goto install
:usepy
set "PY=py -3"
:install
%PY% -m pip install edge-tts
if errorlevel 1 (
 echo Madina package installation failed. Check internet and Python.
) else (
 echo Madina voice package is ready.
)
%PY% -m pip install reportlab
if errorlevel 1 (
 echo Unicode PDF add-on unavailable. Basic Latin-script PDF still works.
) else (
 echo Unicode PDF add-on is ready.
)
echo Restart ABROR AI after setup.
pause
