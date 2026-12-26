@echo off
setlocal
title ABROR AI v7 - Private Tailscale connection
set "TS=tailscale.exe"
where tailscale.exe >nul 2>&1
if not errorlevel 1 goto ready
if exist "%ProgramFiles%\Tailscale\tailscale.exe" (
 set "TS=%ProgramFiles%\Tailscale\tailscale.exe"
 goto ready
)
echo Install Tailscale from https://tailscale.com/download
pause
exit /b 1
:ready
echo Start START_PHONE.bat first. Keep its terminal open.
echo Private Tailscale Serve only - NEVER Funnel or public port forwarding.
echo Verify port 8443 is not already used:
"%TS%" serve status
echo This command uses private HTTPS port 8443 while this terminal is running.
choice /C YN /M "Start private HTTPS on unused port 8443"
if errorlevel 2 exit /b
"%TS%" serve --https=8443 8765
pause
