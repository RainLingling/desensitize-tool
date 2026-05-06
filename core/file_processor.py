"""
文件处理器 - 支持 Excel / PDF(文字型) / TXT / CSV / ZIP 批量处理
v1.1.0 - 修复ZIP内文件错误统计，增加日志文件持久化，改善错误提示
"""

import os
import zipfile
import shutil
import tempfile
import traceback
from pathlib import Path
from datetime import datetime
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
    """处理纯文本 / CSV 文件，自动检测编码"""
    try:
        content = None
        for enc in ('utf-8', 'utf-8-sig', 'gbk', 'gb2312', 'big5'):
            try:
                with open(src, 'r', encoding=enc, errors='strict') as f:
                    content = f.read()
                break
            except (UnicodeDecodeError, LookupError):
                continue
        if content is None:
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
        log(f'  ✗ {src.name} 处理失败: {type(e).__name__}: {e}', log_cb)
        return False


def process_excel(src: Path, dst: Path, engine: DesensitizeEngine,
                  log_cb: LOG_CALLBACK = None) -> bool:
    """处理 Excel 文件（.xlsx / .xls），保留格式和样式"""
    ext = src.suffix.lower()

    # ── 旧版 .xls 格式（Excel 97-2003），用 xlrd 读取后转存为 xlsx ──
    if ext == '.xls':
        try:
            import xlrd
            import openpyxl
            wb_old = xlrd.open_workbook(str(src))
            wb_new = openpyxl.Workbook()
            wb_new.remove(wb_new.active)  # 删除默认空sheet
            total_replaced = 0
            for sheet_idx in range(wb_old.nsheets):
                ws_old = wb_old.sheet_by_index(sheet_idx)
                ws_new = wb_new.create_sheet(title=ws_old.name)
                for row_idx in range(ws_old.nrows):
                    for col_idx in range(ws_old.ncols):
                        cell = ws_old.cell(row_idx, col_idx)
                        val = cell.value
                        if isinstance(val, str) and val.strip():
                            new_val, stats = engine.desensitize_text(val)
                            replaced = sum(stats.values())
                            if replaced > 0:
                                val = new_val
                                total_replaced += replaced
                        ws_new.cell(row=row_idx + 1, column=col_idx + 1, value=val)
            # 输出为 .xlsx（即使原来是 .xls）
            dst_xlsx = dst.with_suffix('.xlsx')
            dst_xlsx.parent.mkdir(parents=True, exist_ok=True)
            wb_new.save(dst_xlsx)
            log(f'  ✓ {src.name} → 替换 {total_replaced} 处（已转换为xlsx，{wb_old.nsheets} 个工作表）', log_cb)
            return True
        except ImportError:
            log(f'  ✗ {src.name} 缺少xlrd库，请联系开发者更新工具', log_cb)
            return False
        except Exception as e:
            log(f'  ✗ {src.name} 处理失败: {type(e).__name__}: {e}', log_cb)
            return False

    # ── 新版 .xlsx 格式，用 openpyxl 处理 ──
    try:
        import openpyxl

        # 预验证 xlsx 文件结构（xlsx 本质是 ZIP）
        try:
            with zipfile.ZipFile(src, 'r') as zf:
                names = zf.namelist()
                if '[Content_Types].xml' not in names:
                    log(f'  ✗ {src.name} 文件损坏：不是有效的xlsx格式', log_cb)
                    return False
        except zipfile.BadZipFile:
            log(f'  ✗ {src.name} 文件损坏：无法打开，请用Excel重新另存为.xlsx格式', log_cb)
            return False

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
        log(f'  ✗ {src.name} 处理失败: {type(e).__name__}: {e}', log_cb)
        return False


