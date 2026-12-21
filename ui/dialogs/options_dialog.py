"""程序选项对话框（5 项复选 + 界面语言 + 7z.exe 路径 + UPX + 导出设置）。

约定：OptionsDialog.get_options(parent, settings, opts: dict)
-> 对话框实例或 None；Accepted 时读取 dlg.options（dict，键与
Settings.load_main() 一致，x/y 由调用方补充）。
"""
from __future__ import annotations

import os
import shutil

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout,
)

from app.language import TR
from app.paths import display_path, resolve_path
from ui.widgets import PathInput

OPT_CHECKS = [
    ("auto_select_module", "opts_automod"),
    ("ignore_empty_vers", "opts_novers"),
    ("auto_sfx_path", "opts_autosfx"),
    ("overwrite_sfx", "opts_owsfx"),
    ("use_upx", "opts_use_upx"),
]

# 下拉显示文本 → Settings.ini 原版值（保证原版程序可读）
LANG_ITEMS = [("中文", "Chinese"), ("English", "English")]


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
        # 程序相关项
        for attr, key in OPT_CHECKS[:1]:
            chk = QCheckBox(TR(key))
            chk.setChecked(bool(opts.get(attr)))
            lay_p.addRow(chk)
            self.checks[attr] = chk
        # 界面语言：默认中文，未知值按中文处理
        self.cmb_lang = QComboBox()
        for label, _value in LANG_ITEMS:
            self.cmb_lang.addItem(label, _value)
        current_lang = opts.get("lang", "Chinese")
        idx = next((i for i, (_label, value) in enumerate(LANG_ITEMS)
                    if value == current_lang), 0)
        self.cmb_lang.setCurrentIndex(idx)
        self._initial_lang = LANG_ITEMS[idx][1]
        lay_p.addRow(QLabel(TR("opts_lang")), self.cmb_lang)
        # 7z.exe 路径（留空即由 SFXBuilder 使用 app_dir/3rdParty/7z.exe）。
        # 界面按「相对主程序目录」简洁展示实际使用的程序；保存时还原为
        # 绝对路径，等于随包路径则归一化为空串（main_window.on_options）。
        self.inp_7z = PathInput(mode="file", filters=TR("filter_exe"),
                                display_dir=self._app_dir())
        self.inp_7z.setText(display_path(
            opts.get("7z_path", "") or self._bundled_7z(), self._app_dir()))
        lay_p.addRow(TR("opts_7z"), self.inp_7z)
        # UPX 路径：与 7z.exe 同语义（空 = 随包 3rdParty/UPX/upx.exe）
        self.inp_upx_path = PathInput(mode="file", filters=TR("filter_exe"),
                                      display_dir=self._app_dir())
        self.inp_upx_path.setText(display_path(
            opts.get("upx_path", "") or self._bundled_upx(), self._app_dir()))
        lay_p.addRow(TR("opts_upx_path"), self.inp_upx_path)
        lay.addWidget(grp_prog)

        grp_sfx = QGroupBox(TR("opts_grp_sfx"))
        lay_s = QFormLayout(grp_sfx)
        for attr, key in OPT_CHECKS[1:]:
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

    def _app_dir(self) -> str:
        """主程序目录（无主窗口时按当前目录兜底）。"""
        app_dir = getattr(self.window(), "app_dir", "") if self.window() else ""
        return app_dir or os.getcwd()

    def _bundled_7z(self) -> str:
        """随包 7z.exe 路径。"""
        return os.path.join(self._app_dir(), "3rdParty", "7z.exe")

    def _bundled_upx(self) -> str:
        """随包 upx.exe 路径。"""
        return os.path.join(self._app_dir(), "3rdParty", "UPX", "upx.exe")

    def accept(self):
        self.options = {attr: chk.isChecked() for attr, chk in self.checks.items()}
        self.options["7z_path"] = resolve_path(self.inp_7z.text(), self._app_dir())
        self.options["upx_path"] = resolve_path(self.inp_upx_path.text(),
                                                self._app_dir())
        self.options["upx_commands"] = self.inp_upx.text()
        selected = self.cmb_lang.currentData() or "Chinese"
        self.options["lang"] = selected
        # 仅在语言确实改变时提示重启，避免无条件弹窗
        if selected != self._initial_lang:
            QMessageBox.information(self, TR("info"), TR("msg_lang_restart"))
        super().accept()

    def on_export(self):
        """另存 Settings.ini 副本。"""
        path, _ = QFileDialog.getSaveFileName(self, TR("opts_export_ini"),
                                              os.path.join(os.getcwd(), "Settings.ini"),
                                              TR("filter_cfg"))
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
