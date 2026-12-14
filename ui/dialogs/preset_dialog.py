"""预置管理器（对话框文本 10 字段的保存/应用/重命名/删除/导出/导入）。

唯一允许直接读写 project 的对话框（需与 Settings 持久化联动）。
分享机制：预置可导出为 .sfxpreset 文件（JSON，含全部字段），
他人可导入使用；完整工程模板则通过 .cfg 配置文件（含 7zSFXBuilder_*
附加行，另存为/打开即可）分享。
"""
from __future__ import annotations

import io
import json
import os

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QInputDialog,
    QLabel, QListWidget, QMessageBox, QPushButton, QVBoxLayout,
)

from app.language import TR
from app.settings import PRESET_FIELDS

PRESET_FILE_TYPE = "7zSFXBuilder preset"
PRESET_FILE_VERSION = 1

# Preset 键 -> SFXProject 字段
PRESET_MAP = {
    "Title": "win_title", "ExtractPathTitle": "xpath_title",
    "ExtractTitle": "extract_title", "ExtractCancelText": "extract_cancel_text",
    "BeginPrompt": "begin_prompt", "ExtractPathText": "extract_path_text",
    "ExtractDialogText": "extract_dialog_text", "CancelPrompt": "cancel_prompt",
    "FinishMessage": "finish_message",
}


class PresetManagerDialog(QDialog):
    def __init__(self, parent=None, settings=None, project=None):
        super().__init__(parent)
        self.setWindowTitle(TR("preset_title"))
        self.settings = settings
        self.project = project
        self.setMinimumSize(420, 360)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 12)
        lay.setSpacing(8)
        # 顶部工具行：导入/导出（低频）放列表上方，底部只留主操作
        tool_row = QHBoxLayout()
        tool_row.setSpacing(6)
        tip = QLabel(TR("preset_share_tip"))
        tip.setWordWrap(True)
        tip.setObjectName("caption")
        tool_row.addWidget(tip, 1)
        btn_export = QPushButton(TR("preset_export"))
        btn_export.clicked.connect(self.on_export)
        tool_row.addWidget(btn_export)
        btn_import = QPushButton(TR("preset_import"))
        btn_import.clicked.connect(self.on_import)
        tool_row.addWidget(btn_import)
        lay.addLayout(tool_row)
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_add = QPushButton(TR("preset_add"))
        btn_add.clicked.connect(self.on_add)
        btn_apply = QPushButton(TR("preset_apply"))
        btn_apply.setObjectName("primary")
        btn_apply.clicked.connect(self.on_apply)
        btn_edit = QPushButton(TR("preset_edit"))
        btn_edit.clicked.connect(self.on_rename)
        btn_del = QPushButton(TR("preset_del"))
        btn_del.setObjectName("danger")
        btn_del.clicked.connect(self.on_delete)
        btn_row.addWidget(btn_add)
        btn_row.addStretch(1)
        btn_row.addWidget(btn_apply)
        btn_row.addWidget(btn_edit)
        btn_row.addWidget(btn_del)
        lay.addLayout(btn_row)
        self._reload()

    def _reload(self):
        self.list.clear()
        for d in self.settings.load_presets():
            self.list.addItem(d.get("Name") or d["_section"])

    def _current_preset(self):
        row = self.list.currentRow()
        presets = self.settings.load_presets()
        if 0 <= row < len(presets):
            return presets[row]
        return None

    def _preset_from_project(self, name: str) -> dict:
        d = {"Name": name}
        for key, attr in PRESET_MAP.items():
            d[key] = getattr(self.project, attr, "")
        return d

    def on_add(self):
        name, ok = QInputDialog.getText(self, TR("preset_title"), TR("preset_name"))
        if not ok or not name.strip():
            return
        presets = self.settings.load_presets()
        presets.append(self._preset_from_project(name.strip()))
        self.settings.save_presets(presets)
        self._reload()

    def on_apply(self):
        d = self._current_preset()
        if not d:
            QMessageBox.information(self, TR("info"), TR("msg_preset_empty"))
            return
        for key, attr in PRESET_MAP.items():
            setattr(self.project, attr, d.get(key, ""))
        self.accept()

    def on_rename(self):
        d = self._current_preset()
        if not d:
            return
        name, ok = QInputDialog.getText(self, TR("preset_title"), TR("preset_name"),
                                        text=d.get("Name", ""))
        if not ok or not name.strip():
            return
        presets = self.settings.load_presets()
        row = self.list.currentRow()
        presets[row]["Name"] = name.strip()
        self.settings.save_presets(presets)
        self._reload()

    def on_delete(self):
        row = self.list.currentRow()
        presets = self.settings.load_presets()
        if not (0 <= row < len(presets)):
            return
        del presets[row]
        self.settings.save_presets(presets)
        self._reload()

    # ---- 分享：导出 / 导入 ----
    def on_export(self):
        d = self._current_preset()
        if not d:
            QMessageBox.information(self, TR("info"), TR("msg_preset_empty"))
            return
        path, _ = QFileDialog.getSaveFileName(
            self, TR("preset_export"), d.get("Name", "preset") + ".sfxpreset",
            "7z SFX Builder 预置 (*.sfxpreset)")
        if not path:
            return
        data = {"type": PRESET_FILE_TYPE, "version": PRESET_FILE_VERSION,
                "fields": {k: d.get(k, "") for k in PRESET_FIELDS}}
        with io.open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        QMessageBox.information(self, TR("info"), TR("preset_exported", path))

    def on_import(self):
        path, _ = QFileDialog.getOpenFileName(
            self, TR("preset_import"), "", "7z SFX Builder 预置 (*.sfxpreset);;所有文件 (*.*)")
        if not path:
            return
        try:
            with io.open(path, encoding="utf-8-sig") as f:
                data = json.load(f)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, TR("error"), str(exc))
            return
        fields = data.get("fields") if isinstance(data, dict) else None
        if data.get("type") != PRESET_FILE_TYPE or not isinstance(fields, dict):
            QMessageBox.warning(self, TR("warning"), TR("preset_bad_file"))
            return
        name = (fields.get("Name") or
                os.path.splitext(os.path.basename(path))[0] or
                TR("preset_imported"))
        presets = self.settings.load_presets()
        d = {"Name": name}
        for key in PRESET_FIELDS:
            d[key] = str(fields.get(key, ""))
        presets.append(d)
        self.settings.save_presets(presets)
        self._reload()
        QMessageBox.information(self, TR("info"), TR("preset_imported_done", name))

    @staticmethod
    def open_manager(parent, settings, project):
        dlg = PresetManagerDialog(parent, settings, project)
        dlg.exec()
        return dlg