def process_pdf_text(src: Path, dst: Path, engine: DesensitizeEngine,
                     log_cb: LOG_CALLBACK = None) -> bool:
    """
    处理文字型 PDF（Lite版）
    策略：提取文字 → 脱敏 → 生成新 PDF
    注意：扫描件 PDF 需要 Pro 版 OCR 支持
    """
    try:
        import pdfplumber
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        import warnings
        warnings.filterwarnings('ignore')

        # 尝试注册中文字体
        font_name = 'Helvetica'
        try:
            font_candidates = [
                '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
                '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
                'C:/Windows/Fonts/msyh.ttc',
                'C:/Windows/Fonts/simhei.ttf',
                '/Library/Fonts/Arial Unicode.ttf',
                '/System/Library/Fonts/PingFang.ttc',
            ]
            for fp in font_candidates:
                if os.path.exists(fp):
                    pdfmetrics.registerFont(TTFont('ChineseFont', fp))
                    font_name = 'ChineseFont'
                    break
        except Exception:
            pass

        with pdfplumber.open(src) as pdf:
            if len(pdf.pages) == 0:
                log(f'  ⚠ {src.name} 是空PDF，跳过', log_cb)
                return False

            # 检查是否是扫描件（无文字层）
            sample_text = ''
            for page in pdf.pages[:3]:
                sample_text += (page.extract_text() or '')
            if not sample_text.strip():
                log(f'  ⚠ {src.name} 疑似扫描件PDF（无文字层），Lite版不支持', log_cb)
                log(f'    → 提示：请使用Pro版（支持OCR扫描件）', log_cb)
                return False

            dst.parent.mkdir(parents=True, exist_ok=True)
            c = rl_canvas.Canvas(str(dst))

            for page in pdf.pages:
                page_w = float(page.width)
                page_h = float(page.height)
                c.setPageSize((page_w, page_h))

                text = page.extract_text() or ''
                if text.strip():
                    clean_text, stats = engine.desensitize_text(text)
                else:
                    clean_text = text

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

        log(f'  ✓ {src.name} → 脱敏完成（{len(pdf.pages)} 页）', log_cb)
        return True

    except ImportError as e:
        missing = 'pdfplumber' if 'pdfplumber' in str(e) else 'reportlab'
        log(f'  ⚠ {src.name} 缺少依赖库: pip install {missing}', log_cb)
        return False
    except Exception as e:
        log(f'  ✗ {src.name} 处理失败: {type(e).__name__}: {e}', log_cb)
        return False


def process_zip(src: Path, dst: Path, engine: DesensitizeEngine,
                log_cb: LOG_CALLBACK = None) -> Tuple[bool, int, int]:
    """
    处理 ZIP 压缩包：解压 → 批量处理内部文件 → 重新打包
    返回 (整体成功, 内部成功数, 内部失败数)
    """
    inner_success = 0
    inner_failed = 0
    try:
        # 验证ZIP文件
        if not zipfile.is_zipfile(src):
            log(f'  ✗ {src.name} 不是有效的ZIP文件', log_cb)
            return False, 0, 1

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_in = Path(tmpdir) / 'input'
            tmp_out = Path(tmpdir) / 'output'
            tmp_in.mkdir()
            tmp_out.mkdir()

            # 解压，处理中文文件名编码
            with zipfile.ZipFile(src, 'r') as zf:
                for member in zf.infolist():
                    try:
                        decoded = member.filename.encode('cp437').decode('gbk')
                        member.filename = decoded
                    except Exception:
                        pass
                    try:
                        zf.extract(member, tmp_in)
                    except Exception as e:
                        log(f'  ⚠ 解压 {member.filename} 失败: {e}', log_cb)

            all_files = [f for f in tmp_in.rglob('*') if f.is_file()]
            log(f'  → 解压 {src.name}，共 {len(all_files)} 个文件，开始处理...', log_cb)

            for f in all_files:
                rel = f.relative_to(tmp_in)
                out_f = tmp_out / rel
                ext = f.suffix.lower()

                if ext in ('.xlsx', '.xls'):
                    ok = process_excel(f, out_f, engine, log_cb)
                elif ext in ('.csv', '.txt'):
                    ok = process_txt(f, out_f, engine, log_cb)
                elif ext == '.pdf':
                    ok = process_pdf_text(f, out_f, engine, log_cb)
                else:
                    # 不支持的格式直接复制（保留原文件）
                    out_f.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, out_f)
                    log(f'  · {f.name} 格式不支持脱敏，已原样保留', log_cb)
                    ok = True

                if ok:
                    inner_success += 1
                else:
                    inner_failed += 1
                    # 失败的文件也复制原文件到输出，避免数据丢失
                    try:
                        out_f.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(f, out_f)
                        log(f'    → 已保留原始文件（未脱敏）', log_cb)
                    except Exception:
                        pass

            # 重新打包
            dst.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as zf_out:
                for f in tmp_out.rglob('*'):
                    if f.is_file():
                        zf_out.write(f, f.relative_to(tmp_out))

            status = '✓' if inner_failed == 0 else '⚠'
            log(f'  {status} {src.name} → 成功 {inner_success} 个，失败 {inner_failed} 个', log_cb)
            return True, inner_success, inner_failed

    except Exception as e:
        log(f'  ✗ {src.name} 处理失败: {type(e).__name__}: {e}', log_cb)
        log(f'    详细: {traceback.format_exc().splitlines()[-1]}', log_cb)
        return False, 0, 1


