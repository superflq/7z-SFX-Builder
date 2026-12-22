"""通用控件：路径输入框（带浏览按钮）、列表操作按钮组、卡片容器、变量插入按钮。"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLineEdit, QMenu, QPushButton, QPlainTextEdit,
    QToolButton, QVBoxLayout, QWidget,
)

from ui.theme import ACCENT
from ui.icons import ICON_INK, get_icon
from app.language import TR
from app.paths import display_path, resolve_path


# 7zSD 模块变量表（仅模块参数内可用；文档 docs/configinfo.html）
SFX_VARIABLES = [
    ("%%T", "var_t_desc"),
    ("%%S", "var_s_desc"),
    ("%CommonDesktop%", "var_common_desktop"),
    ("%CommonDocuments%", "var_common_documents"),
    ("%MyDocuments%", "var_my_documents"),
    ("%MyDocs%", "var_mydocs_alias"),
    ("%UserDesktop%", "var_user_desktop"),
    ("SfxFolderNN", "var_sfxfolder"),
]


class VarInsertButton(QToolButton):
    """模块变量下拉插入器：把 %%T / %%S / SfxFolderNN 等插入目标输入框光标处。"""

    def __init__(self, target: QWidget, parent=None):
        super().__init__(parent)
        self.target = target
        self.setObjectName("iconBtn")
        self.setIcon(get_icon("key", 16, ICON_INK))
        self.setToolTip(TR("var_insert_tip"))
        self.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self)
        for value, desc_key in SFX_VARIABLES:
            act = menu.addAction(f"{value}　—　{TR(desc_key)}")
            act.triggered.connect(lambda _=False, v=value: self._insert(v))
        self.setMenu(menu)

    def _insert(self, value: str):
        w = self.target
        if isinstance(w, QPlainTextEdit):
            w.textCursor().insertText(value)
            w.setFocus()
        elif isinstance(w, QLineEdit):
            pos = w.cursorPosition()
            text = w.text()
            w.setText(text[:pos] + value + text[pos:])
            w.setCursorPosition(pos + len(value))
            w.setFocus()


class PathInput(QWidget):
    """路径输入 + 浏览按钮 + 可选快捷菜单按钮（对应原版金色小按钮）。"""

    def __init__(self, placeholder="", mode="file", filters="", parent=None,
                 extra_buttons=False, show_info=False, info_callback=None,
                 display_dir=None):
        super().__init__(parent)
        self.mode = mode  # file / save / dir
        self.filters = filters or TR("all_files")
        # display_dir：主程序目录。设置后「浏览」行为走简洁化闭环——
        # 对话框起点用当前文本还原出的绝对路径，选完后按相对 display_dir
        # 的简洁形式回填（如 .\3rdParty\7z.exe），与初始展示语义一致。
        self.display_dir = display_dir
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        lay.addWidget(self.edit, 1)
        if extra_buttons:
            btn_key = QToolButton()
            btn_key.setIcon(get_icon("key", 16, ICON_INK))
            btn_key.setToolTip(TR("browse"))
            btn_key.clicked.connect(self.browse)
            lay.addWidget(btn_key)
            btn_info = QToolButton()
            btn_info.setIcon(get_icon("info", 16, ICON_INK))
            btn_info.setToolTip(TR("info"))
            btn_info.clicked.connect(lambda: info_callback() if info_callback else None)
            lay.addWidget(btn_info)
        self.btn = QPushButton(TR("browse"))
        self.btn.setObjectName("iconBtn")
        self.btn.setIcon(get_icon("folder", 16, ICON_INK))
        self.btn.clicked.connect(self.browse)
        lay.addWidget(self.btn)

    def browse(self):
        cur = self.edit.text() or os.getcwd()
        if self.display_dir:
            # 相对展示值（.\3rdParty\7z.exe）还原为绝对路径作起点，
            # 否则文件对话框会相对进程 cwd 解析，落错目录。
            cur = resolve_path(cur, self.display_dir) or os.getcwd()
        if self.mode == "dir":
            path = QFileDialog.getExistingDirectory(self, TR("browse"), cur)
        elif self.mode == "save":
            path, _ = QFileDialog.getSaveFileName(self, TR("browse"), cur, self.filters)
        else:
            path, _ = QFileDialog.getOpenFileName(self, TR("browse"), cur, self.filters)
        if path:
            self.edit.setText(
                display_path(path, self.display_dir) if self.display_dir else path)

    def text(self):
        return self.edit.text()

    def setText(self, t):
        self.edit.setText(t)


class ListButtons(QWidget):
    """添加/编辑/删除/上移/下移 垂直按钮组（图标+文字）。"""
    actions = ("add", "edit", "delete", "up", "down")

    def __init__(self, parent=None, with_move=True):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.buttons = {}
        # 「添加」是列表页唯一主操作（listPrimary 蓝底白字），其余统一单色墨图标；
        # 危险操作（删除）图标用红墨 + QSS danger 描边双重表达。
        spec = [("add", "add", "#ffffff", "listPrimary"),
                ("edit", "edit", ICON_INK, ""),
                ("delete", "delete", "#b91c1c", "danger")]
        if with_move:
            spec += [("up", "up", ICON_INK, ""), ("down", "down", ICON_INK, "")]
        for key, icon, color, objname in spec:
            label_key = "btn_del" if key == "delete" else "btn_" + key
            b = QPushButton(f" {TR(label_key)}")
            b.setIcon(get_icon(icon, 16, color))
            b.setToolTip(TR(label_key))
            if objname:
                b.setObjectName(objname)
            self.buttons[key] = b
            lay.addWidget(b)
            if key == "add":
                lay.addSpacing(8)   # 主操作组 / 选中操作组 两簇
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
    lay.setContentsMargins(16, 16, 16, 16)
    lay.addWidget(widget)
    return box
