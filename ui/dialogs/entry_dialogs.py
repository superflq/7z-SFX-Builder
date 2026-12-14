"""4 个条目编辑对话框：运行 / 删除 / 快捷方式 / 环境变量。

统一约定：静态工厂 XxxDialog.get_entry(parent, entry|None) -> 对话框实例或 None；
调用方检查 dlg.result() == Accepted 后读取 dlg.entry。
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QGridLayout, QGroupBox, QHBoxLayout, QLineEdit, QMessageBox, QPushButton,
    QRadioButton, QVBoxLayout, QWidget,
)

from app.config_builder import DeleteEntry, EnvEntry, RunEntry, ShortcutEntry
from app.language import TR
from ui.widgets import VarInsertButton


def _ok_cancel(dlg: QDialog) -> QDialogButtonBox:
    box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    box.accepted.connect(dlg.accept)
    box.rejected.connect(dlg.reject)
    # 确认是对话框的主操作：升级为 primary，主次分明
    box.button(QDialogButtonBox.Ok).setObjectName("primary")
    return box


def _require(dlg: QDialog, value: str) -> bool:
    """必填校验：为空弹警告并返回 False。"""
    if not value.strip():
        QMessageBox.warning(dlg, TR("warning"), TR("msg_field_required"))
        return False
    return True


class RunDialog(QDialog):
    """运行程序编辑器（参数/前缀/文件/命令/引号）。"""

    PREFIXES = ["forcenowait:", "hidcon:", "nowait:", "waitall:", "runas:",
                "x64:", "x86:"]
    PARAMS = ["RunProgram", "RunProgramN", "AutoInstall", "AutoInstallN",
              "ExecuteFile", "ExecuteOnLoad", "PreExtract", "PreExtractN"]

    def __init__(self, parent=None, entry: RunEntry | None = None):
        super().__init__(parent)
        e = entry or RunEntry()
        self.setWindowTitle(TR("run_title_edit") if entry else TR("run_title"))
        self.setMinimumWidth(440)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 12)
        form = QFormLayout()
        self.cmb_param = QComboBox()
        self.cmb_param.addItems(self.PARAMS)
        self.cmb_param.setCurrentText(e.param if e.param in self.PARAMS
                                      else "RunProgram")
        form.addRow(TR("run_param"), self.cmb_param)
        # 前缀 + 编辑按钮
        pre_row = QHBoxLayout()
        self.inp_prefix = QLineEdit(e.prefix)
        pre_row.addWidget(self.inp_prefix, 1)
        btn_prefix = QPushButton(TR("run_prefix_title"))
        btn_prefix.clicked.connect(self.on_edit_prefix)
        pre_row.addWidget(btn_prefix)
        form.addRow(TR("run_prefix"), pre_row)
        # 文件（带浏览 + 模块变量插入）
        file_row = QHBoxLayout()
        self.inp_file = QLineEdit(e.file)
        file_row.addWidget(self.inp_file, 1)
        file_row.addWidget(VarInsertButton(self.inp_file))
        btn_file = QPushButton(TR("browse"))
        btn_file.setObjectName("iconBtn")
        btn_file.clicked.connect(self.on_browse_file)
        file_row.addWidget(btn_file)
        form.addRow(TR("run_file"), file_row)
        self.inp_cmd = QLineEdit(e.command)
        form.addRow(TR("run_command"), self.inp_cmd)
        self.chk_quote = QCheckBox(TR("use_quote"))
        self.chk_quote.setChecked(e.quote)
        form.addRow(self.chk_quote)
        lay.addLayout(form)
        lay.addWidget(_ok_cancel(self))
        self.entry: RunEntry | None = None
        self.inp_file.setFocus()

    def on_browse_file(self):
        path, _ = QFileDialog.getOpenFileName(self, TR("browse"),
                                              self.inp_file.text(), TR("all_files"))
        if path:
            self.inp_file.setText(path)

    def on_edit_prefix(self):
        current = self.inp_prefix.text()
        chosen = PrefixDialog.get_prefix(self, current)
        if chosen is not None:
            self.inp_prefix.setText(chosen)

    def accept(self):
        if not _require(self, self.inp_file.text()):
            return
        self.entry = RunEntry(
            param=self.cmb_param.currentText(),
            prefix=self.inp_prefix.text().strip(),
            file=self.inp_file.text().strip(),
            command=self.inp_cmd.text(),
            quote=self.chk_quote.isChecked(),
        )
        super().accept()

    @staticmethod
    def get_entry(parent, entry: RunEntry | None):
        dlg = RunDialog(parent, entry)
        dlg.exec()
        return dlg if dlg.result() == QDialog.Accepted else None


class PrefixDialog(QDialog):
    """运行前缀编辑器（常用前缀勾选）。"""

    def __init__(self, parent=None, prefix: str = ""):
        super().__init__(parent)
        self.setWindowTitle(TR("run_prefix_title"))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 12)
        self.checks = {}
        for p in RunDialog.PREFIXES:
            chk = QCheckBox(p)
            chk.setChecked(p in prefix)
            lay.addWidget(chk)
            self.checks[p] = chk
        lay.addWidget(_ok_cancel(self))
        self.result_prefix: str | None = None

    def accept(self):
        self.result_prefix = "".join(p for p, c in self.checks.items() if c.isChecked())
        super().accept()

    @staticmethod
    def get_prefix(parent, prefix: str):
        dlg = PrefixDialog(parent, prefix)
        dlg.exec()
        return dlg.result_prefix if dlg.result() == QDialog.Accepted else None


class DeleteDialog(QDialog):
    """删除文件编辑器（参数/路径/引号）。"""

    PARAMS = ["Delete", "DeleteN"]

    def __init__(self, parent=None, entry: DeleteEntry | None = None):
        super().__init__(parent)
        e = entry or DeleteEntry()
        self.setWindowTitle(TR("del_title_edit") if entry else TR("del_title"))
        self.setMinimumWidth(440)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 12)
        form = QFormLayout()
        self.cmb_param = QComboBox()
        self.cmb_param.addItems(self.PARAMS)
        self.cmb_param.setCurrentText(e.param if e.param in self.PARAMS else "Delete")
        form.addRow(TR("del_param"), self.cmb_param)
        path_row = QHBoxLayout()
        self.inp_path = QLineEdit(e.path)
        path_row.addWidget(self.inp_path, 1)
        path_row.addWidget(VarInsertButton(self.inp_path))
        btn = QPushButton(TR("browse"))
        btn.setObjectName("iconBtn")
        btn.clicked.connect(self.on_browse)
        path_row.addWidget(btn)
        form.addRow(TR("del_file"), path_row)
        self.chk_quote = QCheckBox(TR("use_quote"))
        self.chk_quote.setChecked(e.quote)
        form.addRow(self.chk_quote)
        lay.addLayout(form)
        lay.addWidget(_ok_cancel(self))
        self.entry: DeleteEntry | None = None

    def on_browse(self):
        path = QFileDialog.getExistingDirectory(self, TR("browse"), self.inp_path.text())
        if path:
            self.inp_path.setText(path)

    def accept(self):
        if not _require(self, self.inp_path.text()):
            return
        self.entry = DeleteEntry(
            param=self.cmb_param.currentText(),
            path=self.inp_path.text().strip(),
            quote=self.chk_quote.isChecked(),
        )
        super().accept()

    @staticmethod
    def get_entry(parent, entry: DeleteEntry | None):
        dlg = DeleteDialog(parent, entry)
        dlg.exec()
        return dlg if dlg.result() == QDialog.Accepted else None


class ShortcutDialog(QDialog):
    """快捷方式编辑器（位置/用户 + 8 个字段）。"""

    PARAMS = ["Shortcut", "ShortcutN"]
    POS_KEYS = [("D", "shc_pos_desktop"), ("S", "shc_pos_startmenu"),
                ("P", "shc_pos_programs"), ("Q", "shc_pos_startup")]

    def __init__(self, parent=None, entry: ShortcutEntry | None = None):
        super().__init__(parent)
        e = entry or ShortcutEntry()
        self.setWindowTitle(TR("shc_title_edit") if entry else TR("shc_title"))
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 12)
        lay.setSpacing(8)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form.setHorizontalSpacing(12)
        self.cmb_param = QComboBox()
        self.cmb_param.addItems(self.PARAMS)
        self.cmb_param.setCurrentText(e.param if e.param in self.PARAMS else "Shortcut")
        form.addRow(TR("shc_param"), self.cmb_param)
        # 创建位置 + 目标用户
        grp_pos = QGroupBox(TR("shc_pos"))
        row_pos = QHBoxLayout()
        self.rb_pos = []
        for code, key in self.POS_KEYS:
            rb = QRadioButton(TR(key))
            if e.position.startswith(code):
                rb.setChecked(True)
            row_pos.addWidget(rb)
            self.rb_pos.append(rb)
        row_pos.addStretch(1)
        grp_pos.setLayout(row_pos)
        form.addRow(grp_pos)
        grp_user = QGroupBox(TR("shc_user"))
        row_user = QHBoxLayout()
        self.rb_cur = QRadioButton(TR("shc_user_cur"))
        self.rb_all = QRadioButton(TR("shc_user_all"))
        (self.rb_all if e.position.endswith("a") else self.rb_cur).setChecked(True)
        row_user.addWidget(self.rb_cur)
        row_user.addWidget(self.rb_all)
        row_user.addStretch(1)
        grp_user.setLayout(row_user)
        form.addRow(grp_user)
        # 8 个文本字段（source/workdir/iconfile 支持模块变量插入），按「目标 / 图标」分组
        self.inps = {}
        grp_main = QGroupBox(TR("shc_grp_main"))
        form_main = QFormLayout(grp_main)
        form_main.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form_main.setHorizontalSpacing(12)
        form_main.setVerticalSpacing(8)
        grp_icon = QGroupBox(TR("shc_grp_icon"))
        form_icon = QFormLayout(grp_icon)
        form_icon.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        form_icon.setHorizontalSpacing(12)
        form_icon.setVerticalSpacing(8)
        for attr, key, browse in (
            ("source", "shc_source", True), ("command", "shc_base", False),
            ("target", "shc_target", False), ("desc", "shc_desc", False),
            ("name", "shc_name", False), ("workdir", "shc_workdir", True),
            ("iconfile", "shc_iconfile", True), ("iconindex", "shc_iconindex", False),
        ):
            inp = QLineEdit(getattr(e, attr))
            self.inps[attr] = inp
            dst = form_icon if attr.startswith("icon") else form_main
            if browse:
                row = QHBoxLayout()
                row.setSpacing(6)
                row.addWidget(inp, 1)
                row.addWidget(VarInsertButton(inp))
                btn = QPushButton(TR("browse"))
                btn.setObjectName("iconBtn")
                btn.clicked.connect(lambda _=False, a=attr: self.on_browse(a))
                row.addWidget(btn)
                dst.addRow(TR(key), row)
            else:
                dst.addRow(TR(key), inp)
        lay.addLayout(form)
        lay.addWidget(grp_main)
        lay.addWidget(grp_icon)
        lay.addWidget(_ok_cancel(self))
        self.entry: ShortcutEntry | None = None

    def on_browse(self, attr: str):
        inp = self.inps[attr]
        if attr == "workdir":
            path = QFileDialog.getExistingDirectory(self, TR("browse"), inp.text())
        else:
            path, _ = QFileDialog.getOpenFileName(self, TR("browse"), inp.text(),
                                                  TR("all_files"))
        if path:
            inp.setText(path)

    def accept(self):
        if not _require(self, self.inps["source"].text()):
            return
        pos_code = next((c for c, rb in zip([p[0] for p in self.POS_KEYS], self.rb_pos)
                         if rb.isChecked()), "D")
        pos_code += "a" if self.rb_all.isChecked() else "u"
        self.entry = ShortcutEntry(
            param=self.cmb_param.currentText(),
            position=pos_code,
            **{attr: inp.text() for attr, inp in self.inps.items()},
        )
        super().accept()

    @staticmethod
    def get_entry(parent, entry: ShortcutEntry | None):
        dlg = ShortcutDialog(parent, entry)
        dlg.exec()
        return dlg if dlg.result() == QDialog.Accepted else None


class EnvDialog(QDialog):
    """环境变量编辑器（变量名/变量值）。"""

    def __init__(self, parent=None, entry: EnvEntry | None = None):
        super().__init__(parent)
        e = entry or EnvEntry()
        self.setWindowTitle(TR("env_title_edit") if entry else TR("env_title"))
        self.setMinimumWidth(440)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 12)
        form = QFormLayout()
        self.inp_name = QLineEdit(e.name)
        form.addRow(TR("env_name"), self.inp_name)
        self.inp_value = QLineEdit(e.value)
        form.addRow(TR("env_value"), self.inp_value)
        lay.addLayout(form)
        lay.addWidget(_ok_cancel(self))
        self.entry: EnvEntry | None = None

    def accept(self):
        if not _require(self, self.inp_name.text()):
            return
        self.entry = EnvEntry(name=self.inp_name.text().strip(),
                              value=self.inp_value.text())
        super().accept()

    @staticmethod
    def get_entry(parent, entry: EnvEntry | None):
        dlg = EnvDialog(parent, entry)
        dlg.exec()
        return dlg if dlg.result() == QDialog.Accepted else None