# ─────────────────────────────────────────────
# 批量处理入口
# ─────────────────────────────────────────────

def process_file(src: Path, output_dir: Path, engine: DesensitizeEngine,
                 log_cb: LOG_CALLBACK = None) -> Tuple[bool, int, int]:
    """
    处理单个文件，输出到 output_dir
    返回 (整体成功, 成功数, 失败数)
    """
    ext = src.suffix.lower()
    stem = src.stem + '_脱敏'
    dst = output_dir / (stem + src.suffix)

    if ext in ('.xlsx', '.xls'):
        ok = process_excel(src, dst, engine, log_cb)
        return ok, (1 if ok else 0), (0 if ok else 1)
    elif ext in ('.csv', '.txt'):
        ok = process_txt(src, dst, engine, log_cb)
        return ok, (1 if ok else 0), (0 if ok else 1)
    elif ext == '.pdf':
        ok = process_pdf_text(src, dst, engine, log_cb)
        return ok, (1 if ok else 0), (0 if ok else 1)
    elif ext == '.zip':
        return process_zip(src, dst, engine, log_cb)
    else:
        log(f'  ⚠ 不支持的格式: {src.name}', log_cb)
        return False, 0, 1


def batch_process(input_paths: List[Path], output_dir: Path,
                  engine: DesensitizeEngine,
                  log_cb: LOG_CALLBACK = None,
                  log_file: Optional[Path] = None) -> Tuple[int, int]:
    """
    批量处理文件列表
    返回 (成功数, 失败数)

    log_file: 可选，指定日志文件路径；None 时自动在 output_dir 生成
    """
    success = 0
    failed = 0
    output_dir.mkdir(parents=True, exist_ok=True)

    # 设置日志文件路径
    if log_file is None:
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        log_file = output_dir / f'脱敏日志_{ts}.txt'

    log_lines: List[str] = []

    def dual_log(msg: str):
        """同时输出到回调和日志缓冲"""
        log_lines.append(msg)
        if log_cb:
            log_cb(msg)

    dual_log(f'数据脱敏工具 Lite v1.1.0')
    dual_log(f'开始时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    dual_log(f'输出目录: {output_dir}')
    dual_log(f'待处理: {len(input_paths)} 个路径')
    dual_log('─' * 50)

    for path in input_paths:
        if path.is_dir():
            dual_log(f'\n📁 处理目录: {path.name}')
            for f in sorted(path.rglob('*')):
                if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS['lite']:
                    rel = f.relative_to(path)
                    sub_out = output_dir / path.name / rel.parent
                    ok, s, fa = process_file(f, sub_out, engine, dual_log)
                    success += s
                    failed += fa
        elif path.is_file():
            dual_log(f'\n📄 处理文件: {path.name}')
            ok, s, fa = process_file(path, output_dir, engine, dual_log)
            success += s
            failed += fa

    dual_log('\n' + '─' * 50)
    dual_log(f'完成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    dual_log(f'处理结果: 成功 {success} 个，失败 {failed} 个')
    dual_log(engine.get_summary())

    # 写入日志文件
    try:
        with open(log_file, 'w', encoding='utf-8') as f:
            f.write('\n'.join(log_lines))
        if log_cb:
            log_cb(f'\n📋 日志已保存至: {log_file}')
    except Exception as e:
        if log_cb:
            log_cb(f'  ⚠ 日志保存失败: {e}')

    return success, failed
