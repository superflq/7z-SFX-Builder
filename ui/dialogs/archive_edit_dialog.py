"""压缩文件修改对话框（对应原版截图 3「压缩文件设置」）。

功能：
- 向现有 7z 压缩包增加文件 / 目录（7z a 更新）
- 勾选「仅使用指定文件夹中的文件或文件夹」时，用所选内容完全替换
  原压缩包内容（重建新包后整体替换）
- 支持拖放添加文件或文件夹
- 底部日志区展示 7z 输出
"""
from __future__ import annotations

import os
import subprocess
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from app.config_builder import SFXProject
from app.language import TR
from app.sfx_maker import _7z_args
from ui.icons import ICON_INK, get_icon


class ArchiveEditDialog(QDialog):
    def __init__(self, parent, project: SFXProject, app_dir: str):
        super().__init__(parent)
        self.project = project
        self.app_dir = app_dir
        self.setWindowTitle(TR("arcedit_title"))
        self.setMinimumSize(560, 480)
        self.setAcceptDrops(True)
        lay = QVBoxLayout(self)

        hint = QLabel(TR("arcedit_hint"))
        hint.setStyleSheet("color: #6b7280;")
        lay.addWidget(hint)

        self.list_files = QListWidget()
        self.list_files.setSelectionMode(QListWidget.ExtendedSelection)
        lay.addWidget(self.list_files, 1)

        self.chk_replace = QCheckBox(TR("arcedit_replace"))
        lay.addWidget(self.chk_replace)

        path_row = QHBoxLayout()
        path_row.addWidget(QLabel(TR("arcedit_archive")))
        self.inp_archive = QLineEdit(project.archive)
        path_row.addWidget(self.inp_archive, 1)
        btn_open = QPushButton()
        btn_open.setObjectName("iconBtn")
        btn_open.setIcon(get_icon("folder_open", 16, ICON_INK))
        btn_open.setToolTip(TR("btn_open_mainpath"))
        btn_open.clicked.connect(self._open_main_path)
        path_row.addWidget(btn_open)
        lay.addLayout(path_row)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        lay.addWidget(self.log, 1)

        btn_row = QHBoxLayout()
        for key, slot in (("btn_add_files", self._add_files),
                          ("btn_add_folder", self._add_folder),
                          ("btn_remove", self._remove),
                          ("btn_clear", self._clear)):
            b = QPushButton(TR(key))
            b.clicked.connect(slot)
            btn_row.addWidget(b)
        btn_row.addStretch(1)
        lay.addLayout(btn_row)

        box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        box.accepted.connect(self._save)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

        self._show_listing()

    def _show_listing(self):
        """打开时展示压缩包清单（对应原版底部 7z 输出区）。"""
        archive = self.inp_archive.text().strip()
        sevenzip = os.path.join(self.app_dir, "3rdParty", "7z.exe")
        if archive and os.path.isfile(archive) and os.path.isfile(sevenzip):
            r = subprocess.run([sevenzip, "l", archive], capture_output=True,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            self.log.setPlainText(
                (r.stdout.decode("utf-8", "replace")
                 + r.stderr.decode("utf-8", "replace")).strip())

    # ---- 拖放 ----
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            self._add_path(url.toLocalFile())

    # ---- 条目管理 ----
    def _add_path(self, path: str) -> bool:
        if not path or not os.path.exists(path):
            return False
        path = os.path.normpath(path)
        if path == self.inp_archive.text().strip():
            return False
        existing = {self.list_files.item(i).text()
                    for i in range(self.list_files.count())}
        if path in existing:
            return False
        self.list_files.addItem(path)
        return True

    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, TR("btn_add_files"), "",
                                                TR("all_files"))
        for p in paths:
            self._add_path(p)

    def _add_folder(self):
        path = QFileDialog.getExistingDirectory(self, TR("btn_add_folder"), "")
        self._add_path(path)

    def _remove(self):
        for item in self.list_files.selectedItems():
            self.list_files.takeItem(self.list_files.row(item))

    def _clear(self):
        self.list_files.clear()

    def _open_main_path(self):
        folder = os.path.dirname(self.inp_archive.text().strip())
        if os.path.isdir(folder):
            os.startfile(folder)

    def _log(self, text: str):
        self.log.appendPlainText(text)

    # ---- 保存 ----
    def _save(self):
        archive = self.inp_archive.text().strip()
        if not archive or not os.path.isfile(archive):
            self._log(TR("msg_file_missing", archive))
            return
        items = [self.list_files.item(i).text()
                 for i in range(self.list_files.count())]
        sevenzip = os.path.join(self.app_dir, "3rdParty", "7z.exe")
        if not os.path.isfile(sevenzip):
            self._log(TR("no_7z"))
            return
        try:
            if self.chk_replace.isChecked():
                ok = self._replace_archive(sevenzip, archive, items)
            else:
                ok = self._update_archive(sevenzip, archive, items)
        except subprocess.CalledProcessError as exc:
            self._log(exc.output.decode("utf-8", "replace") if exc.output else str(exc))
            return
        if not ok:
            return
        self.project.archive = archive
        self.accept()

    def _run_7z(self, sevenzip: str, args: list[str]) -> str:
        r = subprocess.run([sevenzip] + args, capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        out = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
        self._log(out)
        if r.returncode != 0:
            raise subprocess.CalledProcessError(r.returncode, "7z", output=r.stdout)
        return out

    def _update_archive(self, sevenzip, archive, items) -> bool:
        if not items:
            self._log(TR("arcedit_no_items"))
            return False
        self._run_7z(sevenzip, ["a", archive] + items)
        return True

    def _replace_archive(self, sevenzip, archive, items) -> bool:
        if not items:
            self._log(TR("arcedit_no_items"))
            return False
        tmpdir = tempfile.mkdtemp(prefix="7zSFB_arc_")
        new_arc = os.path.join(tmpdir, "rebuild.7z")
        lst = os.path.join(tmpdir, "list.lst")
        with open(lst, "w", encoding="utf-8") as f:
            f.write("\r\n".join(f'"{i}"' for i in items))
        try:
            args = ["a", new_arc, "@" + lst] + _7z_args(self.project).split()
            self._run_7z(sevenzip, args)
            os.replace(new_arc, archive)
        finally:
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)
        return True
