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

# 随软件附带的内置文案方案（只读，可应用/导出；不写入用户 Settings.ini）。
# 覆盖 SFX 最常见的五类场景，名字按界面语言切换（Name=中文 / NameEn=英文）。
# 字段与 PRESET_FIELDS 一致，值为标题\文本页 + 对话框页的 9 个文案。
BUILTIN_PRESETS: list[dict] = [
    {
        "Name": "标准安装向导（内置）", "NameEn": "Standard Installer (built-in)",
        "Title": "安装向导", "ExtractPathTitle": "选择安装位置",
        "ExtractTitle": "正在安装，请稍候…", "ExtractCancelText": "取消",
        "BeginPrompt": "即将安装本程序，是否继续？",
        "ExtractPathText": "请选择目标文件夹：",
        "ExtractDialogText": "正在解压文件，请勿关闭窗口。",
        "CancelPrompt": "确定要取消安装吗？",
        "FinishMessage": "安装完成！",
    },
    {
        "Name": "绿色软件解压（内置）", "NameEn": "Portable Extract (built-in)",
        "Title": "解压程序", "ExtractPathTitle": "选择解压位置",
        "ExtractTitle": "正在解压…", "ExtractCancelText": "取消",
        "BeginPrompt": "将程序解压到指定文件夹，是否继续？",
        "ExtractPathText": "请选择解压目标文件夹：",
        "ExtractDialogText": "正在解压，请勿关闭窗口。",
        "CancelPrompt": "确定要取消解压吗？",
        "FinishMessage": "解压完成，可直接运行主程序。",
    },
    {
        "Name": "静默部署（内置）", "NameEn": "Silent Deploy (built-in)",
        "Title": "", "ExtractPathTitle": "",
        "ExtractTitle": "", "ExtractCancelText": "",
        "BeginPrompt": "", "ExtractPathText": "",
        "ExtractDialogText": "", "CancelPrompt": "", "FinishMessage": "",
    },
    {
        "Name": "英文安装向导（内置）", "NameEn": "English Installer (built-in)",
        "Title": "Setup Wizard", "ExtractPathTitle": "Choose Install Location",
        "ExtractTitle": "Installing, please wait…", "ExtractCancelText": "Cancel",
        "BeginPrompt": "This will install the application. Continue?",
        "ExtractPathText": "Select the destination folder:",
        "ExtractDialogText": "Extracting files, please do not close this window.",
        "CancelPrompt": "Are you sure you want to cancel the installation?",
        "FinishMessage": "Installation complete!",
    },
    {
        "Name": "更新补丁安装（内置）", "NameEn": "Update Patch (built-in)",
        "Title": "更新程序", "ExtractPathTitle": "选择安装位置",
        "ExtractTitle": "正在应用更新…", "ExtractCancelText": "取消",
        "BeginPrompt": "即将安装更新补丁，是否继续？",
        "ExtractPathText": "请选择程序安装目录：",
        "ExtractDialogText": "正在更新文件，请勿关闭窗口。",
        "CancelPrompt": "确定要取消更新吗？",
        "FinishMessage": "更新完成！",
    },
]
for _i, _d in enumerate(BUILTIN_PRESETS):
    _d["_builtin"] = True
    _d["_section"] = f"Builtin_{_i + 1}"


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
        """列表 = 用户预置（可增删改）+ 内置方案（只读，末尾）。"""
        self.list.clear()
        self._items: list[dict] = []
        for d in self.settings.load_presets():
            self._items.append(d)
            self.list.addItem(d.get("Name") or d["_section"])
        for d in BUILTIN_PRESETS:
            self._items.append(d)
            name = d.get("NameEn", "") if TR.get_lang() == "en" else d["Name"]
            self.list.addItem(name)

    def _current_preset(self):
        row = self.list.currentRow()
        items = getattr(self, "_items", [])
        if 0 <= row < len(items):
            return items[row]
        return None

    @staticmethod
    def _is_builtin(d: dict | None) -> bool:
        return bool(d and d.get("_builtin"))

    def _is_builtin_row(self, row: int) -> bool:
        """行号是否落在内置区（用户预置数量之后）。"""
        return row >= len(self.settings.load_presets())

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
        if self._is_builtin(d):
            QMessageBox.information(self, TR("info"), TR("preset_builtin_readonly"))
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
        if self._is_builtin_row(row):
            QMessageBox.information(self, TR("info"), TR("preset_builtin_readonly"))
            return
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
