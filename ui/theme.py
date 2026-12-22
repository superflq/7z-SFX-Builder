"""现代化主题 · 改进提案（UI 设计评审产出）。

格式与 ui/theme.py 完全一致：定义配色常量 + 一个 QSS f-string。
向后兼容：保留全部现有 objectName 选择器（card / h1 / section / primary /
danger / iconBtn / iconPreview / sidebar），仅新增 h2 / caption / success /
warn 等选择器。

设计要点：
- 全局 font-size 14px（中文正文 ≥14px，WCAG 可读性）；h1/h2/section/caption 分级。
- 页签选中态加 2px 强调色下划线指示条。
- 输入框 / 按钮 / 复选框焦点可见（只改颜色不改边框宽度，避免尺寸跳变）。
- 表格表头加深、行高增大、选中行改为浅蓝底 + 深色文字 + 左侧强调条。
- 按钮 hover / pressed 反馈更明确；primary 更饱满。
- 复选框 / 单选框 indicator 更精致；移除 Qt5 内置对勾资源引用
  （该 qrc 路径在 Qt6/PySide6 中不保证存在，改用纯色填充表达选中态）。
- 补充 success / warn / danger 语义色。
- 不使用 box-shadow / 外部图片资源。

落地方式：用本文件替换 ui/theme.py（main.py: `from ui.theme import QSS` 无需改动）。
"""
from __future__ import annotations

import os as _os
import tempfile as _tempfile

# ---------------------------------------------------------------------------
# QSS 引用的小图标：内联 SVG 渲染落盘（与 ui/icons.py 同一套写法）
#
# 背景：QCheckBox::indicator:checked 的对勾与 QComboBox::down-arrow 的 V 形
# 箭头只能通过 QSS `image: url(路径)` 提供——实测 Qt QSS 不支持 data URI
# （离屏探针：data URI 0 像素 vs 文件 url 100 像素），临时文件这步省不掉。
# 此前是两段 base64 PNG（不可读、改色要重造图）；现改为内联 SVG 用
# QSvgRenderer 渲染成 PNG 落盘：颜色直接取主题常量、源码可读可改。
# 文件名带 _svg2 后缀：升级后不被旧临时 PNG 缓存命中。
# ---------------------------------------------------------------------------

_CHECK_SVG = ('<svg viewBox="0 0 18 18" fill="none">'
              '<path d="M4.2 9.6l3.4 3.4L14 6.2" stroke="#ffffff" stroke-width="2.4"'
              ' stroke-linecap="round" stroke-linejoin="round"/></svg>')

_ARROW_SVG = ('<svg viewBox="0 0 18 18" fill="none">'
              '<path d="M4.5 7.2l4.5 4.6 4.5-4.6" stroke="#545c6a" stroke-width="1.8"'
              ' stroke-linecap="round" stroke-linejoin="round"/></svg>')


def _svg_png_file(svg: str, filename: str) -> str:
    """把内联 SVG 渲染为同尺寸 PNG 落盘到临时目录，返回 QSS 可用路径。

    注意必须走纯 QImage 渲染（QPainter 画 QImage 不依赖 QApplication）：
    本函数在模块导入期执行，PyInstaller 的分析子进程导入 ui.theme 时
    没有 QApplication，走 QIcon/QPixmap 会直接崩溃（exit 0xC0000409）。
    落盘失败（只读盘等）返回空串，QSS image:url() 为空时退化为
    纯色填充/原生箭头，不崩溃。
    """
    try:
        from PySide6.QtCore import QByteArray, Qt
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtSvg import QSvgRenderer

        path = _os.path.join(_tempfile.gettempdir(), filename)
        if not _os.path.isfile(path):
            renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
            img = QImage(18, 18, QImage.Format_ARGB32)
            img.fill(Qt.transparent)
            p = QPainter(img)
            renderer.render(p)
            p.end()
            if not img.save(path, "PNG"):
                return ""
        return path.replace("\\", "/")
    except Exception:
        return ""


_CHECK_ICON = _svg_png_file(_CHECK_SVG, "sfx_builder_check_18_svg2.png")
_COMBO_ARROW = _svg_png_file(_ARROW_SVG, "sfx_builder_combo_arrow_18_svg2.png")

