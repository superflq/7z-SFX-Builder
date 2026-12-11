"""现代化主题：Fusion 风格 + 自定义 QSS（浅色，含强调色、圆角、悬停态）。"""
from __future__ import annotations

ACCENT = "#2563eb"
ACCENT_HOVER = "#1d4ed8"
BG = "#f5f6fa"
SURFACE = "#ffffff"
BORDER = "#e2e5ec"
TEXT = "#1f2430"
TEXT_SUB = "#6b7280"

QSS = f"""
* {{
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
    color: {TEXT};
}}
QMainWindow, QDialog {{
    background: {BG};
}}
QWidget#card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QLabel {{
    background: transparent;
}}
QLabel#h1 {{
    font-size: 17px;
    font-weight: 600;
}}
QLabel#section {{
    color: {TEXT_SUB};
    font-weight: 600;
    font-size: 12px;
}}
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QComboBox {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 5px 8px;
    selection-background-color: {ACCENT};
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border: 1px solid {ACCENT};
}}
QLineEdit:hover, QPlainTextEdit:hover, QComboBox:hover {{
    border-color: #c3cad6;
}}
QComboBox::drop-down {{
    border: none; width: 22px;
}}
QComboBox QAbstractItemView {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    selection-background-color: {ACCENT};
    selection-color: white;
    outline: none;
}}
QPushButton {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 6px 16px;
}}
QPushButton:hover {{
    border-color: {ACCENT};
    color: {ACCENT};
}}
QPushButton:pressed {{
    background: {BG};
}}
QPushButton:disabled {{
    color: {TEXT_SUB};
    border-color: {BORDER};
}}
QPushButton#primary {{
    background: {ACCENT};
    color: white;
    border: none;
    font-weight: 600;
}}
QPushButton#primary:hover {{
    background: {ACCENT_HOVER};
    color: white;
}}
QPushButton#danger:hover {{
    border-color: #dc2626;
    color: #dc2626;
}}
QPushButton#iconBtn {{
    padding: 5px;
    min-width: 28px;
}}
QLabel#iconPreview {{
    background: {SURFACE};
    border: 1px dashed {BORDER};
    border-radius: 6px;
}}
QToolButton {{
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 4px 6px;
}}
QToolButton:hover {{
    background: #e8edf7;
}}
QToolButton:pressed, QToolButton:checked {{
    background: #dbe4f8;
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
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}}
QTabBar::tab:selected {{
    background: {SURFACE};
    color: {ACCENT};
    border: 1px solid {BORDER};
    border-bottom-color: {SURFACE};
    font-weight: 600;
}}
QTabBar::tab:hover:!selected {{
    color: {TEXT};
    background: #eef1f7;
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
    background: #e8edf7;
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
QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 4px 8px;
}}
QTreeView, QListView, QTableView, QListWidget {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
    outline: none;
    alternate-background-color: #fafbfd;
}}
QTreeView::item, QListView::item {{
    padding: 5px 6px;
}}
QTreeView::item:selected, QListView::item:selected, QTableView::item:selected {{
    background: {ACCENT};
    color: white;
    border-radius: 4px;
}}
QTreeView::item:hover, QListView::item:hover {{
    background: #eef1f7;
}}
QHeaderView::section {{
    background: {BG};
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 6px 8px;
    font-weight: 600;
    color: {TEXT_SUB};
}}
QProgressBar {{
    background: #e8ebf2;
    border: none;
    border-radius: 6px;
    height: 12px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 6px;
}}
QCheckBox, QRadioButton {{
    background: transparent;
    spacing: 7px;
}}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 16px; height: 16px;
}}
QCheckBox::indicator {{
    border: 1.5px solid #b7bfce;
    border-radius: 4px;
    background: {SURFACE};
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
    image: url(:/qt-project.org/styles/commonstyle/images/standardbutton-apply-16.png);
}}
QRadioButton::indicator {{
    border: 1.5px solid #b7bfce;
    border-radius: 9px;
    background: {SURFACE};
}}
QRadioButton::indicator:checked {{
    border: 5px solid {ACCENT};
    background: white;
}}
QGroupBox {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 10px;
    margin-top: 12px;
    padding-top: 6px;
    font-weight: 600;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 5px;
    color: {ACCENT};
}}
QScrollBar:vertical {{
    background: transparent; width: 10px; margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #c8cfdb; border-radius: 4px; min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: #a9b3c4; }}
QScrollBar:horizontal {{
    background: transparent; height: 10px; margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: #c8cfdb; border-radius: 4px; min-width: 30px;
}}
QScrollBar::handle:horizontal:hover {{ background: #a9b3c4; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QStatusBar {{
    background: {SURFACE};
    border-top: 1px solid {BORDER};
    color: {TEXT_SUB};
}}
QToolTip {{
    background: #2a2f3a;
    color: white;
    border: none;
    border-radius: 5px;
    padding: 6px 8px;
}}
QListWidget#sidebar {{
    background: transparent;
    border: none;
}}
QListWidget#sidebar::item {{
    padding: 8px 14px;
    margin: 2px 6px;
    border-radius: 7px;
    color: {TEXT_SUB};
}}
QListWidget#sidebar::item:selected {{
    background: {ACCENT};
    color: white;
}}
QListWidget#sidebar::item:hover:!selected {{
    background: #e8edf7;
    color: {TEXT};
}}
"""
