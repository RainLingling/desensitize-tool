#!/usr/bin/env python3
"""
数据脱敏工具 - 主入口
支持 GUI 模式（默认）和命令行模式（--cli）
"""

import sys
import argparse
from pathlib import Path

# 确保模块路径正确（打包后也有效）
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys._MEIPASS)
else:
    BASE_DIR = Path(__file__).parent

sys.path.insert(0, str(BASE_DIR))


def run_gui():
    """启动 GUI 界面"""
    from gui.app import main
    main()


def run_cli(args):
    """命令行模式"""
    from core import DesensitizeEngine, batch_process

    input_paths = [Path(p) for p in args.input]
    output_dir = Path(args.output) if args.output else Path.cwd() / '脱敏结果'

    # 验证输入
    valid_paths = []
    for p in input_paths:
        if p.exists():
            valid_paths.append(p)
        else:
            print(f'⚠ 路径不存在，已跳过: {p}')

    if not valid_paths:
        print('❌ 没有有效的输入文件')
        sys.exit(1)

    engine = DesensitizeEngine(
        preserve_industry=not args.no_industry,
        mask_char=args.mask_char or '*'
    )

    print(f'数据脱敏工具 Lite v1.0.0')
    print(f'{"─" * 50}')
    print(f'输入: {[str(p) for p in valid_paths]}')
    print(f'输出: {output_dir}')
    print(f'保留行业特征: {not args.no_industry}')
    print(f'{"─" * 50}')

    success, failed = batch_process(
        valid_paths, output_dir, engine,
        log_cb=print
    )

    print(f'{"─" * 50}')
    print(f'✅ 完成！成功: {success}  失败: {failed}')
    print(engine.get_summary())


def main():
    parser = argparse.ArgumentParser(
        description='数据脱敏工具 - 金融文件一键脱敏（本地离线）',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例：
  # GUI 模式（默认，双击运行）
  desensitize

  # 命令行：处理单个文件
  desensitize --cli --input 财务报表.xlsx --output ./脱敏结果

  # 命令行：处理整个文件夹
  desensitize --cli --input ./原始文件/ --output ./脱敏结果

  # 命令行：处理 ZIP 压缩包，不保留行业特征
  desensitize --cli --input 材料.zip --no-industry
        """
    )

    parser.add_argument('--cli', action='store_true',
                        help='使用命令行模式（默认为 GUI 模式）')
    parser.add_argument('--input', '-i', nargs='+', metavar='PATH',
                        help='输入文件或目录路径（支持多个）')
    parser.add_argument('--output', '-o', metavar='DIR',
                        help='输出目录（默认：当前目录/脱敏结果）')
    parser.add_argument('--no-industry', action='store_true',
                        help='不保留行业特征（统一替换为"某公司"）')
    parser.add_argument('--mask-char', default='*', metavar='CHAR',
                        help='遮蔽字符（默认：*）')
    parser.add_argument('--version', '-v', action='version',
                        version='数据脱敏工具 Lite v1.0.0')

    args = parser.parse_args()

    if args.cli:
        if not args.input:
            parser.error('命令行模式需要指定 --input 参数')
        run_cli(args)
    else:
        run_gui()


if __name__ == '__main__':
    main()
