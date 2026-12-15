@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ====================================================================
echo  EP03 泰拉瑞亚现实异常档案 #03 - 全资产 Windows 一键重建工具 (V3.0)
echo ====================================================================
echo.
cd /d "%~dp0"

REM 自动检测 Blender (保留用户预设的 BLENDER_EXE，若未设则自动查 PATH 和标准安装目录)
if not defined BLENDER_EXE (
    where blender >nul 2>nul
    if !errorlevel!==0 (
        set "BLENDER_EXE=blender"
    ) else (
        for %%V in (5.3 5.2 5.1 5.0 4.5 4.4 4.3 4.2) do (
            if exist "C:\Program Files\Blender Foundation\Blender %%V\blender.exe" (
                if "!BLENDER_EXE!"=="" set "BLENDER_EXE=C:\Program Files\Blender Foundation\Blender %%V\blender.exe"
            )
        )
        if "!BLENDER_EXE!"=="" (
            for /d %%D in ("C:\Program Files\Blender Foundation\Blender*") do (
                if exist "%%~fD\blender.exe" set "BLENDER_EXE=%%~fD\blender.exe"
            )
        )
    )
)

if "!BLENDER_EXE!"=="" (
    echo [错误] 未找到 blender.exe！
    echo 请先安装 Blender 4.2/5.0+，或通过环境变量设置：set BLENDER_EXE=你的blender.exe路径
    pause
    exit /b 1
)

echo [检测到 Blender] !BLENDER_EXE!
echo.

REM 用法：
REM   rebuild_win.bat              -> 重建全部 EP03 资产 (不渲染预览图，最快)
REM   rebuild_win.bat --render     -> 重建全部并渲染预览图
REM   rebuild_win.bat --boss       -> 仅重建 Boss + 小眼睛
REM   rebuild_win.bat --char       -> 仅重建老陈人物 + 道具 + 9套动作
REM   rebuild_win.bat --env        -> 仅重建三大环境场景
set "EXTRA_ARGS=--no-render"
set "MODE=ALL"
for %%A in (%*) do (
    if "%%~A"=="--render" set "EXTRA_ARGS="
    if "%%~A"=="--gifs"   set "EXTRA_ARGS=--gifs"
    if "%%~A"=="--boss"   set "MODE=BOSS"
    if "%%~A"=="--char"   set "MODE=CHAR"
    if "%%~A"=="--env"    set "MODE=ENV"
)

if "!MODE!"=="ALL"  goto :BUILD_BOSS
if "!MODE!"=="BOSS" goto :BUILD_BOSS
if "!MODE!"=="CHAR" goto :BUILD_CHAR
if "!MODE!"=="ENV"  goto :BUILD_ENV

:BUILD_BOSS
echo [1/4] 重建 Boss (克苏鲁之脑 P1/P2/Ghost) 与 小眼睛 (Creeper)...
"!BLENDER_EXE!" --background --python "%~dp0src\prop_boc_v1.py" -- %EXTRA_ARGS%
if !errorlevel! neq 0 goto :FAIL
copy /Y "%~dp0src\prop_boc_v1.py" "%~dp0..\..\shared-models\characters\prop_boc_v1.py" >nul
copy /Y "%~dp0models\boc_showcase.blend" "%~dp0..\..\shared-models\blends\asset_boc_v1_showcase.blend" >nul
if "!MODE!"=="BOSS" goto :DONE

:BUILD_CHAR
if exist "%~dp0src\build_laochen_and_props.py" (
    echo [2/4] 重建 EP03 核心道具包 (ep03_props_showcase.blend)...
    "!BLENDER_EXE!" --background --python "%~dp0src\build_laochen_and_props.py" -- %EXTRA_ARGS%
    if !errorlevel! neq 0 goto :FAIL
)
if exist "%~dp0src\build_laochen_from_opensource.py" (
    echo [3/4] 基于开源 Gas_Mask.fbx + 17 段 Mixamo 真实光学动捕重建老陈与动作库...
    "!BLENDER_EXE!" --background --python "%~dp0src\build_laochen_from_opensource.py" -- %EXTRA_ARGS%
    if !errorlevel! neq 0 goto :FAIL
)
if "!MODE!"=="CHAR" goto :DONE

:BUILD_ENV
if exist "%~dp0src\build_ep03_environments.py" (
    echo [4/4] 重建三大环境场景 (猩红溶洞 / 铁笼竖井 / 夜雨井架)...
    "!BLENDER_EXE!" --background --python "%~dp0src\build_ep03_environments.py" -- %EXTRA_ARGS%
    if !errorlevel! neq 0 goto :FAIL
)

:DONE
echo.
echo [完成] EP03 全套打包压缩 .blend 资产已就绪，双击即可直接在 Blender 预览！
pause
exit /b 0

:FAIL
echo.
echo [失败] 重建过程中出错，请查看上方报错信息。
pause
exit /b 1
