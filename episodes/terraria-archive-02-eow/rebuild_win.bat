@echo off
chcp 65001 >nul
echo ====================================================================
echo  EP02 泰拉瑞亚现实异常档案 #02 - Windows 一键全资产与7镜头重建工具
echo ====================================================================
echo.
cd /d "%~dp0"

REM 自动检测 Python (python / py)
where python >nul 2>nul
if %errorlevel%==0 (
    set PY_CMD=python
) else (
    where py >nul 2>nul
    if %errorlevel%==0 (
        set PY_CMD=py -3
    ) else (
        echo [错误] 未找到 Python！请先安装 Python 3 或用 Blender 自带 Python 运行。
        pause
        exit /b 1
    )
)

REM 支持拖拽或命令行传参，例如: rebuild_win.bat --shots-only 或 rebuild_win.bat --shot 4 5
%PY_CMD% "%~dp0src\rebuild_ep02.py" %*
if %errorlevel% neq 0 (
    echo.
    echo [失败] 重建过程中出错，请查看上方报错信息。
    pause
    exit /b %errorlevel%
)

echo.
echo [完成] 所有 EP02 Blender 工程文件（含 shots\shot01..shot07_*.blend）已就绪！
pause
