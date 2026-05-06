@echo off
echo ============================================
echo  数据脱敏工具 - Windows 本地打包脚本
echo ============================================
echo.

:: 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.9+
    echo 下载地址：https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/3] 安装依赖...
pip install pyinstaller openpyxl pdfplumber --quiet
if errorlevel 1 (
    echo [错误] 依赖安装失败
    pause
    exit /b 1
)

echo [2/3] 开始打包（约 2-5 分钟）...
pyinstaller --onefile --windowed --name desensitize-lite-windows ^
    --hidden-import tkinter ^
    --hidden-import tkinter.ttk ^
    --hidden-import openpyxl ^
    --hidden-import pdfplumber ^
    --hidden-import pdfminer ^
    --hidden-import pdfminer.high_level ^
    main.py

if errorlevel 1 (
    echo [错误] 打包失败，请查看上方错误信息
    pause
    exit /b 1
)

echo [3/3] 打包完成！
echo.
echo 可执行文件位置：dist\desensitize-lite-windows.exe
echo.
explorer dist
pause
