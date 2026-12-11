"""版本信息编辑器（12 字段）。

约定：VersionInfoDialog.get_data(parent, vi) -> 对话框实例或 None；
Accepted 时读取 dlg.data。
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QVBoxLayout,
)

from app.config_builder import VersionInfo
from app.language import TR

# (VersionInfo 字段, TR 键)
VER_FIELDS = [
    ("file_version", "ver_fileversion"), ("company_name", "ver_company"),
    ("comments", "ver_comments"), ("file_description", "ver_filedesc"),
    ("product_version", "ver_prodver"), ("product_name", "ver_prodname"),
    ("legal_copyright", "ver_copyright"), ("legal_trademarks", "ver_trademarks"),
    ("internal_name", "ver_internal"), ("original_file_name", "ver_original"),
    ("special_build", "ver_special"), ("private_build", "ver_private"),
]


class VersionInfoDialog(QDialog):
    def __init__(self, parent=None, vi: VersionInfo | None = None):
        super().__init__(parent)
        vi = vi or VersionInfo()
        self.setWindowTitle(TR("ver_title"))
        self.setMinimumWidth(440)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.edits = {}
        for attr, key in VER_FIELDS:
            e = QLineEdit(getattr(vi, attr))
            form.addRow(TR(key), e)
            self.edits[attr] = e
        lay.addLayout(form)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
        self.data: VersionInfo | None = None

    def accept(self):
        self.data = VersionInfo(**{attr: e.text() for attr, e in self.edits.items()})
        super().accept()

    @staticmethod
    def get_data(parent, vi: VersionInfo | None):
        dlg = VersionInfoDialog(parent, vi)
        dlg.exec()
        return dlg if dlg.result() == QDialog.Accepted else None
