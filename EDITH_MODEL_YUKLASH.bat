@echo off
title ABROR AI v7.0 - EDITH vision model
echo Optional local vision model: moondream:1.8b (about 1.7 GB).
echo Internet and free disk space are required.
choice /C YN /M "Download model"
if errorlevel 2 exit /b
ollama pull moondream:1.8b
if errorlevel 1 echo Download failed. Check Ollama and internet.
pause
