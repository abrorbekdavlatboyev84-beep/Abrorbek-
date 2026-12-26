@echo off
setlocal
cd /d "%~dp0"
title ABROR AI 7 - Local Android speech
echo Install Python 3.12 x64 from python.org if py -3.12 is unavailable.
echo This installs faster-whisper in a separate virtual environment and downloads a small multilingual speech model.
choice /C YN /M "Continue (internet required)"
if errorlevel 2 exit /b
py -3.12 -m venv .voiceenv
if errorlevel 1 goto fail
".voiceenv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail
".voiceenv\Scripts\python.exe" -m pip install faster-whisper edge-tts
if errorlevel 1 goto fail
".voiceenv\Scripts\python.exe" source\local_stt.py
if errorlevel 1 goto fail
echo READY. Use START_ANDROID_LOCAL.bat
pause
exit /b 0
:fail
echo Setup failed. Check Python 3.12 x64, Internet and free disk space.
pause
exit /b 1
