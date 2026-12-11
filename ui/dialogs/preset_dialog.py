"""预置管理器（对话框文本 10 字段的保存/应用/重命名/删除）。

唯一允许直接读写 project 的对话框（需与 Settings 持久化联动）。
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QInputDialog, QListWidget,
    QMessageBox, QPushButton, QVBoxLayout,
)

from app.language import TR
from app.settings import PRESET_FIELDS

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
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        btn_row = QHBoxLayout()
        btn_add = QPushButton(TR("preset_add"))
        btn_add.clicked.connect(self.on_add)
        btn_apply = QPushButton(TR("preset_apply"))
        btn_apply.setObjectName("primary")
        btn_apply.clicked.connect(self.on_apply)
        btn_edit = QPushButton(TR("preset_edit"))
        btn_edit.clicked.connect(self.on_rename)
        btn_del = QPushButton(TR("preset_del"))
        btn_del.clicked.connect(self.on_delete)
        for b in (btn_add, btn_apply, btn_edit, btn_del):
            btn_row.addWidget(b)
        lay.addLayout(btn_row)
        box = QDialogButtonBox(QDialogButtonBox.Close)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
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

    @staticmethod
    def open_manager(parent, settings, project):
        dlg = PresetManagerDialog(parent, settings, project)
        dlg.exec()
        return dlg
