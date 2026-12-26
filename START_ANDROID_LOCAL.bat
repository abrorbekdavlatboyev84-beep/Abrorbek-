@echo off
setlocal
cd /d "%~dp0"
if not exist ".voiceenv\Scripts\python.exe" (
 echo Run SETUP_ANDROID_VOICE.bat first.
 pause
 exit /b 1
)
echo Close previous ABROR AI windows. Keep this terminal open.
".voiceenv\Scripts\python.exe" source\main.py --mobile
pause
