"""杂项对话框：关于 + 构建进度（BuildWorker QThread + 步骤日志，P1-8）。"""
from __future__ import annotations

import copy
import os
import platform
import subprocess
import zipfile

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

from app.language import TR
from app.sfx_maker import MakeSFXError, SFXBuilder
from ui.theme import TEXT_SUB

# report 键 -> TR 文案键（§7.5 映射表）
STEP_TEXT = {
    "prepare": "msfx_prepare", "create_arc": "msfx_create_arc",
    "arc_ok": "msfx_arc_ok", "file_missing": "msg_file_missing",
    "icon": "msfx_icon_do", "icon_ok": "msfx_icon_ok",
    "icon_fail": "msfx_icon_fail", "version": "msfx_ver_do",
    "version_ok": "msfx_ver_ok", "version_fail": "msfx_ver_fail",
    "upx": "msfx_upx_do", "upx_ok": "msfx_upx_ok", "upx_fail": "msfx_upx_fail",
    "build": "msfx_build_do", "done": "msfx_done", "no_7z": "msfx_no7z",
    "arc_fail": "msfx_arc_fail",
}

# MakeSFXError.message 错误键 -> TR 文案键
ERROR_TEXT = {
    "external_config_missing": "msfx_cfg_missing",
    "sfx_name_bad": "msg_sfx_name_bad", "sfxmod_missing": "msg_sfxmod_missing",
    "sfxmod_bad": "msg_sfxmod_bad", "no_archive": "msg_select_archive",
    "arc_fail": "msfx_arc_fail", "ext_cfg_invalid": "msfx_cfg_invalid",
    "build_fail": "msfx_build_fail", "no_7z": "msfx_no7z",
    "upx_fail": "msfx_upx_fail",
}

STEP_COUNT = 7
_COLOR = {0: "#6b7280", 1: "#16a34a", 2: "#dc2626"}


class BuildWorker(QThread):
    """后台构建线程：持有 project 快照，经信号回报进度。"""

    log = Signal(str, int, str)   # (report key, kind, extra)
    done = Signal(str)
    fail = Signal(str)

    def __init__(self, project, app_dir: str, ignore_empty_vers: bool = False,
                 parent=None):
        super().__init__(parent)
        self.project = copy.deepcopy(project)
        self.app_dir = app_dir
        self.ignore_empty_vers = ignore_empty_vers

    def _report(self, key: str, kind: int = 0, extra=None):
        self.log.emit(key, kind, "" if extra is None else str(extra))

    def run(self):
        try:
            # 程序选项：跳过空白版本信息条目（仅作用于线程内 project 快照）
            if (self.ignore_empty_vers and self.project.include_version
                    and self.project.version_info.is_empty()):
                self.project.include_version = False
            builder = SFXBuilder(self.project, self.app_dir, report=self._report)
            path = builder.build()
            self.done.emit(path)
        except MakeSFXError as exc:
            self.fail.emit(exc.message)
        except Exception as exc:  # 兜底：任何异常都不应让线程崩溃
            self.fail.emit(str(exc) or "msfx_fail")


