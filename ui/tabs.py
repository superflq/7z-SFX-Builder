"""九个标签页：BaseTab 抽象 + TabMain/TabTitleText/TabDialogs/TabRun/TabDelete/
TabShortcuts/TabEnv/TabOutput/TabSfxFile；4 个列表页共用 ListTabBase。

约定：每页实现 collect(project)/apply(project) 双向同步；
所有可编辑控件的变更信号统一连接自身 changed 信号，由 MainWindow 刷新输出页。
"""
from __future__ import annotations

import os

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QAction, QFont, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout,
    QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QListWidget, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QRadioButton,
    QScrollArea, QSpinBox, QTableWidget, QTableWidgetItem, QToolButton,
    QVBoxLayout, QWidget,
)

from app.config_builder import (
    DeleteEntry, EnvEntry, RunEntry, ShortcutEntry, SFXProject, build_config,
)
from app.language import TR
from app.sfx_maker import MakeSFXError, run_test
from ui.icons import get_icon
from ui.theme import TEXT_SUB
from ui.widgets import ListButtons, PathInput, VarInsertButton, card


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
    """主菜单页。

    内容较多，包一层 QScrollArea：窗口高度不足时出现纵向滚动条，
    控件始终保持自然尺寸不被挤压（与「自解压文件」页同一排版策略）。
    """

    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        scroll.setWidget(body)
        root.addWidget(scroll, 1)
        root = QVBoxLayout(body)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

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
        path_row.addWidget(VarInsertButton(self.inp_path.edit))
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

        # 高级指令（26.06 对齐：Directory / Progress / ExtractMask）
        grp_adv = QGroupBox(TR("grp_advanced"))
        adv = QFormLayout(grp_adv)
        adv.setLabelAlignment(Qt.AlignLeft)
        self.inp_dir = QLineEdit()
        self.inp_dir.setPlaceholderText(TR("ph_directory"))
        self._hook(self.inp_dir.textChanged)
        dir_row = QHBoxLayout()
        dir_row.addWidget(self.inp_dir, 1)
        dir_row.addWidget(VarInsertButton(self.inp_dir))
        adv.addRow(TR("lbl_directory"), dir_row)
        self.cmb_progress = QComboBox()
        self.cmb_progress.addItem(TR("progress_default"), "")
        self.cmb_progress.addItem("yes", "yes")
        self.cmb_progress.addItem("no", "no")
        self._hook(self.cmb_progress.currentIndexChanged)
        adv.addRow(TR("lbl_progress"), self.cmb_progress)
        masks_row = QHBoxLayout()
        inc_col = QVBoxLayout()
        inc_col.addWidget(QLabel(TR("lbl_mask_include")))
        self.txt_mask_inc = QPlainTextEdit()
        self.txt_mask_inc.setPlaceholderText(TR("ph_masks"))
        self.txt_mask_inc.setMaximumHeight(56)
        self._hook(self.txt_mask_inc.textChanged)
        inc_col.addWidget(self.txt_mask_inc)
        exc_col = QVBoxLayout()
        exc_col.addWidget(QLabel(TR("lbl_mask_exclude")))
        self.txt_mask_exc = QPlainTextEdit()
        self.txt_mask_exc.setPlaceholderText(TR("ph_masks"))
        self.txt_mask_exc.setMaximumHeight(56)
        self._hook(self.txt_mask_exc.textChanged)
        exc_col.addWidget(self.txt_mask_exc)
        masks_row.addLayout(inc_col)
        masks_row.addLayout(exc_col)
        adv.addRow(masks_row)
        root.addWidget(grp_adv)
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
        p.directory = self.inp_dir.text().strip()
        p.progress = self.cmb_progress.currentData() or ""
        p.mask_include = [ln.strip() for ln in self.txt_mask_inc.toPlainText().splitlines()
                          if ln.strip()]
        p.mask_exclude = [ln.strip() for ln in self.txt_mask_exc.toPlainText().splitlines()
                          if ln.strip()]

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
        self.inp_dir.setText(p.directory)
        idx = self.cmb_progress.findData(p.progress or "")
        self.cmb_progress.setCurrentIndex(idx if idx != -1 else 0)
        self.txt_mask_inc.setPlainText("\n".join(p.mask_include))
        self.txt_mask_exc.setPlainText("\n".join(p.mask_exclude))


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
    """自解压文件页。

    布局（对齐原版 v2.5.0.5 并重述功能说明）：
    - 配置文件：勾选后使用所选配置文件替代当前配置脚本；选择文件即重置「配置脚本」页签
    - 自解压文件组（顺序）：
      ① 自解压文件输出路径（运行测试 / 打开主路径 / 浏览——可改输出目录与文件名）
      ② 7z 解压文件（压缩文件的修改 / 打开主路径 / 浏览替换）
      ③ 自解压模块（sfx 信息展示 / 打开主路径 / 浏览替换）
      ④ 自解压文件图标（打开主路径 / 浏览替换；实时预览当前图标）
    - 待打包文件 / 三个动作按钮 / 固定的当前配置脚本行
    排版规约：每个条目为「标题+勾选框同行 / 说明 / 输入行」三段结构，全部放进
    QScrollArea——窗口高度不足时不挤压输入框，而是出现滚动条。
    """

    make_requested = Signal()
    ext_cfg_changed = Signal(str)   # 选择外部配置文件后通知主窗口重置「配置脚本」

    # 每个条目：标题+勾选框 / 说明 / 输入行 三段结构
    def __init__(self, project=None, parent=None):
        super().__init__(project, parent)
        self._suppress_ext = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 外层滚动区：内容不足时完全隐藏滚动条，尺寸富余时不失配
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        scroll.setWidget(body)
        root.addWidget(scroll, 1)
        col = QVBoxLayout(body)
        col.setContentsMargins(12, 12, 12, 10)
        col.setSpacing(10)

        # ---------- 配置文件 ----------
        cfg_head = QHBoxLayout()
        cfg_head.addWidget(QLabel(TR("lbl_cfgfile")))
        cfg_head.addSpacing(12)
        self.chk_extcfg = QCheckBox(TR("chk_use_extcfg"))
        self._hook(self.chk_extcfg.toggled)
        cfg_head.addWidget(self.chk_extcfg)
        cfg_head.addStretch(1)
        col.addLayout(cfg_head)
        col.addWidget(self._desc_label("desc_extcfg"))
        self.inp_cfg, cfg_btns = self._make_path_row(
            col, filters=TR("filter_ini"), buttons=("folder_open", "swap"))
        self.inp_cfg.setEnabled(False)
        self.chk_extcfg.toggled.connect(self._on_extcfg_toggled)
        self.inp_cfg.textChanged.connect(self._on_ext_cfg_changed)
        cfg_btns["folder_open"].clicked.connect(
            lambda: self._open_dir_of(self.inp_cfg.text()))

        # ---------- 自解压文件组 ----------
        grp = QGroupBox(TR("grp_sfxfile"))
        form = QVBoxLayout(grp)
        form.setContentsMargins(12, 6, 12, 10)
        form.setSpacing(8)

        def _check_box():
            chk = QCheckBox(TR("chk_add_path"))
            self._hook(chk.toggled)
            return chk

        # ① 自解压文件输出路径（第一个）
        lbl1 = self._header_row(form, "lbl_sfxpath")
        self.chk_name = _check_box()
        lbl1.addWidget(self.chk_name)
        lbl1.addStretch(1)
        form.addWidget(self._desc_label("desc_sfxname"))
        self.inp_name, btns_name = self._make_path_row(
            form, mode="save", filters=TR("filter_exe"),
            buttons=("play", "folder_open", "folder"))
        btns_name["play"].clicked.connect(self.on_run_output)
        btns_name["folder_open"].clicked.connect(
            lambda: self._open_dir_of(self.inp_name.text()))

        # ② 7z 解压文件
        lbl2 = self._header_row(form, "lbl_archive")
        self.chk_arc = _check_box()
        lbl2.addWidget(self.chk_arc)
        lbl2.addStretch(1)
        form.addWidget(self._desc_label("desc_archive"))
        self.inp_arc, btns_arc = self._make_path_row(
            form, filters=TR("filter_7z"),
            buttons=("compress", "folder_open", "folder"))
        btns_arc["compress"].clicked.connect(self.on_edit_archive)
        btns_arc["folder_open"].clicked.connect(
            lambda: self._open_dir_of(self.inp_arc.text()))

        # ③ 自解压模块
        lbl3 = self._header_row(form, "lbl_sfxmod")
        self.chk_mod = _check_box()
        lbl3.addWidget(self.chk_mod)
        lbl3.addStretch(1)
        form.addWidget(self._desc_label("desc_module"))
        self.inp_mod, btns_mod = self._make_path_row(
            form, filters=TR("filter_sfx"),
            buttons=("info", "folder_open", "folder"))
        btns_mod["info"].clicked.connect(self.on_module_info)
        btns_mod["folder_open"].clicked.connect(
            lambda: self._open_dir_of(self.inp_mod.text()))

        # ④ 自解压文件图标
        lbl4 = self._header_row(form, "lbl_sfxicon")
        self.chk_icon = _check_box()
        lbl4.addWidget(self.chk_icon)
        lbl4.addStretch(1)
        form.addWidget(self._desc_label("desc_icon"))
        icon_row = QHBoxLayout()
        self.inp_icon = QLineEdit()
        self._hook(self.inp_icon.textChanged)
        icon_row.addWidget(self.inp_icon, 1)
        btn_icon_open = self._tool_btn("folder_open", "btn_open_mainpath")
        btn_icon_open.clicked.connect(
            lambda: self._open_dir_of(self.inp_icon.text()))
        btn_icon_browse = self._tool_btn("swap", "btn_replace")
        btn_icon_browse.clicked.connect(
            lambda: self._browse_into(self.inp_icon, TR("filter_ico")))
        icon_row.addWidget(btn_icon_open)
        icon_row.addWidget(btn_icon_browse)
        self.icon_preview = QLabel()
        self.icon_preview.setFixedSize(32, 32)
        self.icon_preview.setAlignment(Qt.AlignCenter)
        self.icon_preview.setObjectName("iconPreview")
        icon_row.addWidget(self.icon_preview)
        form.addLayout(icon_row)
        self.inp_icon.textChanged.connect(self._update_icon_preview)
        col.addWidget(grp)

        # ---------- 待打包文件 ----------
        grp_files = QGroupBox(TR("grp_files_to_archive"))
        gf_lay = QVBoxLayout(grp_files)
        gf_lay.setContentsMargins(12, 6, 12, 10)
        self.list_files = QListWidget()
        self.list_files.setSelectionMode(QAbstractItemView.ExtendedSelection)
        gf_lay.addWidget(self.list_files, 1)
        file_btn_row = QHBoxLayout()
        for key, slot in (("btn_add_files", self.on_add_files),
                          ("btn_add_folder", self.on_add_folder),
                          ("btn_remove", self.on_remove_files),
                          ("btn_clear", self.on_clear_files)):
            btn = QPushButton(TR(key))
            btn.clicked.connect(slot)
            file_btn_row.addWidget(btn)
        file_btn_row.addStretch(1)
        gf_lay.addLayout(file_btn_row)
        col.addWidget(grp_files, 1)

        # ---------- 动作按钮 + 当前配置脚本（不随滚动，固定在底部） ----------
        fixed = QVBoxLayout()
        fixed.setContentsMargins(12, 6, 12, 10)
        fixed.setSpacing(8)
        btn_row = QHBoxLayout()
        btn_opts = QPushButton(TR("btn_sfx_options"))
        btn_opts.setIcon(get_icon("options", 16))
        btn_opts.clicked.connect(self.on_sfx_options)
        btn_ver = QPushButton(TR("btn_edit_version"))
        btn_ver.setIcon(get_icon("shield_check", 16))
        btn_ver.clicked.connect(self.on_edit_version)
        btn_make = QPushButton(TR("btn_make_sfx"))
        btn_make.setObjectName("primary")
        btn_make.setMinimumWidth(160)
        btn_make.setMinimumHeight(34)
        # 生成 SFX 用醒目的独立图标（package：立体箱体 + 提取箭头，加粗描边）
        btn_make.setIcon(get_icon("package", 20))
        btn_make.setIconSize(QSize(20, 20))
        btn_make.clicked.connect(self.make_requested.emit)
        btn_row.addWidget(btn_opts)
        btn_row.addWidget(btn_ver)
        btn_row.addStretch(1)
        btn_row.addWidget(btn_make)
        fixed.addLayout(btn_row)

        fixed.addWidget(self._desc_label("desc_cfgscript", indent=0))
        bottom = QHBoxLayout()
        lbl_cs = QLabel(TR("lbl_cfgscript"))
        lbl_cs.setAlignment(Qt.AlignLeading | Qt.AlignVCenter)
        bottom.addWidget(lbl_cs)
        self.inp_cfgscript = QLineEdit()
        self.inp_cfgscript.setReadOnly(True)
        bottom.addWidget(self.inp_cfgscript, 1)
        btn_cs_open = self._tool_btn("folder_open", "btn_open_mainpath")
        btn_cs_open.clicked.connect(
            lambda: self._open_dir_of(self.inp_cfgscript.text()))
        btn_cs_swap = self._tool_btn("swap", "btn_replace")
        btn_cs_swap.clicked.connect(self.on_replace_cfgscript)
        bottom.addWidget(btn_cs_open)
        bottom.addWidget(btn_cs_swap)
        fixed.addLayout(bottom)
        root.addLayout(fixed)

    # ------------------------------------------------------------------
    # 行构建辅助
    # ------------------------------------------------------------------
    def _header_row(self, form: QVBoxLayout, label_key: str) -> QHBoxLayout:
        """标题行：加粗黑色标题（对齐原版样式），勾选框由调用方追加。"""
        row = QHBoxLayout()
        lbl = QLabel(TR(label_key))
        f = lbl.font()
        f.setBold(True)
        lbl.setFont(f)
        row.addWidget(lbl)
        row.addSpacing(10)
        form.addLayout(row)
        return row

    def _desc_label(self, key: str, indent: int = 0) -> QLabel:
        lbl = QLabel(TR(key))
        lbl.setContentsMargins(indent, 0, 0, 0)
        lbl.setWordWrap(True)
        lbl.setStyleSheet("color: #6b7280; font-size: 12px; background: transparent;")
        return lbl

    def _tool_btn(self, icon: str, tip_key: str) -> QToolButton:
        b = QToolButton()
        b.setObjectName("iconBtn")
        b.setIcon(get_icon(icon, 16))
        b.setToolTip(TR(tip_key))
        return b

    def _make_path_row(self, form: QVBoxLayout, mode="file", filters="",
                       buttons=("folder_open", "folder")):
        """构建「行编辑 + 右侧按钮组」。

        buttons 中的 "folder"（浏览）按 mode 打开文件/保存对话框并把所选
        路径写入行编辑；其余按钮（compress/info/play/folder_open/swap）
        返回给调用方自行接线。
        返回 (edit_lineedit, buttons_dict)。
        """
        row = QHBoxLayout()
        row.setSpacing(6)
        edit = QLineEdit()
        edit.setMinimumHeight(26)
        self._hook(edit.textChanged)
        row.addWidget(edit, 1)
        buttons_d = {}
        spec = {"compress": "btn_edit_archive", "info": "sfxinfo_title",
                "play": "btn_run_test", "folder_open": "btn_open_mainpath",
                "swap": "btn_replace", "folder": "browse"}
        for name in buttons:
            b = self._tool_btn(name, spec[name])
            b.setFocusPolicy(Qt.TabFocus)
            buttons_d[name] = b
            row.addWidget(b)
        browse = buttons_d.get("folder")
        if browse is not None:
            def _browse():
                cur = edit.text().strip() or os.getcwd()
                if mode == "save":
                    path, _ = QFileDialog.getSaveFileName(self, TR("browse"), cur, filters)
                else:
                    path, _ = QFileDialog.getOpenFileName(self, TR("browse"), cur, filters)
                if path:
                    edit.setText(path)
            browse.clicked.connect(_browse)
        form.addLayout(row)
        return edit, buttons_d

    # ------------------------------------------------------------------
    # 行为
    # ------------------------------------------------------------------
    def _open_dir_of(self, path: str):
        folder = os.path.dirname(path.strip())
        if os.path.isdir(folder):
            os.startfile(folder)

    def _browse_into(self, edit: QLineEdit, filters: str):
        path, _ = QFileDialog.getOpenFileName(self, TR("browse"),
                                              edit.text().strip(), filters)
        if path:
            edit.setText(path)

    def _on_extcfg_toggled(self, checked: bool):
        """切换「使用选中的配置文件」：启用/禁用配置文件输入行。"""
        self.inp_cfg.setEnabled(checked)

    def _on_ext_cfg_changed(self, text: str):
        """选择外部配置文件：通知主窗口重置「配置脚本」并同步底部路径。"""
        if getattr(self, "_suppress_ext", False):
            return
        if text.strip() and os.path.isfile(text.strip()):
            self.ext_cfg_changed.emit(os.path.normpath(text.strip()))
            self.inp_cfgscript.setText(os.path.normpath(text.strip()))

    def on_replace_cfgscript(self):
        """底部「浏览替换」：选择其他配置文件并重置「配置脚本」。"""
        path, _ = QFileDialog.getOpenFileName(self, TR("btn_replace"),
                                              self.inp_cfgscript.text(),
                                              TR("filter_ini"))
        if path:
            self.chk_extcfg.setChecked(True)
            self.inp_cfg.setText(path)
            self.inp_cfgscript.setText(os.path.normpath(path))
            self.ext_cfg_changed.emit(os.path.normpath(path))

    def on_run_output(self):
        """运行测试：直接运行输出路径的自解压文件。"""
        path = self.inp_name.text().strip()
        if path and os.path.isfile(path):
            os.startfile(path)
        else:
            QMessageBox.warning(self, TR("warning"),
                                TR("msg_file_missing", path or "-"))

    def on_edit_archive(self):
        """压缩文件的修改：增加/删除/移动条目或整体替换压缩包内容。"""
        from ui.dialogs.archive_edit_dialog import ArchiveEditDialog
        win = self.window()
        dlg = ArchiveEditDialog(self, self._project,
                                getattr(win, "app_dir", os.getcwd()))
        if dlg.exec() == QDialog.Accepted:
            self.inp_arc.setText(self._project.archive)
            self.chk_arc.setChecked(True)
            self.changed.emit()

    def _update_icon_preview(self, path: str):
        path = path.strip()
        if path and os.path.isfile(path):
            self.icon_preview.setPixmap(
                QIcon(path).pixmap(32, 32))
        else:
            self.icon_preview.clear()

    def on_module_info(self):
        """sfx 信息展示：模块 PE 版本资源（版权 / 7-Zip 版本 / 支持方法）。"""
        from ui.dialogs.sfx_info_dialog import SfxInfoDialog
        module = self.inp_mod.text().strip()
        if not module and self._project.use_default_module:
            app_dir = getattr(self.window(), "app_dir", "")
            if app_dir:
                module = os.path.join(app_dir, "3rdParty", "Modules",
                                      self._project.default_module + ".sfx")
        if not module or not os.path.isfile(module):
            QMessageBox.warning(self, TR("warning"),
                                TR("msg_file_missing", module or "-"))
            return
        SfxInfoDialog(self, module).exec()

    def on_sfx_options(self):
        """自解压文件选项：UPX 参数 / 默认模块（写入配置.ini）/ 7-Zip 压缩配置。"""
        from ui.dialogs.sfx_options_dialog import SfxFileOptionsDialog
        p = self._project
        win = self.window()
        app_dir = getattr(win, "app_dir", os.getcwd())
        dlg = SfxFileOptionsDialog(self, app_dir, p)
        if dlg.exec() != QDialog.Accepted or not dlg.options:
            return
        o = dlg.options
        p.use_upx = o["use_upx"]
        p.upx_commands = o["upx_commands"]
        p.use_default_module = o["use_default_mod"]
        p.default_module = o["default_module"]
        p.sz_level, p.sz_method = o["level"], o["method"]
        p.sz_dict, p.sz_block = o["dict"], o["block"]
        # 选中参数保存到配置.ini（下次启动仍生效）
        settings = getattr(win, "settings", None)
        if settings is not None:
            m = settings.load_main()
            m.update({
                "use_upx": o["use_upx"], "upx_commands": o["upx_commands"],
                "use_default_mod": o["use_default_mod"],
                "default_module": o["default_module"],
                "sz_level": o["level"], "sz_method": o["method"],
                "sz_dict": o["dict"], "sz_block": o["block"],
                "7z_path": o["7z_path"] if o["7z_path"] !=
                           os.path.join(app_dir, "3rdParty", "7z.exe") else "",
            })
            settings.save_main(m)
        self.changed.emit()

    def on_edit_version(self):
        from ui.dialogs.version_dialog import VersionInfoDialog
        p = self._project
        dlg = VersionInfoDialog.get_data(self, p.version_info)
        if dlg:
            p.version_info = dlg.data
            p.include_version = not dlg.data.is_empty()
            self.changed.emit()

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

    # ------------------------------------------------------------------
    # 数据同步
    # ------------------------------------------------------------------
    def set_config_source(self, path: str):
        """主窗口在拆解 SFX 后设置底部固定行显示的配置脚本路径。"""
        self.inp_cfgscript.setText(path)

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
        self._suppress_ext = True  # 回填触发的 textChanged 不应触发配置重置
        try:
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
        finally:
            self._suppress_ext = False