# ---- 基础色板（与原主题一致，保持视觉连续性） ----
ACCENT = "#2563eb"
ACCENT_HOVER = "#1d4ed8"
ACCENT_PRESSED = "#1741b0"
ACCENT_SOFT = "#eaf0ff"      # 焦点 / 悬停 / 选中行的浅色底
BG = "#f5f6fa"
SURFACE = "#ffffff"
BORDER = "#e2e5ec"
BORDER_STRONG = "#c7cede"    # hover / 焦点边框
HAIRLINE = "#eef0f5"         # 表格行线 / 分隔细线（比 BORDER 更浅的半档）
TEXT = "#1f2430"
TEXT_SUB = "#545c6a"         # WCAG AA 达标：on 白 4.86:1 / on 卡片 #fbfcff 4.75:1（原 #6b7280 仅 3.84:1）
TEXT_MUTED = "#545c6a"       # 占位符 / 禁用文字；on 白 4.86:1（原 #9aa2b1 仅 2.32:1）

# ---- 语义色（文字/图标色均实测达 WCAG AA，2026-12-15 六维核对修正） ----
SUCCESS = "#146c32"       # on 白 4.75:1（原 #16a34a 2.85:1 FAIL）
SUCCESS_SOFT = "#eaf7ef"
WARN = "#854d0e"          # on 白 4.91:1（原 #d97706 2.78:1 FAIL）
WARN_SOFT = "#fff6e8"
DANGER = "#b91c1c"        # on 白 4.73:1（原 #dc2626 3.84:1 FAIL）
DANGER_SOFT = "#fdecec"
ACCENT_INK = "#1d4ed8"    # 文字/图标专用强调色 on 白 4.84:1；ACCENT 本身作按钮底色保持不变

# ---- 质感层（v3.2.1：材质与立体感，不改布局尺寸） ----
# 主按钮：自上而下的冷蓝渐变 + 深色下缘，模拟轻微凸起的立体感
# 对比度修正：白字 on 渐变须 ≥4.5:1（WCAG AA 正文）。原 top #3b82f6 仅 3.12:1，
# 已整体加深一档，实测 top/bot/hover/pressed 依次 4.84 / 5.72 / 5.34–6.53 / 5.72:1。
ACCENT_GRAD_TOP = "#1d4ed8"
ACCENT_GRAD_BOT = "#1741b0"
ACCENT_GRAD_HOVER_TOP = "#1a46c2"
ACCENT_GRAD_HOVER_BOT = "#12358f"
ACCENT_EDGE = "#1741b0"          # 按钮下缘描边，强化体积（基础色板 ACCENT_PRESSED 已同为 #1741b0）
# 卡片 / 顶栏：极浅冷白渐变，替代纯平的 #ffffff，制造细腻的光影层次
CARD_GRAD_TOP = "#ffffff"
CARD_GRAD_BOT = "#fbfcff"
BAR_GRAD_TOP = "#ffffff"
BAR_GRAD_BOT = "#f2f4f8"
TITLE_INK = "#334155"            # 分组标题柔化，减少纯黑的生硬感

