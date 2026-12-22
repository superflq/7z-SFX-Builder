"""自解压文件总览页：4 个路径模块 + 动作按钮 + 全局配置脚本行。"""
from __future__ import annotations

import os

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFileDialog, QFrame, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QScrollArea,
    QToolButton, QVBoxLayout, QWidget,
)

from app.language import TR
from app.paths import display_path, resolve_path
from ui.icons import ICON_INK_STRONG, get_icon
from ui.tabs.base import BaseTab
from ui.theme import HAIRLINE


class TabSfxFile(BaseTab):
    """自解压文件总览页（第 1 个页签）。

    布局：
    - 自解压文件组（顺序）：
      ① 自解压文件输出路径（测试 / 打开 / 替换）
      ② 7z 解压文件（修改 / 打开 / 替换）
      ③ 自解压模块（信息 / 打开 / 替换）
      ④ 自解压文件图标（打开 / 替换 + 实时预览）
    - 三个动作按钮 / 全局状态栏的当前配置脚本行
    排版规约：每个模块为「标题+勾选框 / 输入行+操作按钮」两段结构；
    - 长说明收进标题的悬浮提示（ToolTip），不占垂直空间；
    - 勾选框右对齐到输入行右边框（QGridLayout 第 0 列）；
    - 操作按钮用「图标 + 2 字短标签」，完整动作名保留在 ToolTip。
    全部放进 QScrollArea——窗口高度不足时出现滚动条而非挤压控件。
    """

    make_requested = Signal()
    ext_cfg_changed = Signal(str)   # 选择外部配置文件后通知主窗口重置「配置脚本」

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
        col.setContentsMargins(12, 12, 12, 12)
        col.setSpacing(10)

        # ---------- 自解压文件组 ----------
        grp = QGroupBox(TR("grp_sfxfile"))
        form = QVBoxLayout(grp)
        form.setContentsMargins(12, 6, 12, 10)
        form.setSpacing(8)   # 行间距 8：上下各 8 + 1px 细线 ≈ 16px 模块间隔

        # ① 自解压文件输出路径（第一个）
        g1 = self._module_grid(form)
        head1, self.chk_name = self._header_row("lbl_sfxpath", "desc_sfxname")
        g1.addWidget(head1, 0, 0)
        self.inp_name, btns_name = self._make_path_row(
            g1, 1, mode="save", filters=TR("filter_exe"),
            buttons=("play", "folder_open", "folder"))
        btns_name["play"].clicked.connect(self.on_run_output)
        btns_name["folder_open"].clicked.connect(
            lambda: self._open_dir_of(self.inp_name.text()))

        form.addWidget(self._dash_separator())

        # ② 7z 解压文件
        g2 = self._module_grid(form)
        head2, self.chk_arc = self._header_row("lbl_archive", "desc_archive")
        g2.addWidget(head2, 0, 0)
        self.inp_arc, btns_arc = self._make_path_row(
            g2, 1, filters=TR("filter_7z"),
            buttons=("compress", "folder_open", "folder"))
        btns_arc["compress"].clicked.connect(self.on_edit_archive)
        btns_arc["folder_open"].clicked.connect(
            lambda: self._open_dir_of(self.inp_arc.text()))

        form.addWidget(self._dash_separator())

        # ③ 自解压模块
        g3 = self._module_grid(form)
        head3, self.chk_mod = self._header_row("lbl_sfxmod", "desc_module")
        g3.addWidget(head3, 0, 0)
        self.inp_mod, btns_mod = self._make_path_row(
            g3, 1, filters=TR("filter_sfx"),
            buttons=("info", "folder_open", "folder"))
        btns_mod["info"].clicked.connect(self.on_module_info)
        btns_mod["folder_open"].clicked.connect(
            lambda: self._open_dir_of(self.inp_mod.text()))

        form.addWidget(self._dash_separator())

        # ④ 自解压文件图标
        g4 = self._module_grid(form)
        head4, self.chk_icon = self._header_row("lbl_sfxicon", "desc_icon")
        g4.addWidget(head4, 0, 0)
        self.inp_icon = QLineEdit()
        self.inp_icon.setMinimumHeight(30)
        self._hook(self.inp_icon.textChanged)
        g4.addWidget(self.inp_icon, 1, 0)
        btn_icon_open = self._tool_btn("folder_open", "btn_open_mainpath", "act_open")
        btn_icon_open.clicked.connect(
            lambda: self._open_dir_of(self.inp_icon.text()))
        btn_icon_browse = self._tool_btn("swap", "btn_replace", "act_replace")
        btn_icon_browse.clicked.connect(
            lambda: self._browse_into(self.inp_icon, TR("filter_ico")))
        g4.addWidget(btn_icon_open, 1, 1)
        g4.addWidget(btn_icon_browse, 1, 2)
        self.icon_preview = QLabel()
        # 正方形预览框（52×52）：与按钮列同高的正方块，ICO 居中显示。
        # 第 3 列仍由 _module_grid 的 84px 最小宽度撑住，4 个输入框依旧等宽。
        self.icon_preview.setFixedSize(52, 52)
        self.icon_preview.setAlignment(Qt.AlignCenter)
        self.icon_preview.setObjectName("iconPreview")
        # 居中对齐到按钮列：52×52 方块与同列按钮视觉居中
        g4.addWidget(self.icon_preview, 1, 3,
                     Qt.AlignHCenter | Qt.AlignVCenter)
        self.inp_icon.textChanged.connect(self._update_icon_preview)
        col.addWidget(grp, 1)

        # ---------- 动作按钮 + 当前配置脚本（不随滚动，固定在底部） ----------
        fixed = QVBoxLayout()
        fixed.setContentsMargins(12, 12, 12, 8)
        fixed.setSpacing(8)
        btn_row = QHBoxLayout()
        btn_opts = QPushButton()
        btn_opts.setText(TR("btn_sfx_options"))
        btn_opts.setIcon(get_icon("options", 16, ICON_INK_STRONG))
        btn_opts.clicked.connect(self.on_sfx_options)
        btn_ver = QPushButton(TR("btn_edit_version"))
        btn_ver.setIcon(get_icon("shield_check", 16, ICON_INK_STRONG))
        btn_ver.clicked.connect(self.on_edit_version)
        btn_make = QPushButton(TR("btn_make_sfx"))
        btn_make.setObjectName("primary")
        btn_make.setMinimumWidth(160)
        btn_make.setMinimumHeight(34)
        # 生成 SFX 用醒目的独立图标（package：立体箱体 + 提取箭头，加粗描边）；
        # 蓝底 primary 主按钮上用白色图标。
        btn_make.setIcon(get_icon("package", 20, "#ffffff"))
        btn_make.setIconSize(QSize(20, 20))
        btn_make.clicked.connect(self.make_requested.emit)
        btn_row.addWidget(btn_opts)
        btn_row.addWidget(btn_ver)
        btn_row.addStretch(1)
        btn_row.addWidget(btn_make)
        fixed.addLayout(btn_row)

        # 「当前配置脚本」行已迁入主窗口状态栏（全局可见，见 main_window._build_statusbar）；
        # 此处仅创建控件并保留引用，未打开 SFX exe 时由主窗口统一灰化。
        # 行为不变：有值 = 构建时使用该配置文件替代当前配置；清空 = 回到内置配置脚本。
        self.inp_cfgscript = QLineEdit()
        self.inp_cfgscript.setToolTip(TR("desc_cfgscript"))
        self.inp_cfgscript.setMinimumWidth(140)  # 状态栏占满由 stretch 驱动，仅保留下限
        self._hook(self.inp_cfgscript.textChanged)
        self.inp_cfgscript.textChanged.connect(self._on_ext_cfg_changed)
        self.btn_cs_open = self._tool_btn("folder_open", "btn_open_mainpath")
        self.btn_cs_open.setParent(self)   # 迁入状态栏前暂挂本页，避免成为顶层窗口
        self.btn_cs_open.clicked.connect(
            lambda: self._open_dir_of(self.inp_cfgscript.text()))
        self.btn_cs_swap = self._tool_btn("swap", "btn_replace")
        self.btn_cs_swap.setParent(self)
        self.btn_cs_swap.clicked.connect(self.on_replace_cfgscript)
        self.set_cfg_widgets(False)
        root.addLayout(fixed)

    # ------------------------------------------------------------------
    # 行构建辅助
    # ------------------------------------------------------------------
    # 4 个模块共用同一套列宽：输入框列 stretch，操作按钮列固定宽。
    # 前 3 模块 = 输入框 + 3 按钮；第 4 模块 = 输入框 + 2 按钮 + ICO 预览。
    # 固定按钮列宽后，4 个输入框（第 0 列）严格等宽、勾选框右边缘也对齐。
    BTN_COL_W = 84

    @staticmethod
    def _dash_separator() -> QFrame:
        """模块之间的分隔线，把 4 个路径模块清晰切开。

        1px 实线 HAIRLINE（原 2px 深色虚线退役：靠间距 + 极浅线即可分层，
        与表格行线同一档灰阶，视觉更安静）。
        """
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Plain)
        line.setFixedHeight(1)
        line.setStyleSheet(
            "QFrame { border: none; border-top: 1px solid %s; }" % HAIRLINE)
        return line

    @classmethod
    def _module_grid(cls, form: QVBoxLayout) -> QGridLayout:
        """模块网格：第 0 列 = 标题/勾选框与输入框同宽；后续列放操作按钮。

        标题行只占第 0 列，勾选框右对齐后自然与下方输入框右边框对齐；
        操作按钮列固定宽（BTN_COL_W），保证 4 个模块的输入框严格等宽。
        """
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(0, 1)
        for col in (1, 2, 3):
            grid.setColumnMinimumWidth(col, cls.BTN_COL_W)
        form.addLayout(grid)
        return grid

    def _header_row(self, label_key: str, desc_key: str):
        """标题行：长说明移入悬浮提示；勾选框右对齐到输入框右边框。"""
        head = QWidget()
        row = QHBoxLayout(head)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        desc = TR(desc_key)
        lbl = QLabel(TR(label_key))
        lbl.setObjectName("h2")
        lbl.setToolTip(desc)
        row.addWidget(lbl)
        row.addStretch(1)
        chk = QCheckBox(TR("chk_add_path"))
        self._hook(chk.toggled)
        row.addWidget(chk)
        head.setToolTip(desc)   # 悬浮标题行空白处也能看到说明
        return head, chk

    def _tool_btn(self, icon: str, tip_key: str,
                  short_key: str | None = None) -> QToolButton:
        """总览页动作图标按钮：默认仅图标；传 short_key 则显示 2 字短标签。

        图标统一重墨 ICON_INK_STRONG（动作语义靠形状+ToolTip 表达）；
        危险语义（delete）例外用 DANGER 红墨。
        """
        b = QToolButton()
        b.setObjectName("iconBtn")
        color = "#b91c1c" if icon == "delete" else ICON_INK_STRONG
        b.setIcon(get_icon(icon, 28, color))
        b.setIconSize(QSize(28, 28))
        b.setToolTip(TR(tip_key))
        if short_key:
            b.setText(TR(short_key))
            b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            b.setFixedWidth(TabSfxFile.BTN_COL_W)  # 4 模块按钮列等宽→输入框等宽
        return b

    def _make_path_row(self, grid: QGridLayout, row: int, mode="file", filters="",
                       buttons=("folder_open", "folder")):
        """在网格第 row 行构建「输入框 + 图标文字按钮组」。

        buttons 中的 "folder"（浏览）按 mode 打开文件/保存对话框并把所选
        路径写入行编辑；其余按钮（compress/info/play/folder_open/swap）
        返回给调用方自行接线。
        返回 (edit_lineedit, buttons_dict)。
        """
        edit = QLineEdit()
        edit.setMinimumHeight(30)
        self._hook(edit.textChanged)
        grid.addWidget(edit, row, 0)
        buttons_d = {}
        spec = {
            "compress": ("btn_edit_archive", "act_edit"),
            "info": ("sfxinfo_title", "act_info"),
            "play": ("btn_run_test", "act_test"),
            "folder_open": ("btn_open_mainpath", "act_open"),
            "swap": ("btn_replace", "act_replace"),
            "folder": ("browse", "act_replace"),
        }
        for col_i, name in enumerate(buttons, 1):
            tip_key, short_key = spec[name]
            b = self._tool_btn(name, tip_key, short_key)
            b.setFocusPolicy(Qt.TabFocus)
            buttons_d[name] = b
            grid.addWidget(b, row, col_i)
        browse = buttons_d.get("folder")
        if browse is not None:
            def _browse():
                cur = self._resolve(edit.text()) or os.getcwd()
                if mode == "save":
                    path, _ = QFileDialog.getSaveFileName(self, TR("browse"), cur, filters)
                else:
                    path, _ = QFileDialog.getOpenFileName(self, TR("browse"), cur, filters)
                if path:
                    edit.setText(self._display(path))
            browse.clicked.connect(_browse)
        return edit, buttons_d

    # ------------------------------------------------------------------
    # 路径展示/还原（显示层简洁化，工程数据始终保存绝对路径）
    # ------------------------------------------------------------------
    def _app_dir(self) -> str:
        return getattr(self.window(), "app_dir", "") or os.getcwd()

    def _display(self, path: str) -> str:
        """程序资源 → '.\\相对路径'；程序临时目录 → '%TEMP%\\...'；统一反斜杠。"""
        return display_path(path, self._app_dir())

    def _resolve(self, text: str) -> str:
        """展示形式还原为可操作绝对路径（'%TEMP%' 展开 / '.\\' 相对程序目录）。"""
        return resolve_path(text, self._app_dir())

    # ------------------------------------------------------------------
    # 行为
    # ------------------------------------------------------------------
    def _open_dir_of(self, path: str):
        folder = os.path.dirname(self._resolve(path))
        if os.path.isdir(folder):
            os.startfile(folder)

    def _browse_into(self, edit: QLineEdit, filters: str):
        path, _ = QFileDialog.getOpenFileName(self, TR("browse"),
                                              self._resolve(edit.text()), filters)
        if path:
            edit.setText(self._display(path))

    def _on_ext_cfg_changed(self, text: str):
        """在底部「当前配置脚本」行填入外部配置文件路径：通知主窗口重置「配置脚本」页签。

        仅在用户手动清空该行时触发（回填由 _suppress_ext 屏蔽）。
        """
        if getattr(self, "_suppress_ext", False):
            return
        if not text.strip():
            self.ext_cfg_changed.emit("")

    def on_replace_cfgscript(self):
        """底部「浏览替换」：选择其他配置文件并重置「配置脚本」。"""
        path, _ = QFileDialog.getOpenFileName(self, TR("btn_replace"),
                                              self._resolve(self.inp_cfgscript.text()),
                                              TR("filter_cfg"))
        if path:
            real = self._resolve(path)
            self.inp_cfgscript.setText(self._display(real))
            self.ext_cfg_changed.emit(real)

    def on_run_output(self):
        """运行测试：直接运行输出路径的自解压文件。"""
        path = self._resolve(self.inp_name.text())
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
            self.inp_arc.setText(self._display(self._project.archive))
            self.chk_arc.setChecked(True)
            self.changed.emit()

    def _update_icon_preview(self, path: str):
        from PySide6.QtGui import QIcon
        path = self._resolve(path)
        if path and os.path.isfile(path):
            self.icon_preview.setPixmap(
                QIcon(path).pixmap(48, 48))
        else:
            self.icon_preview.clear()

    def on_module_info(self):
        """sfx 信息展示：模块 PE 版本资源（版权 / 7-Zip 版本 / 支持方法）。"""
        from ui.dialogs.sfx_info_dialog import SfxInfoDialog
        module = self._resolve(self.inp_mod.text())
        if not module and self._project.use_default_module:
            module = self._default_module_path()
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
        # 7-Zip 自定义路径写入工程（留空/等于默认 = 用随包 3rdParty/7z.exe），
        # 构建引擎按 custom_7z_path 优先，否则回退随包路径。
        p.custom_7z_path = "" if o["7z_path"] == self._default_7z_path() \
            else o["7z_path"]
        # UPX 自定义路径同语义（空 = 随包 3rdParty/upx.exe）
        p.custom_upx_path = "" if o["upx_path"] == self._default_upx_path() \
            else o["upx_path"]
        # 勾选「使用下列自解压模块」后，总览页显示实际会用的随包模块路径，
        # 但不勾选「添加路径到配置文件」——它是展示值，不是显式路径。
        # collect() 会识别这一状态，不会把 use_default_module 拍回 False。
        if o["use_default_mod"]:
            # 屏蔽控件信号：先取消勾选再改文本，中间的旧路径不能触发
            # collect_all 把 use_default_module 拍回 False。
            self.chk_mod.blockSignals(True)
            self.inp_mod.blockSignals(True)
            try:
                self.chk_mod.setChecked(False)
                self.inp_mod.setText(self._display(self._default_module_path()))
            finally:
                self.inp_mod.blockSignals(False)
                self.chk_mod.blockSignals(False)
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
                "upx_path": o["upx_path"] if o["upx_path"] !=
                            os.path.join(app_dir, "3rdParty", "upx.exe") else "",
            })
            settings.save_main(m)
        self.changed.emit()

    def _default_7z_path(self) -> str:
        """随包 7z.exe 的默认路径（与选项对话框初始值一致）。"""
        app_dir = getattr(self.window(), "app_dir", os.getcwd())
        return os.path.join(app_dir, "3rdParty", "7z.exe")

    def _default_upx_path(self) -> str:
        """随包 upx.exe 的默认路径（与选项对话框初始值一致）。"""
        app_dir = getattr(self.window(), "app_dir", os.getcwd())
        return os.path.join(app_dir, "3rdParty", "upx.exe")

    def _default_module_path(self, module: str | None = None) -> str:
        """随包自解压模块的路径；仅用于界面展示，不写入配置脚本。"""
        module = module if module is not None else self._project.default_module
        app_dir = getattr(self.window(), "app_dir", os.getcwd())
        return os.path.join(app_dir, "3rdParty", "Modules", module + ".sfx")

    def on_edit_version(self):
        from ui.dialogs.version_dialog import VersionInfoDialog
        p = self._project
        # 上下文供对话框把空字段按输出文件名自动补全
        dlg = VersionInfoDialog.get_data(self, p.version_info,
                                         {"sfx_name": p.sfx_name})
        if dlg:
            p.version_info = dlg.data
            p.include_version = not dlg.data.is_empty()
            self.changed.emit()

    # ------------------------------------------------------------------
    # 数据同步
    # ------------------------------------------------------------------
    def set_cfg_widgets(self, enabled: bool):
        """状态栏「当前配置脚本」行的灰化开关（未打开 SFX exe 时禁用）。"""
        for w in (self.inp_cfgscript, self.btn_cs_open, self.btn_cs_swap):
            w.setEnabled(enabled)

    def set_config_source(self, path: str):
        """主窗口在拆解 SFX 后设置底部固定行显示的配置脚本路径。"""
        self.inp_cfgscript.setText(path)

    def collect(self, p) -> None:
        # 界面显示的是简洁路径（'.\\' 相对 / '%TEMP%' 环境变量），
        # 采集时统一还原为绝对路径，工程数据/配置脚本始终保存真实路径。
        script = self._resolve(self.inp_cfgscript.text())
        p.use_ext_cfg = bool(script)
        p.ext_cfg_file = script
        p.archive = self._resolve(self.inp_arc.text())
        p.archive_checked = self.chk_arc.isChecked()
        p.sfx_module = self._resolve(self.inp_mod.text())
        p.module_checked = self.chk_mod.isChecked()
        # 选项框选中随包模块后，路径框回填的是展示值（勾选框未勾），
        # 不能把它当成显式路径，否则会把刚选好的模块顶掉。
        informational_default = (
            p.use_default_module
            and not p.module_checked
            and p.sfx_module.strip()
            and os.path.normcase(p.sfx_module.strip())
            == os.path.normcase(self._default_module_path(p.default_module))
        )
        if p.sfx_module and not informational_default:
            p.use_default_module = False
        p.sfx_name = self._resolve(self.inp_name.text())
        p.name_checked = self.chk_name.isChecked()
        p.sfx_icon = self._resolve(self.inp_icon.text())
        p.icon_checked = self.chk_icon.isChecked()

    def apply(self, p) -> None:
        self._suppress_ext = True  # 回填触发的 textChanged 不应触发配置重置
        try:
            self.inp_cfgscript.setText(
                self._display(p.ext_cfg_file) if p.use_ext_cfg else "")
            self.inp_arc.setText(self._display(p.archive))
            self.chk_arc.setChecked(p.archive_checked)
            # 使用随包模块时回填实际路径（'.\\3rdParty\\...' 展示形式），
            # 方便「打开 / 信息」按钮直接使用；勾选框保持未勾选，
            # 配置脚本里仍只写 UseDefMod。
            informational = p.use_default_module and (
                not p.sfx_module
                or os.path.normcase(p.sfx_module.strip())
                == os.path.normcase(self._default_module_path(p.default_module))
            )
            if informational:
                self.chk_mod.setChecked(False)
                self.inp_mod.setText(self._display(
                    p.sfx_module or self._default_module_path(p.default_module)))
            else:
                self.chk_mod.setChecked(p.module_checked)
                self.inp_mod.setText(self._display(p.sfx_module))
            self.inp_name.setText(self._display(p.sfx_name))
            self.chk_name.setChecked(p.name_checked)
            self.inp_icon.setText(self._display(p.sfx_icon))
            self.chk_icon.setChecked(p.icon_checked)
        finally:
            self._suppress_ext = False