class BuildProgressDialog(QDialog):
    """模态进度对话框：进度条 + 步骤日志 + 打开文件位置。"""

    def __init__(self, parent=None, project=None, app_dir: str = "",
                 ignore_empty_vers: bool = False):
        super().__init__(parent)
        self.setWindowTitle(TR("msfx_title"))
        self.setMinimumWidth(520)
        self.exe_path = ""
        self._last_err = ""
        lay = QVBoxLayout(self)
        self.bar = QProgressBar()
        self.bar.setRange(0, STEP_COUNT)
        self.bar.setValue(0)
        lay.addWidget(self.bar)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(200)
        lay.addWidget(self.log_view, 1)
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        # 构建失败后出现：导出诊断包（版本/环境/配置/日志 zip），便于远程支持
        self.btn_diag = QPushButton(TR("diag_export"))
        self.btn_diag.setIcon(self._icon("save"))
        self.btn_diag.clicked.connect(self.on_export_diagnostics)
        self.btn_diag.setVisible(False)
        btn_row.addWidget(self.btn_diag)
        self.btn_open = QPushButton(TR("open_file_location"))
        self.btn_open.setObjectName("primary")
        self.btn_open.setIcon(self._icon("folder"))
        self.btn_open.clicked.connect(self.on_open_location)
        self.btn_open.setVisible(False)
        btn_row.addWidget(self.btn_open)
        self.btn_close = QPushButton(TR("close"))
        self.btn_close.setEnabled(False)
        self.btn_close.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_close)
        lay.addLayout(btn_row)

        self.worker = BuildWorker(project, app_dir, ignore_empty_vers=ignore_empty_vers,
                                  parent=self)
        self.worker.log.connect(self.append_log)
        self.worker.done.connect(self.on_done)
        self.worker.fail.connect(self.on_fail)
        self.worker.finished.connect(self._on_worker_finished)
        self.worker.start()

    @staticmethod
    def _icon(name):
        from ui.icons import ICON_INK, get_icon
        return get_icon(name, 16, ICON_INK)

    def append_log(self, key: str, kind: int, extra: str):
        step = self.bar.value() + 1 if kind == 0 else self.bar.value()
        self.bar.setValue(min(step, STEP_COUNT))
        tr_key = STEP_TEXT.get(key, key)
        text = TR(tr_key, extra) if extra else TR(tr_key)
        color = _COLOR.get(kind, "#6b7280")
        self.log_view.appendHtml(
            f'<span style="color:{color};">{_escape(text)}</span>')

    def on_done(self, exe_path: str):
        self.exe_path = exe_path
        self.bar.setValue(STEP_COUNT)
        self.btn_open.setVisible(True)
        self.btn_close.setEnabled(True)

    def on_fail(self, err_key: str):
        self._last_err = err_key
        tr_key = ERROR_TEXT.get(err_key, err_key)
        QMessageBox.critical(self, TR("error"), TR(tr_key))
        self.btn_diag.setVisible(True)
        self.btn_close.setEnabled(True)

    def on_export_diagnostics(self):
        """导出诊断包 zip：程序/环境信息 + 构建配置 + 步骤日志。"""
        p = self.worker.project
        app_dir = self.worker.app_dir
        module = os.path.join(app_dir, "3rdParty", "Modules",
                              p.default_module + ".sfx") if p.use_default_module \
            else p.sfx_module
        sevenzip = os.path.join(app_dir, "3rdParty", "7z.exe")
        upx = os.path.join(app_dir, "3rdParty", "upx.exe")
        info = "\r\n".join([
            "7z SFX Builder 诊断包 / Diagnostics",
            f"时间: {__import__('datetime').datetime.now().isoformat(timespec='seconds')}",
            f"程序: {TR('app_title')}",
            f"系统: {platform.platform()}",
            f"app_dir: {app_dir}",
            f"错误键: {self._last_err or '-'}",
            f"默认模块: {module}  存在={os.path.isfile(module) if module else False}",
            f"7z.exe: {sevenzip}  存在={os.path.isfile(sevenzip)}",
            f"upx.exe: {upx}  存在={os.path.isfile(upx)}",
            "",
            "---- 构建日志 ----",
            self.log_view.toPlainText(),
        ])
        path, _ = QFileDialog.getSaveFileName(
            self, TR("diag_export"), "sfx_diagnostics.zip", "ZIP (*.zip)")
        if not path:
            return
        try:
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("diagnostics.txt", info)
                try:
                    _, full = __import__("app.config_builder",
                                         fromlist=["build_config"]).build_config(p)
                    z.writestr("config.txt", full)
                except Exception as exc:
                    z.writestr("config.txt", f"config build failed: {exc}")
            QMessageBox.information(self, TR("info"), TR("diag_done", path))
        except OSError as exc:
            QMessageBox.critical(self, TR("error"), TR("diag_fail", str(exc)))

    def _on_worker_finished(self):
        self.btn_close.setEnabled(True)

    def on_open_location(self):
        if self.exe_path:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(self.exe_path)])

    def reject(self):
        # 构建线程结束后才允许关闭
        if self.worker.isRunning():
            return
        super().reject()


def _escape(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


class AboutDialog(QDialog):
    """关于对话框。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(TR("about_title"))
        self.setMinimumWidth(420)
        self.setMaximumWidth(460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 12)
        lay.setSpacing(8)
        card = QWidget()
        card.setObjectName("card")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(16, 16, 16, 16)
        label = QLabel(TR("about_text"))
        label.setAlignment(Qt.AlignCenter)
        label.setWordWrap(True)
        card_lay.addWidget(label, 1)
        lay.addWidget(card, 1)
        box = QDialogButtonBox(QDialogButtonBox.Close)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