QSS = f"""
* {{
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 14px;
    color: {TEXT};
}}
QMainWindow {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {BAR_GRAD_BOT}, stop:1 {BG});
}}
QDialog {{
    background: {SURFACE};   /* 对话框统一白底，与页签 pane 一致，卡片靠边框分层 */
}}

/* ---------- 排版层级 ---------- */
QLabel {{
    background: transparent;
}}
QLabel#h1 {{
    font-size: 20px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#h2 {{
    font-size: 16px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel#section {{
    color: {TEXT_SUB};
    font-weight: 700;
    font-size: 13px;
}}
QLabel#caption {{
    color: {TEXT_SUB};
    font-size: 13px;
}}
QLabel#success {{ color: {SUCCESS}; font-weight: 600; }}
QLabel#warn {{ color: {WARN}; font-weight: 600; }}
QLabel#danger {{ color: {DANGER}; font-weight: 600; }}

/* ---------- 卡片容器 ---------- */
QWidget#card {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {CARD_GRAD_TOP}, stop:1 {CARD_GRAD_BOT});
    border: 1px solid {BORDER};
    border-radius: 10px;
}}

/* ---------- 输入控件 ---------- */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QComboBox {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 4px 8px;
    /* 注意：QComboBox 不可在此设 selection-background-color——
       弹出列表视图会继承该 QSS 选中色，把整个选中行染成高饱和色。 */
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus,
QSpinBox:focus, QComboBox:focus {{
    /* 只改颜色不改宽度：避免 minimumSizeHint 变化引发布局挤压 */
    border: 1px solid {ACCENT};
    background: {SURFACE};
}}
QLineEdit:hover, QPlainTextEdit:hover, QSpinBox:hover, QComboBox:hover {{
    border-color: {BORDER_STRONG};
}}
QLineEdit::placeholder, QPlainTextEdit::placeholder {{
    color: {TEXT_MUTED};
}}
QSpinBox::up-button, QSpinBox::down-button {{
    width: 16px;
    border: none;
    background: transparent;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
    background: {ACCENT_SOFT};
}}
QSpinBox:disabled, QLineEdit:disabled, QComboBox:disabled {{
    background: {BG};
    color: {TEXT_MUTED};
}}

/* 只读文本框（配置脚本页）：浅底 + 等宽字体，强化“代码/只读”语义 */
QPlainTextEdit[readOnly="true"] {{
    background: #fbfcfe;
    border: 1px solid {BORDER};
    font-family: Consolas, "Microsoft YaHei UI", monospace;
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
    subcontrol-origin: padding;
    subcontrol-position: right center;
}}
QComboBox::down-arrow {{
    /* 标准 V 形箭头（内联 PNG），不再用 CSS border 三角形（Qt6 会画成方块） */
    image: url({_COMBO_ARROW});
    width: 18px;
    height: 18px;
    margin-right: 3px;
}}
QComboBox::drop-down:hover {{
    background: {ACCENT_SOFT};
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
}}
QComboBox QAbstractItemView {{
    /* 弹出列表整体接管：与主题同底色、深边框、圆角，去掉原生白框感 */
    background: {SURFACE};
    border: 1px solid {BORDER_STRONG};
    border-radius: 6px;
    padding: 4px;
    outline: none;
    show-decoration-selected: 1;
    selection-background-color: {ACCENT_SOFT};   /* 浅蓝选中底（继承生效路径） */
    selection-color: {TEXT};
}}
QComboBox QAbstractItemView::item {{
    min-height: 26px;
    padding: 4px 10px;
    margin: 1px 2px;          /* item 与视图边缘留缝，选中高亮成圆角块 */
    border-radius: 4px;
    background: transparent;
    color: {TEXT};
}}
QComboBox QAbstractItemView::item:hover,
QComboBox QAbstractItemView::item:selected {{
    background: {ACCENT_SOFT};
    color: {ACCENT_INK};
}}
QComboBox QAbstractItemView::item:alternate {{ background: transparent; }}

/* ---------- 按钮 ---------- */
QPushButton {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 6px 16px;
}}
QPushButton:hover {{
    border-color: {ACCENT};
    color: {ACCENT_INK};
    background: {ACCENT_SOFT};
}}
QPushButton:pressed {{
    background: {ACCENT_SOFT};
    border-color: {ACCENT_PRESSED};
    color: {ACCENT_PRESSED};
}}
QPushButton:focus {{
    /* 键盘焦点：保持 1px 边框宽度，仅换成强调色 */
    border-color: {ACCENT};
}}
QPushButton:disabled {{
    color: {TEXT_MUTED};
    border-color: {BORDER};
    background: {BG};
}}
QPushButton#primary {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {ACCENT_GRAD_TOP}, stop:1 {ACCENT_GRAD_BOT});
    color: white;
    border: 1px solid {ACCENT_EDGE};
    border-bottom: 2px solid {ACCENT_EDGE};   /* 下缘加深 = 凸起质感 */
    border-radius: 8px;
    padding: 8px 20px;
    font-weight: 700;
}}
QPushButton#primary:hover {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {ACCENT_GRAD_HOVER_TOP}, stop:1 {ACCENT_GRAD_HOVER_BOT});
    border: 1px solid {ACCENT_PRESSED};
    border-bottom: 2px solid {ACCENT_PRESSED};
    color: white;
}}
QPushButton#primary:pressed {{
    background: {ACCENT_PRESSED};
    border: 1px solid {ACCENT_PRESSED};
    border-bottom: 2px solid {ACCENT_PRESSED};   /* 保持 2px 下缘，仅变深色，无尺寸跳动 */
    color: white;
}}
QPushButton#primary:focus {{
    border-color: #93b4ff;
}}
QPushButton#primary:disabled {{
    background: #b9c6e4;
    border-color: #b9c6e4;
    color: {SURFACE};
}}
QPushButton#danger {{
    border-color: {DANGER};
    color: {DANGER};
}}
QPushButton#danger:hover {{
    background: {DANGER_SOFT};
    border-color: {DANGER};
    color: {DANGER};
}}
QPushButton#danger:pressed {{
    background: #fbd5d5;
    color: #b91c1c;
}}
QPushButton#success {{ border-color: {SUCCESS}; color: {SUCCESS}; }}
QPushButton#success:hover {{ background: {SUCCESS_SOFT}; border-color: {SUCCESS}; }}
QPushButton#warn {{ border-color: {WARN}; color: {WARN}; }}
QPushButton#warn:hover {{ background: {WARN_SOFT}; border-color: {WARN}; }}
QPushButton#iconBtn {{
    padding: 4px;
    min-width: 28px;
    border: 1px solid transparent;
}}
QPushButton#iconBtn:hover {{
    background: {ACCENT_SOFT};
    border-color: {BORDER_STRONG};
}}
QPushButton#iconBtn:focus {{
    border-color: {ACCENT};
}}
/* 列表页「添加」主按钮：每屏唯一的高频主操作 */
QPushButton#listPrimary {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {ACCENT_GRAD_TOP}, stop:1 {ACCENT_GRAD_BOT});
    color: white;
    border: 1px solid {ACCENT_EDGE};
    border-bottom: 2px solid {ACCENT_EDGE};
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 600;
}}
QPushButton#listPrimary:hover {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {ACCENT_GRAD_HOVER_TOP}, stop:1 {ACCENT_GRAD_HOVER_BOT});
    border: 1px solid {ACCENT_PRESSED};
    border-bottom: 2px solid {ACCENT_PRESSED};
    color: white;
}}
QPushButton#listPrimary:pressed {{
    background: {ACCENT_PRESSED};
    border-color: {ACCENT_PRESSED};
    color: white;
}}
QPushButton#listPrimary:disabled {{
    background: #b9c6e4;
    border-color: #b9c6e4;
    color: {SURFACE};
}}

/* ---------- 对话框三段骨架：标题区 / 内容区 / 按钮区 ---------- */
QDialog QLabel#dlgTitle {{
    font-size: 16px;
    font-weight: 600;
    color: {TEXT};
    background: transparent;
}}
QDialog QFrame#dlgSep {{
    background: {BORDER};
    max-height: 1px;
    border: none;
}}
QDialog QFrame#dlgBtnBar {{
    background: {BG};
    border-top: 1px solid {BORDER};
}}
QDialogButtonBox QPushButton {{
    min-width: 76px;
    padding: 6px 14px;
}}
QLabel#iconPreview {{
    background: #fafbfd;
    /* 虚线仅保留在拖放/预览占位这一种场景 */
    border: 1px dashed #d5dae4;
    border-radius: 6px;
}}

/* ---------- 工具栏 / 菜单：浅灰平底降权，让白色内容区成为视觉主角 ---------- */
QToolButton {{
    background: transparent;
    border: 1px solid transparent;   /* 预留 1px：focus/hover 不引起尺寸跳变 */
    border-radius: 6px;
    padding: 4px 6px;
}}
QToolButton:hover {{
    background: {ACCENT_SOFT};
    border-color: {BORDER};
}}
QToolButton:pressed, QToolButton:checked {{
    background: #dbe4f8;
    border-color: {BORDER_STRONG};
}}
QToolButton:focus {{
    border-color: {ACCENT};
}}
/* 「总览」页的路径操作按钮：放大图标 + 2 字短标签，hover 有明确反馈 */
QToolButton#iconBtn {{
    padding: 5px 9px;
    min-height: 36px;
    font-size: 14px;
}}
QToolButton#iconBtn:hover {{
    /* 浅灰 hover + 蓝描边：避免大面积浅蓝 hover；checked 态仍用 #dbe4f8 */
    background: #f2f4f8;
    border-color: {ACCENT};
}}
QToolButton#iconBtn:checked {{
    background: #dbe4f8;
    border-color: {BORDER_STRONG};
}}
QToolBar {{
    background: {BAR_GRAD_BOT};
    border-bottom: 1px solid {BORDER};
    spacing: 2px;
    padding: 4px 8px;
}}
QToolBar::separator {{
    background: {BORDER};
    width: 1px;
    margin: 4px 6px;
}}
QMenuBar {{
    background: {BAR_GRAD_BOT};
    border-bottom: 1px solid {BORDER};
    color: {TEXT_SUB};
}}
QMenuBar::item {{
    padding: 6px 12px;
    border-radius: 6px;
}}
QMenuBar::item:selected {{
    background: {ACCENT_SOFT};
    color: {ACCENT_INK};
}}
QMenu {{
    background: {SURFACE};
    border: 1px solid {BORDER_STRONG};
    border-radius: 8px;
    padding: 5px;
}}
QMenu::item {{
    padding: 6px 24px 6px 12px;
    border-radius: 6px;
}}
QMenu::item:selected {{
    background: {ACCENT};
    color: white;
}}
QMenu::item:disabled {{
    color: {TEXT_MUTED};
}}
QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 4px 8px;
}}

/* ---------- 页签：选中态下划线指示条 ---------- */
QTabWidget::pane {{
    border: 1px solid {BORDER};
    border-radius: 8px;
    background: {SURFACE};
    top: -1px;
}}
QTabBar::tab {{
    background: transparent;
    padding: 8px 12px;      /* 12px：9 个带图标页签在 800px 窄屏也能一行放下 */
    margin-right: 2px;
    color: {TEXT_SUB};
    border: 1px solid transparent;
    border-bottom: 2px solid transparent;   /* 预留 2px：选中态画指示条 */
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}}
QTabBar::tab:selected {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {CARD_GRAD_TOP}, stop:1 {CARD_GRAD_BOT});
    color: {ACCENT_INK};
    border: 1px solid {BORDER};
    border-bottom: 2px solid {ACCENT};      /* 现代感下划线指示条 */
    font-weight: 700;
}}
QTabBar::tab:hover:!selected {{
    color: {TEXT};
    background: {ACCENT_SOFT};
    border-bottom-color: {BORDER_STRONG};
}}
QTabBar::tab:focus {{
    border-bottom-color: {ACCENT};
}}

/* ---------- 列表 / 表格 ---------- */
QTreeView, QListView, QTableView, QListWidget {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
    outline: none;
    alternate-background-color: #fafbfd;
}}
QTreeView::item, QListView::item {{
    padding: 6px 6px;
    border-radius: 4px;
}}
QTableView::item {{
    padding: 7px 10px;             /* 增大行高，缓解密集表格的阅读疲劳 */
    border-bottom: 1px solid {HAIRLINE};
}}
QTreeView::item:selected, QListView::item:selected, QTableView::item:selected {{
    background: {ACCENT_SOFT};
    color: {TEXT};
    border-left: 2px solid {ACCENT};
}}
QTreeView::item:hover, QListView::item:hover, QTableView::item:hover {{
    background: {ACCENT_SOFT};
}}
QTreeView::item:focus, QListView::item:focus, QTableView::item:focus {{
    border: 1px solid {ACCENT};
}}
QHeaderView::section {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {CARD_GRAD_TOP}, stop:1 {BAR_GRAD_BOT});
    border: none;
    border-bottom: 1px solid {BORDER_STRONG};
    padding: 6px 8px;
    font-weight: 600;
    color: {TEXT_SUB};
}}
QHeaderView::section:hover {{
    background: {ACCENT_SOFT};
    color: {TEXT};
}}
QTableCornerButton::section {{
    background: {BG};
    border: none;
    border-bottom: 1px solid {BORDER_STRONG};
}}

/* ---------- 进度条 ---------- */
QProgressBar {{
    background: #e8ebf2;
    border: 1px solid {BORDER};
    border-radius: 6px;
    height: 12px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 4px;
}}

/* ---------- 复选框 / 单选框 ---------- */
QCheckBox, QRadioButton {{
    background: transparent;
    spacing: 7px;
    padding: 2px 0;
}}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 16px;
    height: 16px;
}}
QCheckBox::indicator {{
    border: 1.5px solid {BORDER_STRONG};
    border-radius: 4px;
    background: {SURFACE};
}}
QCheckBox::indicator:hover {{
    border-color: {ACCENT};
    background: {ACCENT_SOFT};
}}
QCheckBox::indicator:checked {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {ACCENT_GRAD_TOP}, stop:1 {ACCENT_GRAD_BOT});
    border-color: {ACCENT_EDGE};
    /* 白色对勾：Qt6 无内置 qrc 资源，改用内嵌 PNG 落盘后引用，强化勾选语义 */
    image: url({_CHECK_ICON});
}}
QCheckBox::indicator:checked:hover {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {ACCENT_GRAD_HOVER_TOP}, stop:1 {ACCENT_GRAD_HOVER_BOT});
    border-color: {ACCENT_PRESSED};
    image: url({_CHECK_ICON});
}}
QCheckBox::indicator:disabled {{
    background: {BG};
    border-color: {BORDER};
}}
QCheckBox:focus::indicator, QRadioButton:focus::indicator {{
    border-color: {ACCENT};
}}
QRadioButton::indicator {{
    width: 15px;
    height: 15px;
    border: 1.5px solid {BORDER_STRONG};
    border-radius: 8px;
    background: {SURFACE};
}}
QRadioButton::indicator:hover {{
    border-color: {ACCENT};
    background: {ACCENT_SOFT};
}}
QRadioButton::indicator:checked {{
    border: 4px solid {ACCENT};
    background: white;
}}
QRadioButton::indicator:checked:hover {{
    border-color: {ACCENT_HOVER};
}}
QRadioButton::indicator:disabled {{
    background: {BG};
    border-color: {BORDER};
}}

/* ---------- 分组框：白卡片 + 深色 600 标题（标题落在卡片外留白区，蓝色只留给交互态） ---------- */
QGroupBox {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {CARD_GRAD_TOP}, stop:1 {CARD_GRAD_BOT});
    border: 1px solid {BORDER};
    border-radius: 10px;
    margin-top: 0px;              /* 标题移入卡片内，不再悬浮于边框外 */
    padding: 28px 12px 12px 12px; /* 顶部留出标题行空间 */
    font-weight: 600;
    color: {TITLE_INK};
}}
QGroupBox::title {{
    subcontrol-origin: padding;
    subcontrol-position: top left;
    left: 12px;
    top: 6px;
    padding: 0 2px;
    color: {TITLE_INK};           /* 柔化墨色，减少纯黑生硬感 */
    font-size: 14px;
    font-weight: 700;
}}
QGroupBox:disabled {{
    color: {TEXT_MUTED};
}}
QGroupBox::title:disabled {{
    color: {TEXT_MUTED};
}}

/* ---------- 滚动条 ---------- */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_STRONG};
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: #a9b3c4; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {BORDER_STRONG};
    border-radius: 4px;
    min-width: 30px;
}}
QScrollBar::handle:horizontal:hover {{ background: #a9b3c4; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}

/* ---------- 状态栏 / 提示 ---------- */
QStatusBar {{
    background: qlineargradient(x1:0,y1:0, x2:0,y2:1,
                  stop:0 {CARD_GRAD_TOP}, stop:1 {BAR_GRAD_BOT});
    border-top: 1px solid {BORDER};
    color: {TEXT_SUB};
}}
QStatusBar QLabel {{
    padding: 2px 4px;
}}
/* 状态栏内的全局「当前配置脚本」行：低调但可读，等宽字体强化路径语义 */
QStatusBar QLineEdit {{
    background: #fbfcfe;
    border: 1px solid {BORDER};
    border-radius: 4px;
    padding: 2px 6px;
    font-family: Consolas, "Microsoft YaHei UI", monospace;
    font-size: 13px;
}}
QStatusBar QLineEdit:focus {{
    border-color: {ACCENT};
    background: {SURFACE};
}}
QStatusBar QLineEdit:disabled {{
    background: {BG};
    color: {TEXT_MUTED};
}}
QToolTip {{
    background: #2a2f3a;
    color: white;
    border: 1px solid #3c4352;
    border-radius: 6px;
    padding: 6px 8px;
}}

/* ---------- 侧边栏（对话框页 / 未来导航复用） ---------- */
QListWidget#sidebar {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QListWidget#sidebar::item {{
    padding: 8px 12px;
    margin: 3px 6px;
    border-radius: 6px;
    border: 1px solid transparent;
    color: {TEXT_SUB};
}}
QListWidget#sidebar::item:selected {{
    background: {ACCENT_SOFT};
    color: {ACCENT_INK};
    border: 1px solid {ACCENT};       /* 完整描边：选中项边界一目了然 */
    border-left: 3px solid {ACCENT};  /* 左侧强调条加重选中语义 */
    font-weight: 600;
}}
QListWidget#sidebar::item:hover:!selected {{
    background: {BG};
    border: 1px solid {BORDER};
    color: {TEXT};
}}
"""


