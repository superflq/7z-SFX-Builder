"""预置版本信息编辑器（12 字段，持久化于 Settings.ini [VersionPreset] 节）。

约定：VersionPresetDialog.edit(parent, settings) -> 对话框实例或 None；
Accepted 时预置已写回 settings。打开 exe 包 / 配置文件时，非空预置字段
按「预置已配置即默认覆盖」原则写入工程版本信息
（见 main_window._apply_version_preset），空字段不影响原值。
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QVBoxLayout,
)

from app.config_builder import VersionInfo
from app.language import TR
from ui.dialogs.version_dialog import VER_FIELDS


class VersionPresetDialog(QDialog):
    def __init__(self, parent=None, settings=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle(TR("verpreset_title"))
        self.setMinimumWidth(460)
        vi = settings.load_version_preset() if settings is not None else VersionInfo()
        lay = QVBoxLayout(self)
        tip = QLabel(TR("verpreset_tip"))
        tip.setWordWrap(True)
        lay.addWidget(tip)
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
        if self.settings is not None:
            self.settings.save_version_preset(self.data)
        super().accept()

    @staticmethod
    def edit(parent, settings):
        dlg = VersionPresetDialog(parent, settings)
        dlg.exec()
        return dlg if dlg.result() == QDialog.Accepted else None
