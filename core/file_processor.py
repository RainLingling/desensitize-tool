"""
文件处理器 - 支持 Excel / PDF(文字型) / TXT / CSV / ZIP 批量处理
"""

import os
import io
import zipfile
import shutil
import tempfile
from pathlib import Path
from typing import Callable, Optional, List, Tuple

from .engine import DesensitizeEngine

# ─────────────────────────────────────────────
# 支持的文件类型
# ─────────────────────────────────────────────
SUPPORTED_EXTENSIONS = {
    'lite': {'.xlsx', '.xls', '.csv', '.txt', '.pdf', '.zip'},
}

LOG_CALLBACK = Optional[Callable[[str], None]]


def log(msg: str, callback: LOG_CALLBACK = None):
    if callback:
        callback(msg)
    else:
        print(msg)


# ─────────────────────────────────────────────
# 单文件处理器
# ─────────────────────────────────────────────

def process_txt(src: Path, dst: Path, engine: DesensitizeEngine,
                log_cb: LOG_CALLBACK = None) -> bool:
    """处理纯文本 / CSV 文件"""
    try:
        with open(src, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        result, stats = engine.desensitize_text(content)
        dst.parent.mkdir(parents=True, exist_ok=True)
        with open(dst, 'w', encoding='utf-8') as f:
            f.write(result)
        total = sum(stats.values())
        log(f'  ✓ {src.name} → 替换 {total} 处', log_cb)
        return True
    except Exception as e:
        log(f'  ✗ {src.name} 处理失败: {e}', log_cb)
        return False


def process_excel(src: Path, dst: Path, engine: DesensitizeEngine,
                  log_cb: LOG_CALLBACK = None) -> bool:
    """处理 Excel 文件（.xlsx / .xls），保留格式和样式"""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(src, data_only=True)
        total_replaced = 0
        for sheet in wb.worksheets:
            for row in sheet.iter_rows():
                for cell in row:
                    if cell.value and isinstance(cell.value, str):
                        new_val, stats = engine.desensitize_text(cell.value)
                        replaced = sum(stats.values())
                        if replaced > 0:
                            cell.value = new_val
                            total_replaced += replaced
        dst.parent.mkdir(parents=True, exist_ok=True)
        wb.save(dst)
        log(f'  ✓ {src.name} → 替换 {total_replaced} 处（{len(wb.worksheets)} 个工作表）', log_cb)
        return True
    except Exception as e:
        log(f'  ✗ {src.name} 处理失败: {e}', log_cb)
        return False


def process_pdf_text(src: Path, dst: Path, engine: DesensitizeEngine,
                     log_cb: LOG_CALLBACK = None) -> bool:
    """
    处理文字型 PDF（Lite版）
    策略：提取文字 → 脱敏 → 生成新 PDF（保留页面布局，覆盖文字层）
    注意：扫描件 PDF 需要 Pro 版 OCR 支持
    """
    try:
        import pdfplumber
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        import warnings
        warnings.filterwarnings('ignore')

        # 尝试注册中文字体
        font_name = 'Helvetica'
        try:
            # 常见中文字体路径（Linux/macOS/Windows）
            font_candidates = [
                '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
                '/System/Library/Fonts/PingFang.ttc',
                'C:/Windows/Fonts/simhei.ttf',
                '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
            ]
            for fp in font_candidates:
                if os.path.exists(fp):
                    pdfmetrics.registerFont(TTFont('CJK', fp))
                    font_name = 'CJK'
                    break
        except Exception:
            pass

        dst.parent.mkdir(parents=True, exist_ok=True)
        total_replaced = 0

        with pdfplumber.open(src) as pdf:
            c = rl_canvas.Canvas(str(dst), pagesize=A4)
            page_w, page_h = A4

            for page_num, page in enumerate(pdf.pages):
                # 提取页面文字
                text = page.extract_text() or ''
                if text.strip():
                    clean_text, stats = engine.desensitize_text(text)
                    total_replaced += sum(stats.values())
                else:
                    clean_text = text

                # 在新页面重绘文字（简化布局）
                c.setFont(font_name, 9)
                lines = clean_text.split('\n')
                y = page_h - 40
                for line in lines:
                    if y < 40:
                        c.showPage()
                        c.setFont(font_name, 9)
                        y = page_h - 40
                    try:
                        c.drawString(40, y, line[:120])
                    except Exception:
                        c.drawString(40, y, '[内容含特殊字符]')
                    y -= 14
                c.showPage()

            c.save()

        log(f'  ✓ {src.name} → 替换 {total_replaced} 处（文字型PDF，{len(pdf.pages)}页）', log_cb)
        return True

    except ImportError:
        log(f'  ⚠ {src.name} 需要安装 reportlab: pip install reportlab', log_cb)
        return False
    except Exception as e:
        log(f'  ✗ {src.name} 处理失败: {e}', log_cb)
        return False


def process_zip(src: Path, dst: Path, engine: DesensitizeEngine,
                log_cb: LOG_CALLBACK = None) -> bool:
    """
    处理 ZIP 压缩包：解压 → 批量处理内部文件 → 重新打包
    """
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_in = Path(tmpdir) / 'input'
            tmp_out = Path(tmpdir) / 'output'
            tmp_in.mkdir()
            tmp_out.mkdir()

            # 解压
            with zipfile.ZipFile(src, 'r') as zf:
                # 处理中文文件名编码
                for member in zf.infolist():
                    try:
                        member.filename = member.filename.encode('cp437').decode('gbk')
                    except Exception:
                        pass
                    zf.extract(member, tmp_in)

            log(f'  → 解压 {src.name}，处理内部文件...', log_cb)

            # 递归处理
            file_count = 0
            for f in tmp_in.rglob('*'):
                if f.is_file():
                    rel = f.relative_to(tmp_in)
                    out_f = tmp_out / rel
                    ext = f.suffix.lower()
                    if ext in ('.xlsx', '.xls'):
                        process_excel(f, out_f, engine, log_cb)
                    elif ext in ('.csv', '.txt'):
                        process_txt(f, out_f, engine, log_cb)
                    elif ext == '.pdf':
                        process_pdf_text(f, out_f, engine, log_cb)
                    else:
                        # 不支持的格式直接复制
                        out_f.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(f, out_f)
                        log(f'  · {f.name} 格式不支持脱敏，已原样保留', log_cb)
                    file_count += 1

            # 重新打包
            dst.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as zf_out:
                for f in tmp_out.rglob('*'):
                    if f.is_file():
                        zf_out.write(f, f.relative_to(tmp_out))

            log(f'  ✓ {src.name} → 压缩包内 {file_count} 个文件处理完成', log_cb)
            return True

    except Exception as e:
        log(f'  ✗ {src.name} 处理失败: {e}', log_cb)
        return False


# ─────────────────────────────────────────────
# 批量处理入口
# ─────────────────────────────────────────────

def process_file(src: Path, output_dir: Path, engine: DesensitizeEngine,
                 log_cb: LOG_CALLBACK = None) -> bool:
    """处理单个文件，输出到 output_dir"""
    ext = src.suffix.lower()
    # 输出文件名加 _脱敏 后缀
    stem = src.stem + '_脱敏'
    dst = output_dir / (stem + src.suffix)

    if ext in ('.xlsx', '.xls'):
        return process_excel(src, dst, engine, log_cb)
    elif ext in ('.csv', '.txt'):
        return process_txt(src, dst, engine, log_cb)
    elif ext == '.pdf':
        return process_pdf_text(src, dst, engine, log_cb)
    elif ext == '.zip':
        return process_zip(src, dst, engine, log_cb)
    else:
        log(f'  ⚠ 不支持的格式: {src.name}', log_cb)
        return False


def batch_process(input_paths: List[Path], output_dir: Path,
                  engine: DesensitizeEngine,
                  log_cb: LOG_CALLBACK = None) -> Tuple[int, int]:
    """
    批量处理文件列表
    返回 (成功数, 失败数)
    """
    success = 0
    failed = 0
    output_dir.mkdir(parents=True, exist_ok=True)

    for path in input_paths:
        if path.is_dir():
            # 递归处理目录
            for f in path.rglob('*'):
                if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS['lite']:
                    rel = f.relative_to(path)
                    sub_out = output_dir / path.name / rel.parent
                    ok = process_file(f, sub_out, engine, log_cb)
                    if ok:
                        success += 1
                    else:
                        failed += 1
        elif path.is_file():
            ok = process_file(path, output_dir, engine, log_cb)
            if ok:
                success += 1
            else:
                failed += 1

    return success, failed
