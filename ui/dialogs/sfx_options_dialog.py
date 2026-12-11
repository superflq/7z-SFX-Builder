"""7-Zip 压缩选项对话框（等级/方式/字典/固实，对应截图 13）。

约定：SfxOptionsDialog.get_options(parent, level, method, dict, block)
-> 对话框实例或 None；Accepted 时读取 dlg.options（dict）。
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QVBoxLayout,
)

from app.language import TR

LEVELS = ["Store", "Fastest", "Fast", "Normal", "Maximum", "Ultra"]
METHODS = ["LZMA", "LZMA2", "PPMd", "BZip2", "Deflate", "Deflate64"]
DICTS = ["1 MB", "2 MB", "4 MB", "8 MB", "16 MB", "32 MB", "64 MB",
         "128 MB", "256 MB"]
BLOCKS = ["Solid", "1 MB", "2 MB", "4 MB", "8 MB", "16 MB", "32 MB", "64 MB"]


class SfxOptionsDialog(QDialog):
    def __init__(self, parent=None, level="Ultra", method="LZMA2",
                 dict_size="64 MB", block="Solid"):
        super().__init__(parent)
        self.setWindowTitle(TR("sfxopt_title"))
        self.setMinimumWidth(360)
        lay = QVBoxLayout(self)
        form = QFormLayout()

        def _combo(items, current):
            cmb = QComboBox()
            cmb.addItems(items)
            cmb.setCurrentText(current if current in items else items[-1])
            return cmb

        self.cmb_level = _combo(LEVELS, level)
        self.cmb_method = _combo(METHODS, method)
        self.cmb_dict = _combo(DICTS, dict_size)
        self.cmb_block = _combo(BLOCKS, block)
        form.addRow(TR("sfxopt_level"), self.cmb_level)
        form.addRow(TR("sfxopt_method"), self.cmb_method)
        form.addRow(TR("sfxopt_dict"), self.cmb_dict)
        form.addRow(TR("sfxopt_block"), self.cmb_block)
        lay.addLayout(form)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
        self.options: dict | None = None

    def accept(self):
        self.options = {
            "level": self.cmb_level.currentText(),
            "method": self.cmb_method.currentText(),
            "dict": self.cmb_dict.currentText(),
            "block": self.cmb_block.currentText(),
        }
        super().accept()

    @staticmethod
    def get_options(parent, level, method, dict_size, block):
        dlg = SfxOptionsDialog(parent, level, method, dict_size, block)
        dlg.exec()
        return dlg if dlg.result() == QDialog.Accepted else None
