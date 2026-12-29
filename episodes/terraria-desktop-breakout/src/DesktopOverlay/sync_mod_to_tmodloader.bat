@echo off
chcp 65001 >nul
set "SRC=%~dp0..\TerrariaChaosLab"
set "DST=%USERPROFILE%\Documents\My Games\Terraria\tModLoader\ModSources\TerrariaChaosLab"

echo ================================================================
echo  Syncing TerrariaChaosLab -> tModLoader ModSources
echo    SRC: %SRC%
echo    DST: %DST%
echo ================================================================

if not exist "%DST%" mkdir "%DST%"
robocopy "%SRC%" "%DST%" /MIR /XD bin obj .vs /XF *.user
if %errorlevel% geq 8 (
    echo [ERROR] Sync failed with code %errorlevel%!
    pause
    exit /b %errorlevel%
)

echo.
echo [OK] Sync complete!
echo Now open tModLoader -> Workshop -> Develop Mods -> TerrariaChaosLab -> Build + Reload!
pause
