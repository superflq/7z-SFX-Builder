"""程序选项对话框（6 项复选 + 7z.exe 路径 + UPX + 导出设置）。

约定：OptionsDialog.get_options(parent, settings, opts: dict)
-> 对话框实例或 None；Accepted 时读取 dlg.options（dict，键与
Settings.load_main() 一致，x/y 由调用方补充）。
"""
from __future__ import annotations

import os
import shutil

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QLineEdit, QMessageBox, QPushButton, QVBoxLayout,
)

from app.language import TR
from ui.widgets import PathInput

OPT_CHECKS = [
    ("auto_select_module", "opts_automod"),
    ("integrate_context", "opts_integrate"),
    ("ignore_empty_vers", "opts_novers"),
    ("auto_sfx_path", "opts_autosfx"),
    ("overwrite_sfx", "opts_owsfx"),
    ("use_upx", "opts_use_upx"),
]


class OptionsDialog(QDialog):
    def __init__(self, parent=None, settings=None, opts: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle(TR("opts_title"))
        self.settings = settings
        opts = opts or {}
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)

        grp_prog = QGroupBox(TR("opts_grp_prog"))
        lay_p = QFormLayout(grp_prog)
        self.checks = {}
        # 程序相关两项
        for attr, key in OPT_CHECKS[:2]:
            chk = QCheckBox(TR(key))
            chk.setChecked(bool(opts.get(attr)))
            lay_p.addRow(chk)
            self.checks[attr] = chk
        # 7z.exe 路径
        self.inp_7z = PathInput(mode="file", filters=TR("filter_exe"))
        self.inp_7z.setText(opts.get("7z_path", ""))
        lay_p.addRow(TR("opts_7z"), self.inp_7z)
        lay.addWidget(grp_prog)

        grp_sfx = QGroupBox(TR("opts_grp_sfx"))
        lay_s = QFormLayout(grp_sfx)
        for attr, key in OPT_CHECKS[2:]:
            chk = QCheckBox(TR(key))
            chk.setChecked(bool(opts.get(attr)))
            lay_s.addRow(chk)
            self.checks[attr] = chk
        self.inp_upx = QLineEdit(opts.get("upx_commands", "--best --all-methods"))
        lay_s.addRow(TR("opts_upx_cmd"), self.inp_upx)
        lay.addWidget(grp_sfx)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_export = QPushButton(TR("opts_export"))
        btn_export.clicked.connect(self.on_export)
        btn_row.addWidget(btn_export)
        lay.addLayout(btn_row)

        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
        self.options: dict | None = None

    def accept(self):
        self.options = {attr: chk.isChecked() for attr, chk in self.checks.items()}
        self.options["7z_path"] = self.inp_7z.text()
        self.options["upx_commands"] = self.inp_upx.text()
        super().accept()

    def on_export(self):
        """另存 Settings.ini 副本。"""
        path, _ = QFileDialog.getSaveFileName(self, TR("opts_export_ini"),
                                              os.path.join(os.getcwd(), "Settings.ini"),
                                              TR("filter_ini"))
        if not path:
            return
        try:
            shutil.copyfile(self.settings.path, path)
            QMessageBox.information(self, TR("info"), TR("msg_saved", path))
        except OSError as exc:
            QMessageBox.critical(self, TR("error"), str(exc))

    @staticmethod
    def get_options(parent, settings, opts: dict | None):
        dlg = OptionsDialog(parent, settings, opts)
        dlg.exec()
        return dlg if dlg.result() == QDialog.Accepted else None
