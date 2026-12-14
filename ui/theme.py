"""现代化主题 · 改进提案（UI 设计评审产出）。

格式与 ui/theme.py 完全一致：定义配色常量 + 一个 QSS f-string。
向后兼容：保留全部现有 objectName 选择器（card / h1 / section / primary /
danger / iconBtn / iconPreview / sidebar），仅新增 h2 / caption / success /
warn 等选择器。

设计要点：
- 全局 font-size 保持 13px 不变；仅 h1 / h2 / section / caption 分级。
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

# ---- 基础色板（与原主题一致，保持视觉连续性） ----
ACCENT = "#2563eb"
ACCENT_HOVER = "#1d4ed8"
ACCENT_PRESSED = "#1741b0"
ACCENT_SOFT = "#eaf0ff"      # 焦点 / 悬停 / 选中行的浅色底
BG = "#f5f6fa"
SURFACE = "#ffffff"
BORDER = "#e2e5ec"
BORDER_STRONG = "#c7cede"    # hover / 焦点边框
TEXT = "#1f2430"
TEXT_SUB = "#6b7280"
TEXT_MUTED = "#9aa2b1"       # 占位符 / 禁用文字

# ---- 语义色（新增，供状态提示 / 危险操作使用） ----
SUCCESS = "#16a34a"
SUCCESS_SOFT = "#eaf7ef"
WARN = "#d97706"
WARN_SOFT = "#fff6e8"
DANGER = "#dc2626"
DANGER_SOFT = "#fdecec"

QSS = f"""
* {{
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
    color: {TEXT};
}}
QMainWindow {{
    background: {BG};
}}
QDialog {{
    background: {SURFACE};   /* 对话框统一白底，与页签 pane 一致，卡片靠边框分层 */
}}

/* ---------- 排版层级 ---------- */
QLabel {{
    background: transparent;
}}
QLabel#h1 {{
    font-size: 18px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#h2 {{
    font-size: 15px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel#section {{
    color: {TEXT_SUB};
    font-weight: 700;
    font-size: 12px;
}}
QLabel#caption {{
    color: {TEXT_SUB};
    font-size: 12px;
}}
QLabel#success {{ color: {SUCCESS}; font-weight: 600; }}
QLabel#warn {{ color: {WARN}; font-weight: 600; }}
QLabel#danger {{ color: {DANGER}; font-weight: 600; }}

/* ---------- 卡片容器 ---------- */
QWidget#card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}

/* ---------- 输入控件 ---------- */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QComboBox {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 5px 8px;
    selection-background-color: {ACCENT};
    selection-color: white;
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
    width: 22px;
}}
QComboBox::down-arrow {{
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid {TEXT_SUB};
    width: 0;
    height: 0;
    margin-right: 8px;
}}
QComboBox QAbstractItemView {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 4px;
    selection-background-color: {ACCENT_SOFT};
    selection-color: {TEXT};
    outline: none;
}}
QComboBox QAbstractItemView::item {{
    padding: 5px 8px;
    min-height: 18px;
}}

/* ---------- 按钮 ---------- */
QPushButton {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 6px 16px;
}}
QPushButton:hover {{
    border-color: {ACCENT};
    color: {ACCENT};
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
    background: {ACCENT};
    color: white;
    border: 1px solid {ACCENT};   /* 常态即 1px，focus 时只换色不涨尺寸 */
    border-radius: 7px;
    padding: 7px 18px;
    font-weight: 700;
}}
QPushButton#primary:hover {{
    background: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
    color: white;
}}
QPushButton#primary:pressed {{
    background: {ACCENT_PRESSED};
    border-color: {ACCENT_PRESSED};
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
    background: {ACCENT};
    color: white;
    border: 1px solid {ACCENT};
    border-radius: 6px;
    padding: 6px 14px;
    font-weight: 600;
}}
QPushButton#listPrimary:hover {{
    background: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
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
    font-size: 15px;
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
    border: 1px dashed {BORDER_STRONG};
    border-radius: 6px;
}}

/* ---------- 工具栏 / 菜单 ---------- */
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
QToolBar {{
    background: {SURFACE};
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
    background: {SURFACE};
    border-bottom: 1px solid {BORDER};
}}
QMenuBar::item {{
    padding: 5px 10px;
    border-radius: 5px;
}}
QMenuBar::item:selected {{
    background: {ACCENT_SOFT};
    color: {ACCENT};
}}
QMenu {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 5px;
}}
QMenu::item {{
    padding: 6px 26px 6px 12px;
    border-radius: 5px;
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
    padding: 7px 16px;
    margin-right: 2px;
    color: {TEXT_SUB};
    border: 1px solid transparent;
    border-bottom: 2px solid transparent;   /* 预留 2px：选中态画指示条 */
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}}
QTabBar::tab:selected {{
    background: {SURFACE};
    color: {ACCENT};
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
    border-bottom: 1px solid #f0f2f6;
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
    background: {BG};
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
    border-radius: 5px;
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
    background: {ACCENT};
    border-color: {ACCENT};
    /* 不引用 Qt5 内置 qrc 对勾资源；纯色填充在 Qt6/PySide6 下稳定可见 */
    image: none;
}}
QCheckBox::indicator:checked:hover {{
    background: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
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
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
    margin-top: 0px;              /* 标题移入卡片内，不再悬浮于边框外 */
    padding: 28px 14px 14px 14px; /* 顶部留出标题行空间 */
    font-weight: 600;
    color: {TEXT};
}}
QGroupBox::title {{
    subcontrol-origin: padding;
    subcontrol-position: top left;
    left: 14px;
    top: 6px;
    padding: 0 2px;
    color: {TEXT};
    font-size: 13px;
    font-weight: 600;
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
    background: {SURFACE};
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
    font-size: 12px;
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
    border-radius: 5px;
    padding: 6px 8px;
}}

/* ---------- 侧边栏（对话框页 / 未来导航复用） ---------- */
QListWidget#sidebar {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QListWidget#sidebar::item {{
    padding: 8px 14px;
    margin: 2px 6px;
    border-radius: 7px;
    border-left: 3px solid transparent;
    color: {TEXT_SUB};
}}
QListWidget#sidebar::item:selected {{
    background: {ACCENT_SOFT};
    color: {ACCENT};
    border-left: 3px solid {ACCENT};
    font-weight: 600;
}}
QListWidget#sidebar::item:hover:!selected {{
    background: {ACCENT_SOFT};
    color: {TEXT};
}}
"""
