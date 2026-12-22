"""主菜单页：替换/安装模式 + 解压路径 + GUIFlags + 数字微调。"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QFormLayout, QGroupBox, QHBoxLayout, QLineEdit, QPushButton,
    QRadioButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from app.language import TR
from ui.icons import ICON_INK, get_icon
from ui.tabs.base import BaseTab
from ui.widgets import PathInput, VarInsertButton, card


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

        # 表单：标签列统一对齐（解压路径 / GUIFlags / 复选+数字微调 同一 QFormLayout）
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        # 字段随卡片宽度拉伸：输入行在窄窗口下不提前截断
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)

        # 解压路径 + 临时模式
        self.inp_path = PathInput(mode="dir")
        self._hook(self.inp_path.edit.textChanged)
        path_w = QWidget()
        path_row = QHBoxLayout(path_w)
        path_row.setContentsMargins(0, 0, 0, 0)
        path_row.setSpacing(8)
        path_row.addWidget(self.inp_path, 1)
        path_row.addWidget(VarInsertButton(self.inp_path.edit))
        self.chk_temp = QCheckBox(TR("chk_tempmode"))
        self.chk_temp.setChecked(True)
        self._hook(self.chk_temp.toggled)
        path_row.addWidget(self.chk_temp)
        form.addRow(TR("lbl_instpath"), path_w)

        # GUIFlags / MiscFlags
        flags_w = QWidget()
        flags_row = QHBoxLayout(flags_w)
        flags_row.setContentsMargins(0, 0, 0, 0)
        flags_row.setSpacing(8)
        self.inp_gf = QLineEdit()
        self.inp_gf.setMinimumHeight(28)   # 与复选框/下拉同行基线一致
        self._hook(self.inp_gf.textChanged)
        flags_row.addWidget(self.inp_gf, 1)
        self.inp_mf = QLineEdit()
        self.inp_mf.setMinimumHeight(28)
        self.inp_mf.setPlaceholderText(TR("lbl_miscflags").rstrip("：:"))
        self._hook(self.inp_mf.textChanged)
        flags_row.addWidget(self.inp_mf, 1)
        btn_flags = QPushButton()
        btn_flags.setObjectName("iconBtn")
        btn_flags.setIcon(get_icon("options", 18, ICON_INK))
        btn_flags.setToolTip(TR("gm_title"))
        btn_flags.clicked.connect(self.on_flags_dialog)
        flags_row.addWidget(btn_flags)
        form.addRow(TR("lbl_gfflags"), flags_w)

        # 复选 + 数字微调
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
            spin.setFixedWidth(90)
            spin.setFixedHeight(26)   # 与输入框/复选框同行基线一致
            spin.setAlignment(Qt.AlignRight)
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
        # 复选框/数字微调区包进卡片：与上半部两张分组卡片视觉成组
        form_host = QWidget()
        form_lay = QVBoxLayout(form_host)
        form_lay.setContentsMargins(0, 0, 0, 0)
        form_lay.setSpacing(8)
        form_lay.addLayout(form)
        root.addWidget(card(form_host))
        root.addStretch(1)

    def on_flags_dialog(self):
        from ui.dialogs.guiflags_dialog import GuiFlagsDialog
        dlg = GuiFlagsDialog.get_flags(self, self.inp_gf.text(), self.inp_mf.text(),
                                       settings=self.window().settings
                                       if hasattr(self.window(), "settings") else None)
        if dlg:
            self.inp_gf.setText(dlg.gui_flags)
            self.inp_mf.setText(dlg.misc_flags)

    def collect(self, p) -> None:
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

    def apply(self, p) -> None:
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
