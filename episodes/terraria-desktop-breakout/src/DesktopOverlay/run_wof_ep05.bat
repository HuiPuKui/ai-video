@echo off
cd /d "%~dp0"
taskkill /IM DesktopOverlay.exe >nul 2>&1
if %errorlevel%==0 timeout /t 1 /nobreak >nul
taskkill /F /IM DesktopOverlay.exe >nul 2>&1
echo Starting EP05 Wall of Flesh (血肉墙) Desktop Breakout Overlay...
start "" "%~dp0bin\Release\net8.0-windows\DesktopOverlay.exe" --wof
