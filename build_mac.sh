#!/bin/bash
echo "============================================"
echo " 数据脱敏工具 - macOS 本地打包脚本"
echo "============================================"
echo ""

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "[错误] 未找到 Python3，请先安装"
    echo "推荐使用 Homebrew：brew install python"
    exit 1
fi

echo "[1/3] 安装依赖..."
pip3 install pyinstaller openpyxl pdfplumber --quiet
if [ $? -ne 0 ]; then
    echo "[错误] 依赖安装失败"
    exit 1
fi

echo "[2/3] 开始打包（约 3-8 分钟）..."
pyinstaller --onefile --windowed --name desensitize-lite-macos \
    --hidden-import tkinter \
    --hidden-import tkinter.ttk \
    --hidden-import openpyxl \
    --hidden-import pdfplumber \
    --hidden-import pdfminer \
    --hidden-import pdfminer.high_level \
    main.py

if [ $? -ne 0 ]; then
    echo "[错误] 打包失败，请查看上方错误信息"
    exit 1
fi

echo "[3/3] 打包完成！"
echo ""
echo "可执行文件位置：dist/desensitize-lite-macos"
echo ""
echo "首次运行说明："
echo "  1. 右键点击文件 → 打开（绕过 Gatekeeper）"
echo "  2. 或在终端运行：chmod +x dist/desensitize-lite-macos && ./dist/desensitize-lite-macos"
echo ""
open dist/
