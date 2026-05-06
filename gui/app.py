"""
数据脱敏工具 - GUI 主界面（Lite 版）
支持：拖拽文件/文件夹、一键脱敏、实时日志、统计报告
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime

# 确保能找到 core 模块
sys.path.insert(0, str(Path(__file__).parent.parent))
from core import DesensitizeEngine, batch_process


# ─────────────────────────────────────────────
# 颜色主题
# ─────────────────────────────────────────────
COLORS = {
    'bg': '#0F172A',           # 深海军蓝背景
    'surface': '#1E293B',      # 卡片背景
    'surface2': '#334155',     # 次级背景
    'border': '#475569',       # 边框
    'primary': '#10B981',      # 绿色主色
    'primary_dark': '#059669', # 深绿
    'danger': '#EF4444',       # 红色
    'warning': '#F59E0B',      # 橙色
    'text': '#F1F5F9',         # 主文字
    'text_muted': '#94A3B8',   # 次要文字
    'text_dim': '#64748B',     # 暗淡文字
    'success': '#4ADE80',      # 成功绿
    'log_bg': '#0A0F1E',       # 日志背景
}

VERSION = "Lite v1.1.0"
APP_NAME = "数据脱敏工具"
SUBTITLE = "金融文件一键脱敏 · 本地离线 · 零数据上传"


class DesensitizeApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"{APP_NAME} {VERSION}")
        self.root.geometry("900x680")
        self.root.minsize(800, 600)
        self.root.configure(bg=COLORS['bg'])

        # 状态变量
        self.input_paths: list[Path] = []
        self.output_dir: Path = Path.home() / 'Desktop' / '脱敏结果'
        self.is_processing = False
        self.engine = DesensitizeEngine(preserve_industry=True)

        self._build_ui()
        self._bind_drop()

    # ─────────────────────────────────────────────
    # UI 构建
    # ─────────────────────────────────────────────

    def _build_ui(self):
        # ── 顶部标题栏 ──
        header = tk.Frame(self.root, bg=COLORS['surface'], height=72)
        header.pack(fill='x', side='top')
        header.pack_propagate(False)

        # 左侧标题
        title_frame = tk.Frame(header, bg=COLORS['surface'])
        title_frame.pack(side='left', padx=24, pady=0, fill='y')

        # 绿色竖线装饰
        accent_bar = tk.Frame(title_frame, bg=COLORS['primary'], width=4)
        accent_bar.pack(side='left', fill='y', pady=12)

        title_text_frame = tk.Frame(title_frame, bg=COLORS['surface'])
        title_text_frame.pack(side='left', padx=12, fill='y', pady=8)

        tk.Label(title_text_frame, text=APP_NAME, font=('Microsoft YaHei', 16, 'bold'),
                 bg=COLORS['surface'], fg=COLORS['text']).pack(anchor='w')
        tk.Label(title_text_frame, text=SUBTITLE, font=('Microsoft YaHei', 9),
                 bg=COLORS['surface'], fg=COLORS['text_muted']).pack(anchor='w')

        # 右侧版本标签
        version_frame = tk.Frame(header, bg=COLORS['surface'])
        version_frame.pack(side='right', padx=24, fill='y')

        ver_badge = tk.Label(version_frame, text=f' {VERSION} ',
                             font=('Consolas', 9, 'bold'),
                             bg=COLORS['primary'], fg='white',
                             padx=8, pady=3)
        ver_badge.pack(side='right', pady=20)

        tk.Label(version_frame, text='🔒 完全离线运行',
                 font=('Microsoft YaHei', 9),
                 bg=COLORS['surface'], fg=COLORS['primary']).pack(side='right', padx=12, pady=20)

        # ── 主内容区 ──
        main = tk.Frame(self.root, bg=COLORS['bg'])
        main.pack(fill='both', expand=True, padx=16, pady=12)

        # 左侧面板（文件区 + 设置）
        left = tk.Frame(main, bg=COLORS['bg'])
        left.pack(side='left', fill='both', expand=True, padx=(0, 8))

        # 右侧面板（日志）
        right = tk.Frame(main, bg=COLORS['bg'], width=320)
        right.pack(side='right', fill='both')
        right.pack_propagate(False)

        self._build_drop_zone(left)
        self._build_file_list(left)
        self._build_settings(left)
        self._build_action_bar(left)
        self._build_log_panel(right)

        # ── 底部状态栏 ──
        self._build_status_bar()

    def _build_drop_zone(self, parent):
        """拖拽区域"""
        zone_frame = tk.Frame(parent, bg=COLORS['surface'], bd=0)
        zone_frame.pack(fill='x', pady=(0, 8))

        # 内部虚线框效果（用Canvas模拟）
        self.drop_canvas = tk.Canvas(zone_frame, height=100,
                                     bg=COLORS['surface'], bd=0, highlightthickness=0)
        self.drop_canvas.pack(fill='x', padx=2, pady=2)

        self._draw_drop_zone(idle=True)

        # 点击选择文件
        self.drop_canvas.bind('<Button-1>', lambda e: self._select_files())
        self.drop_canvas.bind('<Enter>', lambda e: self._draw_drop_zone(hover=True))
        self.drop_canvas.bind('<Leave>', lambda e: self._draw_drop_zone(idle=True))

    def _draw_drop_zone(self, idle=False, hover=False, active=False):
        c = self.drop_canvas
        c.delete('all')
        w = c.winfo_reqwidth() or 560
        h = 100

        border_color = COLORS['primary'] if hover or active else COLORS['border']
        bg_color = '#1A2744' if hover else COLORS['surface']

        # 背景
        c.create_rectangle(2, 2, w - 2, h - 2, fill=bg_color, outline=border_color,
                            width=2, dash=(6, 4) if idle or hover else ())

        # 图标 + 文字
        icon = '📂' if hover else '📁'
        c.create_text(w // 2, 36, text=icon, font=('', 20), fill=COLORS['primary'])
        c.create_text(w // 2, 64, text='点击选择文件 / 文件夹，或将文件拖拽到此处',
                      font=('Microsoft YaHei', 10), fill=COLORS['text_muted'])
        c.create_text(w // 2, 82, text='支持：.xlsx  .xls  .csv  .txt  .pdf  .zip',
                      font=('Consolas', 8), fill=COLORS['text_dim'])

    def _build_file_list(self, parent):
        """已选文件列表"""
        list_frame = tk.Frame(parent, bg=COLORS['surface'])
        list_frame.pack(fill='both', expand=True, pady=(0, 8))

        # 标题行
        header = tk.Frame(list_frame, bg=COLORS['surface2'])
        header.pack(fill='x')
        tk.Label(header, text='待处理文件', font=('Microsoft YaHei', 10, 'bold'),
                 bg=COLORS['surface2'], fg=COLORS['text'], padx=12, pady=6).pack(side='left')
        self.file_count_label = tk.Label(header, text='0 个文件',
                                          font=('Microsoft YaHei', 9),
                                          bg=COLORS['surface2'], fg=COLORS['text_muted'])
        self.file_count_label.pack(side='left', padx=4)

        # 清空按钮
        clear_btn = tk.Label(header, text='清空 ✕', font=('Microsoft YaHei', 9),
                              bg=COLORS['surface2'], fg=COLORS['danger'],
                              cursor='hand2', padx=12)
        clear_btn.pack(side='right', pady=4)
        clear_btn.bind('<Button-1>', lambda e: self._clear_files())

        # 列表框
        list_container = tk.Frame(list_frame, bg=COLORS['log_bg'])
        list_container.pack(fill='both', expand=True)

        scrollbar = tk.Scrollbar(list_container, bg=COLORS['surface2'])
        scrollbar.pack(side='right', fill='y')

        self.file_listbox = tk.Listbox(list_container,
                                        bg=COLORS['log_bg'], fg=COLORS['text'],
                                        selectbackground=COLORS['surface2'],
                                        font=('Consolas', 9),
                                        bd=0, highlightthickness=0,
                                        yscrollcommand=scrollbar.set)
        self.file_listbox.pack(fill='both', expand=True, padx=4, pady=4)
        scrollbar.config(command=self.file_listbox.yview)

    def _build_settings(self, parent):
        """设置区域"""
        settings_frame = tk.Frame(parent, bg=COLORS['surface'])
        settings_frame.pack(fill='x', pady=(0, 8))

        tk.Label(settings_frame, text='输出设置', font=('Microsoft YaHei', 10, 'bold'),
                 bg=COLORS['surface2'], fg=COLORS['text'],
                 padx=12, pady=6).pack(fill='x')

        inner = tk.Frame(settings_frame, bg=COLORS['surface'])
        inner.pack(fill='x', padx=12, pady=8)

        # 输出目录
        tk.Label(inner, text='输出目录：', font=('Microsoft YaHei', 9),
                 bg=COLORS['surface'], fg=COLORS['text_muted']).grid(row=0, column=0, sticky='w')

        self.output_var = tk.StringVar(value=str(self.output_dir))
        output_entry = tk.Entry(inner, textvariable=self.output_var,
                                font=('Consolas', 9),
                                bg=COLORS['log_bg'], fg=COLORS['text'],
                                insertbackground=COLORS['text'],
                                bd=1, relief='flat', width=40)
        output_entry.grid(row=0, column=1, padx=(8, 4), sticky='ew')

        browse_btn = tk.Button(inner, text='浏览',
                               font=('Microsoft YaHei', 9),
                               bg=COLORS['surface2'], fg=COLORS['text'],
                               activebackground=COLORS['border'],
                               bd=0, padx=10, cursor='hand2',
                               command=self._select_output_dir)
        browse_btn.grid(row=0, column=2, padx=(0, 0))

        # 选项
        options_frame = tk.Frame(inner, bg=COLORS['surface'])
        options_frame.grid(row=1, column=0, columnspan=3, sticky='w', pady=(8, 0))

        self.preserve_industry_var = tk.BooleanVar(value=True)
        tk.Checkbutton(options_frame, text='保留行业特征（某科技公司 而非 某公司）',
                       variable=self.preserve_industry_var,
                       font=('Microsoft YaHei', 9),
                       bg=COLORS['surface'], fg=COLORS['text'],
                       selectcolor=COLORS['surface2'],
                       activebackground=COLORS['surface'],
                       activeforeground=COLORS['text']).pack(side='left')

        inner.columnconfigure(1, weight=1)

    def _build_action_bar(self, parent):
        """操作按钮区"""
        action_frame = tk.Frame(parent, bg=COLORS['bg'])
        action_frame.pack(fill='x', pady=(0, 4))

        # 进度条
        self.progress_var = tk.DoubleVar(value=0)
        style = ttk.Style()
        style.theme_use('default')
        style.configure('Green.Horizontal.TProgressbar',
                         troughcolor=COLORS['surface'],
                         background=COLORS['primary'],
                         borderwidth=0)
        self.progress_bar = ttk.Progressbar(action_frame,
                                             variable=self.progress_var,
                                             style='Green.Horizontal.TProgressbar',
                                             mode='indeterminate')
        self.progress_bar.pack(fill='x', pady=(0, 8))

        # 按钮行
        btn_row = tk.Frame(action_frame, bg=COLORS['bg'])
        btn_row.pack(fill='x')

        self.start_btn = tk.Button(btn_row,
                                    text='🚀  开始一键脱敏',
                                    font=('Microsoft YaHei', 12, 'bold'),
                                    bg=COLORS['primary'], fg='white',
                                    activebackground=COLORS['primary_dark'],
                                    activeforeground='white',
                                    bd=0, padx=32, pady=10,
                                    cursor='hand2',
                                    command=self._start_processing)
        self.start_btn.pack(side='left', fill='x', expand=True)

        open_btn = tk.Button(btn_row,
                              text='📂 打开输出目录',
                              font=('Microsoft YaHei', 10),
                              bg=COLORS['surface'], fg=COLORS['text'],
                              activebackground=COLORS['surface2'],
                              bd=0, padx=16, pady=10,
                              cursor='hand2',
                              command=self._open_output_dir)
        open_btn.pack(side='right', padx=(8, 0))

    def _build_log_panel(self, parent):
        """右侧日志面板"""
        tk.Label(parent, text='处理日志', font=('Microsoft YaHei', 10, 'bold'),
                 bg=COLORS['surface2'], fg=COLORS['text'],
                 padx=12, pady=6).pack(fill='x')

        log_container = tk.Frame(parent, bg=COLORS['log_bg'])
        log_container.pack(fill='both', expand=True)

        scrollbar = tk.Scrollbar(log_container, bg=COLORS['surface2'])
        scrollbar.pack(side='right', fill='y')

        self.log_text = tk.Text(log_container,
                                 bg=COLORS['log_bg'], fg=COLORS['text'],
                                 font=('Consolas', 8),
                                 bd=0, highlightthickness=0,
                                 state='disabled', wrap='word',
                                 yscrollcommand=scrollbar.set)
        self.log_text.pack(fill='both', expand=True, padx=4, pady=4)
        scrollbar.config(command=self.log_text.yview)

        # 日志颜色标签
        self.log_text.tag_config('success', foreground=COLORS['success'])
        self.log_text.tag_config('error', foreground=COLORS['danger'])
        self.log_text.tag_config('warning', foreground=COLORS['warning'])
        self.log_text.tag_config('info', foreground=COLORS['text_muted'])
        self.log_text.tag_config('header', foreground=COLORS['primary'])

        # 日志操作按钮行（复制 + 清空）
        log_btn_row = tk.Frame(parent, bg=COLORS['bg'])
        log_btn_row.pack(fill='x')
        tk.Button(log_btn_row, text='📋 复制全部日志',
                   font=('Microsoft YaHei', 8),
                   bg=COLORS['surface2'], fg=COLORS['text_dim'],
                   activebackground=COLORS['border'],
                   bd=0, pady=4, cursor='hand2',
                   command=self._copy_log).pack(side='left', fill='x', expand=True)
        tk.Button(log_btn_row, text='清空',
                   font=('Microsoft YaHei', 8),
                   bg=COLORS['surface2'], fg=COLORS['text_dim'],
                   activebackground=COLORS['border'],
                   bd=0, pady=4, padx=10, cursor='hand2',
                   command=self._clear_log).pack(side='right')

    def _build_status_bar(self):
        """底部状态栏"""
        status_bar = tk.Frame(self.root, bg=COLORS['surface'], height=28)
        status_bar.pack(fill='x', side='bottom')
        status_bar.pack_propagate(False)

        self.status_var = tk.StringVar(value='就绪 · 请选择或拖入需要脱敏的文件')
        tk.Label(status_bar, textvariable=self.status_var,
                 font=('Microsoft YaHei', 8),
                 bg=COLORS['surface'], fg=COLORS['text_muted'],
                 padx=12).pack(side='left', fill='y')

        tk.Label(status_bar,
                 text='⚠ 本工具完全在本地运行，不连接任何网络，数据不会上传',
                 font=('Microsoft YaHei', 8),
                 bg=COLORS['surface'], fg=COLORS['primary'],
                 padx=12).pack(side='right', fill='y')

    # ─────────────────────────────────────────────
    # 事件处理
    # ─────────────────────────────────────────────

    def _bind_drop(self):
        """尝试绑定拖拽事件（需要 tkinterdnd2，可选）"""
        try:
            from tkinterdnd2 import DND_FILES
            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind('<<Drop>>', self._on_drop)
            self._log('✓ 拖拽功能已启用', 'success')
        except ImportError:
            self._log('ℹ 拖拽功能不可用（可安装 tkinterdnd2 启用），请使用点击选择', 'info')

    def _on_drop(self, event):
        """处理拖拽事件"""
        raw = event.data
        # 解析路径（可能有空格，用 {} 包裹）
        paths = []
        if raw.startswith('{'):
            import re
            paths = re.findall(r'\{([^}]+)\}', raw)
        else:
            paths = raw.split()
        for p in paths:
            path = Path(p.strip())
            if path.exists():
                self._add_path(path)

    def _select_files(self):
        """弹出文件选择对话框"""
        files = filedialog.askopenfilenames(
            title='选择需要脱敏的文件',
            filetypes=[
                ('支持的文件', '*.xlsx *.xls *.csv *.txt *.pdf *.zip'),
                ('Excel 文件', '*.xlsx *.xls'),
                ('PDF 文件', '*.pdf'),
                ('压缩包', '*.zip'),
                ('文本文件', '*.csv *.txt'),
                ('所有文件', '*.*'),
            ]
        )
        for f in files:
            self._add_path(Path(f))

        # 也允许选择文件夹
        if not files:
            folder = filedialog.askdirectory(title='或选择整个文件夹')
            if folder:
                self._add_path(Path(folder))

    def _add_path(self, path: Path):
        if path not in self.input_paths:
            self.input_paths.append(path)
            display = f'📄 {path.name}' if path.is_file() else f'📁 {path.name}/'
            self.file_listbox.insert('end', f'  {display}  ({path})')
            self.file_count_label.config(text=f'{len(self.input_paths)} 个文件/目录')
            self._draw_drop_zone(active=True)

    def _clear_files(self):
        self.input_paths.clear()
        self.file_listbox.delete(0, 'end')
        self.file_count_label.config(text='0 个文件')
        self._draw_drop_zone(idle=True)

    def _select_output_dir(self):
        folder = filedialog.askdirectory(title='选择输出目录')
        if folder:
            self.output_dir = Path(folder)
            self.output_var.set(folder)

    def _open_output_dir(self):
        out = Path(self.output_var.get())
        out.mkdir(parents=True, exist_ok=True)
        import subprocess
        if sys.platform == 'win32':
            os.startfile(out)
        elif sys.platform == 'darwin':
            subprocess.run(['open', str(out)])
        else:
            subprocess.run(['xdg-open', str(out)])

    def _start_processing(self):
        if self.is_processing:
            return
        if not self.input_paths:
            messagebox.showwarning('提示', '请先选择需要脱敏的文件或文件夹')
            return

        self.is_processing = True
        self.start_btn.config(text='⏳  处理中...', state='disabled', bg=COLORS['surface2'])
        self.progress_bar.start(12)
        self.engine.preserve_industry = self.preserve_industry_var.get()
        self.engine.reset_stats()

        output_dir = Path(self.output_var.get())

        def run():
            try:
                self._log(f'\n{"─"*40}', 'header')
                self._log(f'开始脱敏  {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', 'header')
                self._log(f'输出目录: {output_dir}', 'info')
                self._log(f'{"─"*40}', 'header')

                success, failed = batch_process(
                    self.input_paths, output_dir, self.engine,
                    log_cb=lambda msg: self._log(msg)
                )

                self._log(f'\n{"─"*40}', 'header')
                self._log(f'✅ 完成！成功: {success}  失败: {failed}', 'success')
                self._log(self.engine.get_summary(), 'success')
                self._log(f'{"─"*40}\n', 'header')

                self.root.after(0, lambda: self._on_done(success, failed))
            except Exception as e:
                self._log(f'❌ 处理异常: {e}', 'error')
                self.root.after(0, lambda: self._on_done(0, 1))

        threading.Thread(target=run, daemon=True).start()

    def _on_done(self, success: int, failed: int):
        self.is_processing = False
        self.progress_bar.stop()
        self.progress_var.set(100)
        self.start_btn.config(text='🚀  开始一键脱敏', state='normal', bg=COLORS['primary'])
        self.status_var.set(f'完成 · 成功处理 {success} 个文件，失败 {failed} 个')

        if success > 0:
            result = messagebox.askyesno(
                '脱敏完成',
                f'✅ 成功处理 {success} 个文件\n'
                f'{"❌ 失败 " + str(failed) + " 个" if failed else ""}\n\n'
                f'脱敏结果已保存至：\n{self.output_var.get()}\n\n'
                f'是否立即打开输出目录？'
            )
            if result:
                self._open_output_dir()

    def _log(self, msg: str, tag: str = ''):
        def _insert():
            self.log_text.config(state='normal')
            self.log_text.insert('end', msg + '\n', tag if tag else '')
            self.log_text.see('end')
            self.log_text.config(state='disabled')
        self.root.after(0, _insert)

    def _clear_log(self):
        self.log_text.config(state='normal')
        self.log_text.delete('1.0', 'end')
        self.log_text.config(state='disabled')

    def _copy_log(self):
        """复制日志全文到剪贴板"""
        content = self.log_text.get('1.0', 'end').strip()
        if not content:
            messagebox.showinfo('提示', '日志为空')
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(content)
        self.root.update()  # 保持剪贴板内容
        # 短暂改变按钮文字提示已复制
        self._log('✓ 日志已复制到剪贴板', 'success')


# ─────────────────────────────────────────────
# 入口
# ─────────────────────────────────────────────

def main():
    try:
        from tkinterdnd2 import TkinterDnD
        root = TkinterDnD.Tk()
    except ImportError:
        root = tk.Tk()

    app = DesensitizeApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