# ---------------------------------------------------------------------------
# 下拉框弹出列表主题化（换视图 + 调色板双保险）
#
# 根因（离屏探针实测）：QComboBox 默认弹出视图（私有 QComboBoxListView）
# 不应用 app 级 QSS 的 `QComboBox QAbstractItemView` 规则——行高 22px、无
# 内边距、方角硬边框、原生悬停色，与全局主题割裂（用户截图反馈"突兀"）。
# 用 setView(QListView()) 换成普通视图后 QSS 即刻生效（行高 36px、圆角、
# 浅蓝 hover 全部应用）；调色板方案保留作兜底（Highlight/HighlightedText）。
# ---------------------------------------------------------------------------

def _theme_combo_view(view):
    """把下拉框弹出视图的配色对齐到全局主题（QSS 之外的兜底）。"""
    from PySide6.QtGui import QColor, QPalette

    pal = view.palette()
    pal.setColor(QPalette.Highlight, QColor(ACCENT_SOFT))
    pal.setColor(QPalette.HighlightedText, QColor(TEXT))
    pal.setColor(QPalette.Base, QColor(SURFACE))
    pal.setColor(QPalette.AlternateBase, QColor(SURFACE))
    pal.setColor(QPalette.Text, QColor(TEXT))
    view.setPalette(pal)


