"""标题\\文本页：6 个标题 + 2 个说明文本。"""
from __future__ import annotations

from PySide6.QtWidgets import QFormLayout, QGroupBox, QLineEdit, QVBoxLayout

from app.language import TR
from ui.tabs.base import BaseTab


class TabTitleText(BaseTab):
    """标题\\文本页。"""

    TITLE_FIELDS = [("win_title", "lbl_wintitle"), ("xpath_title", "lbl_xpathtitle"),
                    ("extract_title", "lbl_xtitle"), ("error_title", "lbl_errtitle"),
                    ("warn_title", "lbl_warntitle"), ("pwd_title", "lbl_pwdtitle")]
    TEXT_FIELDS = [("pwd_text", "lbl_pwdtext"), ("extract_cancel_text", "lbl_xcancel")]

    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)
        self.edits = {}
        grp_t = QGroupBox(TR("grp_title"))
        form_t = QFormLayout(grp_t)
        for attr, key in self.TITLE_FIELDS:
            e = QLineEdit()
            self._hook(e.textChanged)
            form_t.addRow(TR(key), e)
            self.edits[attr] = e
        grp_x = QGroupBox(TR("grp_text"))
        form_x = QFormLayout(grp_x)
        for attr, key in self.TEXT_FIELDS:
            e = QLineEdit()
            self._hook(e.textChanged)
            form_x.addRow(TR(key), e)
            self.edits[attr] = e
        root.addWidget(grp_t)
        root.addWidget(grp_x)
        root.addStretch(1)

    def collect(self, p) -> None:
        for attr, e in self.edits.items():
            setattr(p, attr, e.text())

    def apply(self, p) -> None:
        for attr, e in self.edits.items():
            e.setText(getattr(p, attr))
