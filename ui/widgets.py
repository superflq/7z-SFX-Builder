"""通用控件：路径输入框（带浏览按钮）、列表操作按钮组、卡片容器。"""
from __future__ import annotations

import os

from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLineEdit, QPushButton, QToolButton, QVBoxLayout, QWidget,
)

from ui.theme import ACCENT
from ui.icons import get_icon
from app.language import TR


class PathInput(QWidget):
    """路径输入 + 浏览按钮 + 可选快捷菜单按钮（对应原版金色小按钮）。"""

    def __init__(self, placeholder="", mode="file", filters="", parent=None,
                 extra_buttons=False, show_info=False, info_callback=None):
        super().__init__(parent)
        self.mode = mode  # file / save / dir
        self.filters = filters or TR("all_files")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        lay.addWidget(self.edit, 1)
        if extra_buttons:
            btn_key = QToolButton()
            btn_key.setIcon(get_icon("key", 16))
            btn_key.setToolTip(TR("browse"))
            btn_key.clicked.connect(self.browse)
            lay.addWidget(btn_key)
            btn_info = QToolButton()
            btn_info.setIcon(get_icon("info", 16, "#6b7280"))
            btn_info.setToolTip(TR("info"))
            btn_info.clicked.connect(lambda: info_callback() if info_callback else None)
            lay.addWidget(btn_info)
        self.btn = QPushButton(TR("browse"))
        self.btn.setObjectName("iconBtn")
        self.btn.setIcon(get_icon("folder", 16))
        self.btn.clicked.connect(self.browse)
        lay.addWidget(self.btn)

    def browse(self):
        cur = self.edit.text() or os.getcwd()
        if self.mode == "dir":
            path = QFileDialog.getExistingDirectory(self, TR("browse"), cur)
        elif self.mode == "save":
            path, _ = QFileDialog.getSaveFileName(self, TR("browse"), cur, self.filters)
        else:
            path, _ = QFileDialog.getOpenFileName(self, TR("browse"), cur, self.filters)
        if path:
            self.edit.setText(path)

    def text(self):
        return self.edit.text()

    def setText(self, t):
        self.edit.setText(t)


class ListButtons(QWidget):
    """添加/编辑/删除/上移/下移 垂直按钮组。"""
    actions = ("add", "edit", "delete", "up", "down")

    def __init__(self, parent=None, with_move=True):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.buttons = {}
        spec = [("add", "add", "#16a34a"), ("edit", "edit", "#d97706"),
                ("delete", "delete", "#dc2626")]
        if with_move:
            spec += [("up", "up", "#6b7280"), ("down", "down", "#6b7280")]
        for key, icon, color in spec:
            b = QToolButton()
            b.setIcon(get_icon(icon, 20, color))
            b.setToolTip(TR("btn_" + key) if key in ("add", "edit", "delete", "up", "down") else key)
            b.setAutoRaise(True)
            self.buttons[key] = b
            lay.addWidget(b)
        if with_move:
            lay.addStretch(1)

    def set_enabled(self, key: str, enabled: bool) -> None:
        """按按钮名快捷设置启用/禁用（供列表页随选中态刷新）。"""
        if key in self.buttons:
            self.buttons[key].setEnabled(enabled)


def card(widget: QWidget) -> QWidget:
    """把内容包进圆角卡片容器。"""
    box = QWidget()
    box.setObjectName("card")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(16, 14, 16, 14)
    lay.addWidget(widget)
    return box