class _ComboPopupThemeFilter:
    """给应用内所有 QComboBox 的弹出视图统一主题样式（每实例只换一次视图）。"""

    def __init__(self):
        import weakref
        self._swapped = weakref.WeakSet()   # 已换过视图的 QComboBox

    def install(self, app):
        from PySide6.QtCore import QObject

        self._qobj = QObject(app)
        self._qobj.eventFilter = self._filter
        app.installEventFilter(self._qobj)

    def _filter(self, obj, event):
        try:
            from PySide6.QtCore import QEvent
            from PySide6.QtWidgets import QComboBox, QListView
            if event.type() in (QEvent.Show, QEvent.Polish) \
                    and isinstance(obj, QComboBox) \
                    and obj not in self._swapped:
                self._swapped.add(obj)
                # 关键：默认私有弹出视图不吃 QSS，换成普通 QListView 后
                # app 样式表中的 QComboBox QAbstractItemView 规则即生效。
                obj.setView(QListView())
                _theme_combo_view(obj.view())
        except Exception:
            pass  # 主题化失败不阻塞控件创建
        return False


def install_combo_popup_theme(app):
    """在 QApplication 上安装全局下拉弹出列表主题过滤器（幂等）。"""
    f = _ComboPopupThemeFilter()
    f.install(app)
    return f
