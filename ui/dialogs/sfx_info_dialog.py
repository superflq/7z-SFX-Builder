"""SFX 模块信息展示对话框（对应原版截图 4「7z SFX」信息框）。

读取模块 PE 的版本资源（version.dll 权威解析），展示：
SFX 模块版权 / 7-Zip 版权 / 支持的压缩方法与构建选项等
（即模块自身的 FileDescription / CompanyName / ProductVersion 等字段）。
"""
from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QLabel, QGridLayout, QVBoxLayout,
)

from app.language import TR
from app.win_resources import read_versioninfo_fields

_FIELDS = [
    ("FileDescription", "sfxinfo_desc"),
    ("FileVersion", "sfxinfo_filever"),
    ("ProductName", "sfxinfo_prodname"),
    ("ProductVersion", "sfxinfo_prodver"),
    ("CompanyName", "sfxinfo_company"),
    ("LegalCopyright", "sfxinfo_copyright"),
    ("Comments", "sfxinfo_comments"),
    ("InternalName", "sfxinfo_internal"),
    ("OriginalFileName", "sfxinfo_original"),
    ("LegalTrademarks", "sfxinfo_trademarks"),
]


class SfxInfoDialog(QDialog):
    def __init__(self, parent, module_path: str):
        super().__init__(parent)
        self.setWindowTitle("7z SFX")
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        grid = QGridLayout()
        grid.setVerticalSpacing(6)
        row = 0
        info = read_versioninfo_fields(module_path) or {}
        for key, tr_key in _FIELDS:
            if not info.get(key):
                continue
            lbl = QLabel(f"<b>{TR(tr_key)}：</b>")
            lbl.setAlignment(Qt.AlignRight | Qt.AlignTop)
            val = QLabel(info[key])
            val.setWordWrap(True)
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid.addWidget(lbl, row, 0)
            grid.addWidget(val, row, 1)
            row += 1
        if row == 0:
            grid.addWidget(QLabel(TR("sfxinfo_none")), row, 0, 1, 2)
            row += 1
        size_lbl = QLabel(TR("sfxinfo_size",
                             os.path.getsize(module_path) // 1024))
        grid.addWidget(size_lbl, row, 0, 1, 2)
        row += 1
        # 语言代码页
        if info.get("_translation"):
            grid.addWidget(QLabel(TR("sfxinfo_translation", info["_translation"])),
                           row, 0, 1, 2)
        lay.addLayout(grid)
        box = QDialogButtonBox(QDialogButtonBox.Ok)
        box.accepted.connect(self.accept)
        lay.addWidget(box)
