"""九个标签页：BaseTab 抽象 + TabMain/TabTitleText/TabDialogs/TabRun/TabDelete/
TabShortcuts/TabEnv/TabOutput/TabSfxFile；4 个列表页共用 ListTabBase。

约定：每页实现 collect(project)/apply(project) 双向同步；
所有可编辑控件的变更信号统一连接自身 changed 信号，由 MainWindow 刷新输出页。
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QFileDialog, QFormLayout, QGridLayout,
    QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
    QMenu, QMessageBox, QPlainTextEdit, QPushButton, QRadioButton, QSpinBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.config_builder import (
    DeleteEntry, EnvEntry, RunEntry, ShortcutEntry, SFXProject, build_config,
)
from app.language import TR
from app.sfx_maker import MakeSFXError, run_test
from ui.icons import get_icon
from ui.theme import TEXT_SUB
from ui.widgets import ListButtons, PathInput, card


class BaseTab(QWidget):
    """标签页抽象基类。"""

    changed = Signal()

    def __init__(self, project: SFXProject | None = None, parent=None):
        super().__init__(parent)
        self._project = project

    # ---- 子类必须实现 ----
    def collect(self, project: SFXProject) -> None:
        raise NotImplementedError

    def apply(self, project: SFXProject) -> None:
        raise NotImplementedError

    # ---- 可选覆写 ----
    def reset_defaults(self) -> None:
        self.apply(SFXProject())
        self.changed.emit()

    def _hook(self, signal) -> None:
        """把控件变更信号连到 changed。"""
        signal.connect(self.changed)


def _quote_item(quote: bool) -> QTableWidgetItem:
    item = QTableWidgetItem(TR("yes") if quote else TR("no"))
    item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
    return item


class TabMain(BaseTab):
    """主菜单页。"""

    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        # 替换模式 / 安装模式 两组单选
        modes = QHBoxLayout()
        grp_overwrite = QGroupBox(TR("grp_overwrite"))
        lay_o = QVBoxLayout(grp_overwrite)
        self.rb_om = []
        for i, key in enumerate(("om_all", "om_skip", "om_old")):
            rb = QRadioButton(TR(key))
            rb.setChecked(i == 0)
            self._hook(rb.toggled)
            lay_o.addWidget(rb)
            self.rb_om.append(rb)
        grp_install = QGroupBox(TR("grp_install"))
        lay_i = QVBoxLayout(grp_install)
        self.rb_im = []
        for i, key in enumerate(("im_normal", "im_nocancel", "im_silent")):
            rb = QRadioButton(TR(key))
            rb.setChecked(i == 0)
            self._hook(rb.toggled)
            lay_i.addWidget(rb)
            self.rb_im.append(rb)
        modes.addWidget(grp_overwrite)
        modes.addWidget(grp_install)
        root.addLayout(modes)

        # 解压路径 + 临时模式
        path_row = QHBoxLayout()
        path_row.addWidget(QLabel(TR("lbl_instpath")))
        self.inp_path = PathInput(mode="dir")
        self._hook(self.inp_path.edit.textChanged)
        path_row.addWidget(self.inp_path, 1)
        self.chk_temp = QCheckBox(TR("chk_tempmode"))
        self.chk_temp.setChecked(True)
        self._hook(self.chk_temp.toggled)
        path_row.addWidget(self.chk_temp)
        root.addLayout(path_row)

        # GUIFlags / MiscFlags
        flags_row = QHBoxLayout()
        flags_row.addWidget(QLabel(TR("lbl_gfflags")))
        self.inp_gf = QLineEdit()
        self._hook(self.inp_gf.textChanged)
        flags_row.addWidget(self.inp_gf, 1)
        self.inp_mf = QLineEdit()
        self.inp_mf.setPlaceholderText(TR("lbl_miscflags").rstrip("：:"))
        self._hook(self.inp_mf.textChanged)
        flags_row.addWidget(self.inp_mf, 1)
        btn_flags = QPushButton()
        btn_flags.setObjectName("iconBtn")
        btn_flags.setIcon(get_icon("options", 18))
        btn_flags.setToolTip(TR("gm_title"))
        btn_flags.clicked.connect(self.on_flags_dialog)
        flags_row.addWidget(btn_flags)
        root.addLayout(flags_row)

        # 复选 + 数字微调
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft)
        self.chk_locked = QCheckBox(TR("chk_skiplocked"))
        self._hook(self.chk_locked.toggled)
        form.addRow(self.chk_locked)
        self.chk_selfdel = QCheckBox(TR("chk_selfdelete"))
        self._hook(self.chk_selfdel.toggled)
        form.addRow(self.chk_selfdel)

        def _num_row(chk_key, lo, hi):
            chk = QCheckBox(TR(chk_key))
            self._hook(chk.toggled)
            spin = QSpinBox()
            spin.setRange(lo, hi)
            spin.setEnabled(False)
            self._hook(spin.valueChanged)
            chk.toggled.connect(spin.setEnabled)
            return chk, spin

        self.chk_bpt, self.spin_bpt = _num_row("chk_bpt", 0, 99999)
        form.addRow(self.chk_bpt, self.spin_bpt)
        self.chk_xdw, self.spin_xdw = _num_row("chk_xdw", 0, 9999)
        form.addRow(self.chk_xdw, self.spin_xdw)
        self.chk_xpw, self.spin_xpw = _num_row("chk_xpw", 0, 9999)
        form.addRow(self.chk_xpw, self.spin_xpw)
        self.chk_vns, self.spin_vns = _num_row("chk_vns", 0, 1)
        form.addRow(self.chk_vns, self.spin_vns)
        root.addLayout(form)
        root.addStretch(1)

    def on_flags_dialog(self):
        from ui.dialogs.guiflags_dialog import GuiFlagsDialog
        dlg = GuiFlagsDialog.get_flags(self, self.inp_gf.text(), self.inp_mf.text(),
                                       settings=self.window().settings
                                       if hasattr(self.window(), "settings") else None)
        if dlg:
            self.inp_gf.setText(dlg.gui_flags)
            self.inp_mf.setText(dlg.misc_flags)

    def collect(self, p: SFXProject) -> None:
        p.overwrite_mode = next((i for i, rb in enumerate(self.rb_om) if rb.isChecked()), 0)
        p.install_mode = next((i for i, rb in enumerate(self.rb_im) if rb.isChecked()), 0)
        p.install_path = self.inp_path.text()
        p.temp_mode = self.chk_temp.isChecked()
        p.gui_flags = self.inp_gf.text().strip()
        p.misc_flags = self.inp_mf.text().strip()
        p.skip_locked = self.chk_locked.isChecked()
        p.self_delete = self.chk_selfdel.isChecked()
        p.bpt_enabled, p.bpt = self.chk_bpt.isChecked(), self.spin_bpt.value()
        p.xdw_enabled, p.xdw = self.chk_xdw.isChecked(), self.spin_xdw.value()
        p.xpw_enabled, p.xpw = self.chk_xpw.isChecked(), self.spin_xpw.value()
        p.vns_enabled, p.vns = self.chk_vns.isChecked(), self.spin_vns.value()

    def apply(self, p: SFXProject) -> None:
        for i, rb in enumerate(self.rb_om):
            rb.setChecked(i == p.overwrite_mode)
        for i, rb in enumerate(self.rb_im):
            rb.setChecked(i == p.install_mode)
        self.inp_path.setText(p.install_path)
        self.chk_temp.setChecked(p.temp_mode)
        self.inp_gf.setText(p.gui_flags)
        self.inp_mf.setText(p.misc_flags)
        self.chk_locked.setChecked(p.skip_locked)
        self.chk_selfdel.setChecked(p.self_delete)
        self.chk_bpt.setChecked(p.bpt_enabled)
        self.spin_bpt.setValue(p.bpt)
        self.chk_xdw.setChecked(p.xdw_enabled)
        self.spin_xdw.setValue(p.xdw)
        self.chk_xpw.setChecked(p.xpw_enabled)
        self.spin_xpw.setValue(p.xpw)
        self.chk_vns.setChecked(p.vns_enabled)
        self.spin_vns.setValue(p.vns)


class TabTitleText(BaseTab):
    """标题\\文本页。"""

    TITLE_FIELDS = [("win_title", "lbl_wintitle"), ("xpath_title", "lbl_xpathtitle"),
                    ("extract_title", "lbl_xtitle"), ("error_title", "lbl_errtitle"),
                    ("warn_title", "lbl_warntitle"), ("pwd_title", "lbl_pwdtitle")]
    TEXT_FIELDS = [("pwd_text", "lbl_pwdtext"), ("extract_cancel_text", "lbl_xcancel")]

    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)
        self.edits = {}
        grp_t = QGroupBox(TR("grp_title"))
        form_t = QFormLayout(grp_t)
        for attr, key in self.TITLE_FIELDS:
            e = QLineEdit()
            self._hook(e.textChanged)
            form_t.addRow(TR(key), e)
            self.edits[attr] = e
        grp_x = QGroupBox(TR("grp_text"))
        form_x = QFormLayout(grp_x)
        for attr, key in self.TEXT_FIELDS:
            e = QLineEdit()
            self._hook(e.textChanged)
            form_x.addRow(TR(key), e)
            self.edits[attr] = e
        root.addWidget(grp_t)
        root.addWidget(grp_x)
        root.addStretch(1)

    def collect(self, p: SFXProject) -> None:
        for attr, e in self.edits.items():
            setattr(p, attr, e.text())

    def apply(self, p: SFXProject) -> None:
        for attr, e in self.edits.items():
            e.setText(getattr(p, attr))


DIALOG_FIELDS = [("begin_prompt", "dlg_begin"), ("extract_path_text", "dlg_xpath"),
                 ("extract_dialog_text", "dlg_extract"), ("cancel_prompt", "dlg_cancel"),
                 ("finish_message", "dlg_finish"), ("help_text", "dlg_help")]


class TabDialogs(BaseTab):
    """对话框页：6 分类文本 + 测试。"""

    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        self.window_ref = None  # 由 MainWindow 注入
        self._texts = {}
        self._cur = 0
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)
        self.list = QListWidget()
        self.list.setObjectName("sidebar")
        self.list.setFixedWidth(150)
        for _, key in DIALOG_FIELDS:
            self.list.addItem(TR(key))
        self.list.currentRowChanged.connect(self.on_switch)
        root.addWidget(self.list)
        right = QVBoxLayout()
        self.edit = QPlainTextEdit()
        self.edit.textChanged.connect(self._on_text_changed)
        right.addWidget(self.edit, 1)
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_test = QPushButton(TR("dlg_test"))
        btn_test.setObjectName("primary")
        btn_test.setIcon(get_icon("play", 16))
        btn_test.clicked.connect(self.on_test)
        btn_row.addWidget(btn_test)
        right.addLayout(btn_row)
        root.addLayout(right, 1)

    def _on_text_changed(self):
        if 0 <= self._cur < len(DIALOG_FIELDS):
            self._texts[DIALOG_FIELDS[self._cur][0]] = self.edit.toPlainText()
        self.changed.emit()

    def on_switch(self, row: int):
        if row < 0:
            return
        # 暂存当前文本
        if 0 <= self._cur < len(DIALOG_FIELDS):
            self._texts[DIALOG_FIELDS[self._cur][0]] = self.edit.toPlainText()
        self._cur = row
        self.edit.blockSignals(True)
        self.edit.setPlainText(self._texts.get(DIALOG_FIELDS[row][0], ""))
        self.edit.blockSignals(False)

    def on_test(self):
        """用 TEST.SFX 实测当前分类对话框。"""
        if self.window_ref is None:
            return
        self.collect(self.window_ref.project)
        basic, _ = build_config(self.window_ref.project)
        try:
            run_test(self.window_ref.app_dir, basic, self._cur + 1)
        except MakeSFXError as exc:
            self.window_ref.show_error(exc.message)
        except OSError as exc:
            QMessageBox.warning(self, TR("error"), str(exc))

    def collect(self, p: SFXProject) -> None:
        # 编辑区当前文本已实时暂存，全量写回
        if 0 <= self._cur < len(DIALOG_FIELDS):
            self._texts[DIALOG_FIELDS[self._cur][0]] = self.edit.toPlainText()
        for attr, _ in DIALOG_FIELDS:
            setattr(p, attr, self._texts.get(attr, ""))

    def apply(self, p: SFXProject) -> None:
        self._texts = {attr: getattr(p, attr) for attr, _ in DIALOG_FIELDS}
        self.list.blockSignals(True)
        self.list.setCurrentRow(self._cur)
        self.list.blockSignals(False)
        self.edit.blockSignals(True)
        self.edit.setPlainText(self._texts.get(DIALOG_FIELDS[self._cur][0], ""))
        self.edit.blockSignals(False)


class ListTabBase(BaseTab):
    """列表页基类：左侧竖排操作按钮 + 右侧表格。"""

    columns: list = []          # (标题 TR 键, 取值函数)
    entry_title_add = ""
    entry_title_edit = ""

    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)
        self.buttons = ListButtons()
        self.buttons.buttons["add"].clicked.connect(self.on_add)
        self.buttons.buttons["edit"].clicked.connect(self.on_edit)
        self.buttons.buttons["delete"].clicked.connect(self.on_delete)
        self.buttons.buttons["up"].clicked.connect(lambda: self.on_move(-1))
        self.buttons.buttons["down"].clicked.connect(lambda: self.on_move(1))
        root.addWidget(self.buttons)
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.columns))
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels([TR(k) for k, _ in self.columns])
        # 列头/内容自适应宽度：默认固定列宽会截断中文列头（如"文件/文件夹路径"）；
        # 末列拉伸填满表格右侧空白。关闭点击表头排序：排序只重排视图不动数据
        # 列表，会与 entries() 顺序错位导致编辑错行。
        hdr = self.table.horizontalHeader()
        self.table.setSortingEnabled(False)
        hdr.setSectionResizeMode(QHeaderView.ResizeToContents)
        hdr.setStretchLastSection(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.itemSelectionChanged.connect(self.selection_state)
        self.table.cellDoubleClicked.connect(lambda *_: self.on_edit())
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.on_context_menu)
        root.addWidget(self.table, 1)
        self.selection_state()

    # ---- 数据访问 ----
    def entries(self) -> list:
        raise NotImplementedError

    def make_item(self, entry) -> list:
        """entry -> 行单元格列表。"""
        return []

    # ---- 槽 ----
    def on_add(self):
        dlg = self.create_dialog(None)
        if dlg and dlg.result():
            self.entries().append(dlg.entry)
            self.after_change()

    def on_edit(self, *_args):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.entries()):
            return
        dlg = self.create_dialog(self.entries()[row])
        if dlg and dlg.result():
            self.entries()[row] = dlg.entry
            self.after_change()

    def on_delete(self):
        row = self.table.currentRow()
        if 0 <= row < len(self.entries()):
            del self.entries()[row]
            self.after_change()

    def on_move(self, delta: int):
        row = self.table.currentRow()
        lst = self.entries()
        new = row + delta
        if 0 <= row < len(lst) and 0 <= new < len(lst):
            lst[row], lst[new] = lst[new], lst[row]
            self.refresh_table()
            self.table.selectRow(new)
            self.changed.emit()

    def on_context_menu(self, pos):
        menu = QMenu(self)
        act_add = QAction(TR("btn_add"), menu)
        act_edit = QAction(TR("btn_edit"), menu)
        act_del = QAction(TR("btn_del"), menu)
        act_add.triggered.connect(self.on_add)
        act_edit.triggered.connect(self.on_edit)
        act_del.triggered.connect(self.on_delete)
        for a in (act_add, act_edit, act_del):
            menu.addAction(a)
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def after_change(self):
        self.refresh_table()
        self.selection_state()
        self.changed.emit()

    def refresh_table(self):
        lst = self.entries()
        self.table.setRowCount(len(lst))
        for r, entry in enumerate(lst):
            for c, value in enumerate(self.make_item(entry)):
                item = value if isinstance(value, QTableWidgetItem) \
                    else QTableWidgetItem(str(value))
                item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self.table.setItem(r, c, item)

    def selection_state(self):
        has = self.table.currentRow() >= 0
        self.buttons.set_enabled("edit", has)
        self.buttons.set_enabled("delete", has)
        row = self.table.currentRow()
        self.buttons.set_enabled("up", has and row > 0)
        self.buttons.set_enabled("down", has and 0 <= row < len(self.entries()) - 1)

    def collect(self, p: SFXProject) -> None:
        pass  # 列表数据直接存于 project 列表

    def apply(self, p: SFXProject) -> None:
        self.refresh_table()
        self.selection_state()

    def reset_defaults(self) -> None:
        # 清空条目列表（保持 list 对象引用被 project 重新持有）
        self.entries().clear()
        self.refresh_table()
        self.changed.emit()


class TabRun(ListTabBase):
    columns = [("col_param", None), ("col_prefix", None), ("col_file", None),
               ("col_command", None), ("col_quote", None)]
    entry_title_add = "run_title"
    entry_title_edit = "run_title_edit"

    def entries(self):
        return self._project.run_entries if self._project else []

    def make_item(self, e: RunEntry):
        return [e.param, e.prefix, e.file, e.command,
                _quote_item(e.quote)]

    def create_dialog(self, entry):
        from ui.dialogs.entry_dialogs import RunDialog
        return RunDialog.get_entry(self, entry)


class TabDelete(ListTabBase):
    columns = [("col_param", None), ("col_path", None), ("col_quote", None)]
    entry_title_add = "del_title"
    entry_title_edit = "del_title_edit"

    def entries(self):
        return self._project.delete_entries if self._project else []

    def make_item(self, e: DeleteEntry):
        return [e.param, e.path, _quote_item(e.quote)]

    def create_dialog(self, entry):
        from ui.dialogs.entry_dialogs import DeleteDialog
        return DeleteDialog.get_entry(self, entry)


class TabShortcuts(ListTabBase):
    columns = [("col_param", None), ("col_position", None), ("col_source", None),
               ("col_command", None), ("col_target", None), ("col_desc", None),
               ("col_name", None), ("col_workdir", None), ("col_iconfile", None),
               ("col_iconindex", None)]
    entry_title_add = "shc_title"
    entry_title_edit = "shc_title_edit"

    def entries(self):
        return self._project.shortcut_entries if self._project else []

    def make_item(self, e: ShortcutEntry):
        return [e.param, e.position, e.source, e.command, e.target, e.desc,
                e.name, e.workdir, e.iconfile, e.iconindex]

    def create_dialog(self, entry):
        from ui.dialogs.entry_dialogs import ShortcutDialog
        return ShortcutDialog.get_entry(self, entry)


class TabEnv(ListTabBase):
    columns = [("col_name", None), ("col_value", None)]
    entry_title_add = "env_title"
    entry_title_edit = "env_title_edit"

    def entries(self):
        return self._project.env_entries if self._project else []

    def make_item(self, e: EnvEntry):
        return [e.name, e.value]

    def create_dialog(self, entry):
        from ui.dialogs.entry_dialogs import EnvDialog
        return EnvDialog.get_entry(self, entry)


class TabOutput(BaseTab):
    """输出页：只读展示 basic 配置 + 复制按钮。"""

    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setLineWrapMode(QPlainTextEdit.NoWrap)
        root.addWidget(self.text, 1)
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn = QPushButton(TR("btn_copy"))
        btn.setIcon(get_icon("copy", 16))
        btn.clicked.connect(self.on_copy)
        btn_row.addWidget(btn)
        root.addLayout(btn_row)

    def on_copy(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.text.toPlainText())

    def set_text(self, basic: str):
        self.text.setPlainText(basic)

    def collect(self, p: SFXProject) -> None:
        pass

    def apply(self, p: SFXProject) -> None:
        pass


class TabSfxFile(BaseTab):
    """自解压文件页。"""

    make_requested = Signal()

    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)

        # 配置文件
        cfg_row = QHBoxLayout()
        cfg_row.addWidget(QLabel(TR("lbl_cfgfile")))
        self.chk_extcfg = QCheckBox(TR("chk_use_extcfg"))
        self._hook(self.chk_extcfg.toggled)
        cfg_row.addWidget(self.chk_extcfg)
        cfg_row.addStretch(1)
        root.addLayout(cfg_row)
        self.inp_cfg = PathInput(mode="file", filters=TR("filter_ini"))
        self._hook(self.inp_cfg.edit.textChanged)
        self.chk_extcfg.toggled.connect(self.inp_cfg.setEnabled)
        self.inp_cfg.setEnabled(False)
        root.addWidget(self.inp_cfg)

        grp = QGroupBox(TR("grp_sfxfile"))
        form = QGridLayout(grp)
        form.setVerticalSpacing(10)

        def _path_row(row, label_key, attr, mode, filters):
            form.addWidget(QLabel(TR(label_key)), row, 0)
            chk = QCheckBox(TR("chk_add_path"))
            self._hook(chk.toggled)
            form.addWidget(chk, row, 1)
            inp = PathInput(mode=mode, filters=filters)
            self._hook(inp.edit.textChanged)
            form.addWidget(inp, row + 1, 0, 1, 2)
            return chk, inp

        self.chk_arc, self.inp_arc = _path_row(0, "lbl_archive", "archive",
                                               "file", TR("filter_7z"))
        # 自解压模块 + 模块信息
        form.addWidget(QLabel(TR("lbl_sfxmod")), 2, 0)
        self.chk_mod = QCheckBox(TR("chk_add_path"))
        self._hook(self.chk_mod.toggled)
        form.addWidget(self.chk_mod, 2, 1)
        self.inp_mod = PathInput(mode="file", filters=TR("filter_sfx"))
        self._hook(self.inp_mod.edit.textChanged)
        form.addWidget(self.inp_mod, 3, 0)
        btn_info = QPushButton()
        btn_info.setObjectName("iconBtn")
        btn_info.setIcon(get_icon("info", 16, "#6b7280"))
        btn_info.setToolTip(TR("info"))
        btn_info.clicked.connect(self.on_module_info)
        form.addWidget(btn_info, 3, 1, Qt.AlignRight)

        self.chk_name, self.inp_name = _path_row(4, "lbl_sfxpath", "sfx_name",
                                                 "save", TR("filter_exe"))
        self.chk_icon, self.inp_icon = _path_row(6, "lbl_sfxicon", "sfx_icon",
                                                 "file", TR("filter_ico"))
        root.addWidget(grp)

        # 待打包文件列表（对应原版 _GUI_ArcInfo / _CreateArcFList，arc_type=2 入口）
        grp_files = QGroupBox(TR("grp_files_to_archive"))
        gf_lay = QVBoxLayout(grp_files)
        self.list_files = QListWidget()
        self.list_files.setSelectionMode(QAbstractItemView.ExtendedSelection)
        gf_lay.addWidget(self.list_files)
        file_btn_row = QHBoxLayout()
        for key, slot in (("btn_add_files", self.on_add_files),
                          ("btn_add_folder", self.on_add_folder),
                          ("btn_remove", self.on_remove_files),
                          ("btn_clear", self.on_clear_files)):
            btn = QPushButton(TR(key))
            btn.clicked.connect(slot)
            file_btn_row.addWidget(btn)
        gf_lay.addLayout(file_btn_row)
        root.addWidget(grp_files)

        # 动作按钮
        btn_row = QHBoxLayout()
        btn_opts = QPushButton(TR("btn_sfx_options"))
        btn_opts.clicked.connect(self.on_sfx_options)
        btn_ver = QPushButton(TR("btn_edit_version"))
        btn_ver.clicked.connect(self.on_edit_version)
        btn_make = QPushButton(TR("btn_make_sfx"))
        btn_make.setObjectName("primary")
        btn_make.setIcon(get_icon("sfx", 18))
        btn_make.clicked.connect(self.make_requested.emit)
        btn_row.addWidget(btn_opts)
        btn_row.addWidget(btn_ver)
        btn_row.addStretch(1)
        btn_row.addWidget(btn_make)
        root.addLayout(btn_row)
        root.addStretch(1)

    def _add_paths(self, paths):
        existing = {self.list_files.item(i).text()
                    for i in range(self.list_files.count())}
        added = False
        for path in paths:
            if path and path not in existing:
                self.list_files.addItem(path)
                existing.add(path)
                added = True
        if added:
            self.changed.emit()

    def on_add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, TR("btn_add_files"), "", TR("all_files"))
        self._add_paths(paths)

    def on_add_folder(self):
        path = QFileDialog.getExistingDirectory(self, TR("btn_add_folder"), "")
        self._add_paths([path])

    def on_remove_files(self):
        for item in self.list_files.selectedItems():
            self.list_files.takeItem(self.list_files.row(item))
        self.changed.emit()

    def on_clear_files(self):
        self.list_files.clear()
        self.changed.emit()

    def on_sfx_options(self):
        from ui.dialogs.sfx_options_dialog import SfxOptionsDialog
        p = self._project
        dlg = SfxOptionsDialog.get_options(self, p.sz_level, p.sz_method,
                                           p.sz_dict, p.sz_block)
        if dlg:
            p.sz_level = dlg.options["level"]
            p.sz_method = dlg.options["method"]
            p.sz_dict = dlg.options["dict"]
            p.sz_block = dlg.options["block"]
            self.changed.emit()

    def on_edit_version(self):
        from ui.dialogs.version_dialog import VersionInfoDialog
        p = self._project
        dlg = VersionInfoDialog.get_data(self, p.version_info)
        if dlg:
            p.version_info = dlg.data
            p.include_version = not dlg.data.is_empty()
            self.changed.emit()

    def on_module_info(self):
        import os
        p = self._project
        module = p.sfx_module
        if not module and p.use_default_module:
            app_dir = getattr(self.window(), "app_dir", "")
            if app_dir:
                module = os.path.join(app_dir, "3rdParty", "Modules",
                                      p.default_module + ".sfx")
        if not module:
            QMessageBox.information(self, TR("info"), TR("msg_no_module"))
            return
        if os.path.isfile(module):
            QMessageBox.information(self, TR("info"),
                                    TR("msg_module_info", module,
                                       str(os.path.getsize(module))))
        else:
            QMessageBox.warning(self, TR("warning"), TR("msg_file_missing", module))

    def collect(self, p: SFXProject) -> None:
        p.use_ext_cfg = self.chk_extcfg.isChecked()
        p.ext_cfg_file = self.inp_cfg.text()
        p.archive = self.inp_arc.text()
        p.archive_checked = self.chk_arc.isChecked()
        p.sfx_module = self.inp_mod.text()
        p.module_checked = self.chk_mod.isChecked()
        if p.sfx_module:
            p.use_default_module = False
        p.sfx_name = self.inp_name.text()
        p.name_checked = self.chk_name.isChecked()
        p.sfx_icon = self.inp_icon.text()
        p.icon_checked = self.chk_icon.isChecked()
        p.files_to_archive = [self.list_files.item(i).text()
                              for i in range(self.list_files.count())]

    def apply(self, p: SFXProject) -> None:
        self.chk_extcfg.setChecked(p.use_ext_cfg)
        self.inp_cfg.setText(p.ext_cfg_file)
        self.inp_arc.setText(p.archive)
        self.chk_arc.setChecked(p.archive_checked)
        self.inp_mod.setText(p.sfx_module)
        self.chk_mod.setChecked(p.module_checked)
        self.inp_name.setText(p.sfx_name)
        self.chk_name.setChecked(p.name_checked)
        self.inp_icon.setText(p.sfx_icon)
        self.chk_icon.setChecked(p.icon_checked)
        self.list_files.clear()
        self.list_files.addItems(p.files_to_archive)
