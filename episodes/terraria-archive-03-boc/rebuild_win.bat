@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ====================================================================
echo  EP03 泰拉瑞亚现实异常档案 #03 - 克苏鲁之脑 Windows 一键重建工具
echo ====================================================================
echo.
cd /d "%~dp0"

REM 自动检测 Blender (先查 PATH，再扫描标准安装目录，优先最新版本)
set "BLENDER_EXE="
where blender >nul 2>nul
if %errorlevel%==0 (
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

if "!BLENDER_EXE!"=="" (
    echo [错误] 未找到 blender.exe！
    echo 请先安装 Blender 4.2/5.0+，或通过环境变量设置：set BLENDER_EXE=你的blender.exe路径
    pause
    exit /b 1
)

echo [检测到 Blender] !BLENDER_EXE!
echo.

REM 默认使用 --no-render 秒级仅重建 boc_showcase.blend；传入 --render 则同时渲染 6 张预览图
set "EXTRA_ARGS=--no-render"
if "%~1"=="--render" set "EXTRA_ARGS="
if "%~1"=="--gifs" set "EXTRA_ARGS=--gifs"

"!BLENDER_EXE!" --background --python "%~dp0src\prop_boc_v1.py" -- %EXTRA_ARGS%
if %errorlevel% neq 0 (
    echo.
    echo [失败] 重建过程中出错，请查看上方报错信息。
    pause
    exit /b %errorlevel%
)

echo.
echo [完成] 已生成含打包贴图的 boc_showcase.blend（双击即可直接在 Blender 打开查看）！
echo        如需同时渲染 6 张预览图，请运行: rebuild_win.bat --render
pause
