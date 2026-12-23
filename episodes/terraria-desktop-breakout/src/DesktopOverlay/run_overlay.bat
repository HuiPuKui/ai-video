@echo off
cd /d "%~dp0"
taskkill /F /IM DesktopOverlay.exe >nul 2>&1
echo Starting Terraria Desktop Breakout Overlay...
start "" "%~dp0bin\Release\net8.0-windows\DesktopOverlay.exe"
