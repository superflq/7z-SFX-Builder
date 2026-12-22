"""主窗口：菜单栏/工具栏/9 标签页装配/状态栏/文件管理/构建线程接线。"""
from __future__ import annotations

import os
import webbrowser

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import (
    QAction, QDragEnterEvent, QDropEvent, QFontMetrics,
)
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QMainWindow, QMenu, QMessageBox,
    QScrollArea, QStatusBar, QTabWidget, QVBoxLayout, QWidget,
)

from app.config_builder import SFXProject, build_config
from app.config_loader import detect_cfg_valid, parse_config
from app.language import TR
from app.paths import display_path, resolve_path
from app.settings import Settings, VERSION_PRESET_FIELDS
from ui.dialogs import (
    AboutDialog, OptionsDialog, PresetManagerDialog,
)
from ui.dialogs.misc_dialogs import BuildProgressDialog, ERROR_TEXT
from ui.icons import ICON_INK, get_icon
from ui.theme import ACCENT_INK
from ui.tabs import (
    TabDelete, TabDialogs, TabEnv, TabMain, TabOutput, TabRun, TabSfxFile,
    TabShortcuts, TabTitleText,
)

SITE_URL = "https://github.com/superflq/7z-SFX-Builder"
CHM_FILES = {"en": "7zSD_EN.chm", "cn": "7zSD_CN.chm"}


class MainWindow(QMainWindow):
    def __init__(self, app_dir: str, settings: Settings):
        super().__init__()
        self.app_dir = app_dir
        self.settings = settings
        self.project = SFXProject()
        self.cur_file = ""
        self.dirty = False
        self._loading = False
        self._exe_loaded = False   # 当前是否已打开 SFX exe（控制状态栏配置脚本行灰化）
        self._apply_startup_defaults()

        self.tabs_widgets = []
        self._build_tabs()
        self._build_actions()
        self._build_menus()
        self._build_toolbar()
        self._build_statusbar()
        self._build_central()
        self._fit_window_size()
        # 构造期字体/样式尚未最终结算，tabBar().sizeHint() 偏小约 60px，
        # 首帧事件循环后按真实字体再算一次，避免末页签被滚动箭头藏起。
        QTimer.singleShot(0, self._fit_window_size)
        self.setAcceptDrops(True)
        self._update_title()
        self.rebuild_mru_menu()
        # 页签只显示同源基础图标，不叠加校验红/黄点（用户反馈红点干扰视觉）

    # ------------------------------------------------------------------
    # 初始化
    # ------------------------------------------------------------------
    def _apply_startup_defaults(self):
        """按程序选项给新工程设默认模块 / UPX / 压缩参数（T16）。"""
        opts = self.settings.load_main()
        self.project.use_default_module = opts["use_default_mod"]
        self.project.default_module = opts["default_module"]
        self.project.use_upx = opts["use_upx"]
        self.project.upx_commands = opts["upx_commands"]
        # 自定义 7z/UPX 路径随程序选项持久化，启动时写入工程供构建引擎使用
        self.project.custom_7z_path = opts.get("7z_path", "")
        self.project.custom_upx_path = opts.get("upx_path", "")
        self.project.sz_level = opts["sz_level"]
        self.project.sz_method = opts["sz_method"]
        self.project.sz_dict = opts["sz_dict"]
        self.project.sz_block = opts["sz_block"]

    def _build_tabs(self):
        self.tab_main = TabMain(self.project)
        self.tab_title = TabTitleText(self.project)
        self.tab_dialogs = TabDialogs(self.project)
        self.tab_run = TabRun(self.project)
        self.tab_delete = TabDelete(self.project)
        self.tab_shortcuts = TabShortcuts(self.project)
        self.tab_env = TabEnv(self.project)
        self.tab_output = TabOutput(self.project)
        self.tab_sfx = TabSfxFile(self.project)
        self.tab_dialogs.window_ref = self
        # 「自解压文件总览」是全局入口（4 个路径 + 生成按钮 + 状态栏配置脚本），
        # 置于第 1 个页签；其余配置页依次在后。
        self.tabs_widgets = [
            self.tab_sfx, self.tab_main, self.tab_title, self.tab_dialogs,
            self.tab_run, self.tab_delete, self.tab_shortcuts, self.tab_env,
            self.tab_output,
        ]
        # 与 tabs_widgets 平行的页签属性名（实时校验徽标按此定位页签）
        self._tab_attrs = [
            "tab_sfx", "tab_main", "tab_title", "tab_dialogs", "tab_run",
            "tab_delete", "tab_shortcuts", "tab_env", "tab_output",
        ]
        for tab in self.tabs_widgets:
            tab.changed.connect(self._on_tab_changed)
        self.tab_sfx.make_requested.connect(self.start_build)
        self.tab_sfx.ext_cfg_changed.connect(self.on_ext_cfg_changed)

    def _build_actions(self):
        def act(icon, key, slot, shortcut=None, color=ICON_INK):
            # 工具栏图标统一单色墨（ICON_INK）；唯一例外「生成自解压」用强调蓝
            a = QAction(get_icon(icon, 20, color), TR(key), self)
            if shortcut:
                a.setShortcut(shortcut)
            a.triggered.connect(slot)
            return a

        self.act_open = act("open", "tb_open", self.on_open, "Ctrl+O")
        self.act_save = act("save", "tb_save", self.on_save, "Ctrl+S")
        self.act_saveas = act("saveas", "tb_saveas", self.on_save_as)
        self.act_close = act("close", "tb_close", self.on_close_file)
        self.act_preset = act("preset", "tb_preset", self.on_preset_manager)
        self.act_verpreset = act("shield_check", "tb_verpreset", self.on_version_preset)
        self.act_makesfx = act("sfx", "tb_makesfx", self.start_build, "Ctrl+B",
                               color=ACCENT_INK)
        self.act_opts = act("options", "tb_opts", self.on_options)
        self.actions_toolbar = [self.act_open, self.act_save, self.act_saveas,
                                self.act_close, self.act_preset, self.act_verpreset,
                                self.act_makesfx, self.act_opts]

    def _build_menus(self):
        mb = self.menuBar()
        # 顶层菜单用纯文字：PySide6 的 QMenuBar 只要 action 带图标就完全
        # 不渲染文字（QSS/代理样式均无法修复），实测纯文字时菜单项宽 94px
        # 正常显示文字。图标在下方主工具栏（打开文件/保存…）已完整呈现。

        # 文件
        m_file = mb.addMenu(TR("menu_file"))
        m_file.addAction(self.act_open)
        self.act_reload = QAction(get_icon("reset", 16, ICON_INK), TR("mi_reload"), self)
        self.act_reload.triggered.connect(self.on_reload)
        m_file.addAction(self.act_reload)
        m_file.addAction(self.act_save)
        self.act_saveas_menu = QAction(get_icon("saveas", 16, ICON_INK), TR("mi_saveas"), self)
        self.act_saveas_menu.triggered.connect(self.on_save_as)
        m_file.addAction(self.act_saveas_menu)
        self.act_close_menu = QAction(get_icon("close", 16, "#b91c1c"), TR("mi_close"), self)
        self.act_close_menu.triggered.connect(self.on_close_file)
        m_file.addAction(self.act_close_menu)
        self.mru_menu = m_file.addMenu(get_icon("up", 16, ICON_INK), TR("mi_mru"))
        m_file.addSeparator()
        act_exit = QAction(get_icon("close", 16, "#b91c1c"), TR("mi_exit"), self)
        act_exit.triggered.connect(self.close)
        m_file.addAction(act_exit)
        # 设置（顺序：选项 → 语言 → 预置配置管理 → 预置版本信息）
        m_sets = mb.addMenu(TR("menu_sets"))
        act_opts2 = QAction(get_icon("options", 16, ICON_INK), TR("mi_options"), self)
        act_opts2.triggered.connect(self.on_options)
        m_sets.addAction(act_opts2)
        m_lang = m_sets.addMenu(get_icon("swap", 16, ICON_INK), TR("mi_lang"))
        self.act_lang_zh = QAction("中文", m_lang, checkable=True)
        self.act_lang_en = QAction("English", m_lang, checkable=True)
        opts = self.settings.load_main()
        self.act_lang_zh.setChecked(opts["lang"] != "English")
        self.act_lang_en.setChecked(opts["lang"] == "English")
        self.act_lang_zh.triggered.connect(lambda: self.on_switch_lang("Chinese"))
        self.act_lang_en.triggered.connect(lambda: self.on_switch_lang("English"))
        m_lang.addAction(self.act_lang_zh)
        m_lang.addAction(self.act_lang_en)
        act_preset2 = QAction(get_icon("preset", 16, ICON_INK), TR("mi_preset_mgr"), self)
        act_preset2.triggered.connect(self.on_preset_manager)
        m_sets.addAction(act_preset2)
        act_verpreset2 = QAction(get_icon("shield_check", 16, ICON_INK), TR("mi_verpreset"), self)
        act_verpreset2.triggered.connect(self.on_version_preset)
        m_sets.addAction(act_verpreset2)
        # 帮助（语言自适应：跟随当前界面语言打开对应 CHM 文档）
        m_help = mb.addMenu(TR("menu_help"))
        act_help = QAction(get_icon("info", 16, ICON_INK), TR("mi_help"), self)
        act_help.triggered.connect(self.on_open_help)
        m_help.addAction(act_help)
        act_site = QAction(get_icon("folder_open", 16, ICON_INK), TR("mi_site"), self)
        act_site.triggered.connect(lambda: webbrowser.open(SITE_URL))
        m_help.addAction(act_site)
        m_3rd = m_help.addMenu(get_icon("package", 16, ICON_INK), TR("mi_3rd"))
        act_mod = QAction(get_icon("compress", 16, ICON_INK), TR("mi_sfxmod"), self)
        act_mod.triggered.connect(lambda: self.on_open_folder(
            os.path.join(self.app_dir, "3rdParty", "Modules")))
        # UPX 已并入 3rdParty 根目录（upx.exe），不再有独立目录，菜单仅保留模块项
        m_3rd.addAction(act_mod)
        m_help.addSeparator()
        act_about = QAction(get_icon("info", 16, ICON_INK), TR("mi_about"), self)
        act_about.triggered.connect(self.on_about)
        m_help.addAction(act_about)

    def _build_toolbar(self):
        self.toolbar = self.addToolBar("main")
        self.toolbar.setMovable(False)
        # 图标下方显示文字（QToolButton.ToolButtonTextUnderIcon）
        for a in self.actions_toolbar:
            self.toolbar.addAction(a)
            if a is self.act_close:
                self.toolbar.addSeparator()
        for a in self.actions_toolbar:
            w = self.toolbar.widgetForAction(a)
            if w is not None:
                w.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)

    def _build_statusbar(self):
        # 状态栏：只展示全局「当前配置脚本」行，路径输入框占满整条状态栏。
        # 原左侧「当前文件路径」文本不再显示（文件路径已在窗口标题栏呈现）；
        # status_label 对象保留（隐藏），兼容状态文本 API 与测试。
        sb = QStatusBar()
        self.status_label = QLabel(TR("status_ready"))
        self.status_label.setVisible(False)
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(2, 0, 2, 0)
        lay.setSpacing(6)
        lbl_cs = QLabel(TR("lbl_cfgscript"))
        lay.addWidget(lbl_cs)
        lay.addWidget(self.tab_sfx.inp_cfgscript, 1)
        lay.addWidget(self.tab_sfx.btn_cs_open)
        lay.addWidget(self.tab_sfx.btn_cs_swap)
        # addWidget(stretch=1) 让配置行占满状态栏；去掉输入框宽度上限
        sb.addWidget(row, 1)
        self.setStatusBar(sb)
        # 状态栏内部懒创建的空壳会重新显示隐藏标签，setStatusBar 后再压一次
        self.status_label.hide()

    def _build_central(self):
        self.tabwidget = QTabWidget()
        # 页签图标与工具栏/按钮同源（ui/icons.py 彩色语义图标）
        tab_icons = {
            "tab_sfxfile": "package", "tab_main": "options",
            "tab_titletext": "edit", "tab_dialogs": "app",
            "tab_run": "play", "tab_delete": "delete",
            "tab_shortcuts": "key", "tab_env": "reset",
            "tab_output": "file",
        }
        keys = ("tab_sfxfile", "tab_main", "tab_titletext", "tab_dialogs",
                "tab_run", "tab_delete", "tab_shortcuts", "tab_env",
                "tab_output")
        self._tab_base_icons = [tab_icons[k] for k in keys]
        for i, (tab, key) in enumerate(zip(self.tabs_widgets, keys)):
            # 页签图标默认单色墨；选中态由 _refresh_tab_icons 染强调蓝
            self.tabwidget.addTab(tab, get_icon(tab_icons[key], 16, ICON_INK), TR(key))
            # 页签长说明收进悬浮提示（不占标签栏空间）
            self.tabwidget.tabBar().setTabToolTip(i, TR(key + "_tip"))
        # 选中页签图标跟随切换染色（与 QSS 下划线指示条同语义）
        self.tabwidget.currentChanged.connect(self._refresh_tab_icons)
        self._refresh_tab_icons()
        self.setCentralWidget(self.tabwidget)

    def _fit_window_size(self):
        """按页签内容、标签栏宽度与窗口框架计算最小/初始尺寸。

        宽度取「最宽页签内容」与「标签栏一行总宽」的较大者——真实字体
        （微软雅黑）下 9 个标签的总宽可能超过页签内容宽度，漏算会导致
        标签栏溢出、部分页签被滚动箭头藏起。
        高度取各页签滚动区内部 body 的实际需要（构造期 sizeHint 未按
        最终字体/QSS 结算会偏小，因此用估算上界兜底），再叠加 chrome
        高度，确保新页面内容不裁切。全部在运行时按当前环境实测，不硬编码。
        """
        tw = self.tabwidget
        avail = self.screen().availableGeometry()
        bar = tw.tabBar()
        # 构造期 sizeHint() 尚未按最终字体结算会偏小；用当前字体逐项实测
        # 文字宽 + QSS 内边距/间距/边框(共 36px) 得保守下限，取较大者兜底，
        # 保证「9 个页签一行放得下」在 show 前后都成立。
        fm = QFontMetrics(bar.font())
        # v3.5.0.6：页签图标常显（基础图标 + 徽标合成，不再被清空），
        # 估算须计入每页签图标宽 + 图标与文字间距，否则标签栏溢出。
        icon_w = bar.iconSize().width() + 4
        tab_w_est = sum(
            fm.horizontalAdvance(bar.tabText(i)) + 36 + icon_w
            for i in range(bar.count())
        )
        page_w = max(t.sizeHint().width() for t in self.tabs_widgets)
        bar_w = max(bar.sizeHint().width(), tab_w_est) + 24  # 标签栏两侧边距
        chrome_w = 16                                 # 页面左右边框 + 余量

        def _page_height(tab) -> int:
            # 带滚动区的页签（主菜单 / 自解压文件总览）：tab 的 minimumSizeHint
            # 只是滚动容器的下限（约 68px），要用内部 body 的实际高度，
            # 否则窗口最小高度过小、内容显示不全。
            scroll = tab.findChild(QScrollArea)
            if scroll is not None and scroll.widget() is not None:
                body = scroll.widget().sizeHint().height()
                # 构造期 QSS/字体尚未结算，body 的 sizeHint 可能偏小；
                # 按行高估算上界（标题 24px + 输入行 40px + 间距 16px），取较大者。
                est = 4 * 40 + 60 + 100  # 4 个输入行 + 标题区 + 说明/间距余量
                return max(body, est)
            return tab.minimumSizeHint().height()

        page_h = max(_page_height(t) for t in self.tabs_widgets)
        chrome_h = (
            8                                   # 页面上下边框
            + tw.tabBar().sizeHint().height()   # 标签栏
            + self.menuBar().sizeHint().height()
            + self.toolbar.sizeHint().height()
            + self.statusBar().sizeHint().height()
            + 24                                # 余量（覆盖 chrome 各部件先后的尺寸微差）
        )
        min_w = min(max(page_w, bar_w) + chrome_w, avail.width() - 40)
        # 窄屏（如 800×600 测试屏）下屏幕截断会让末页签被滚动箭头藏起；
        # 页签全部可见是硬约束，优先于"窗口不超出屏幕"。
        min_w = max(min_w, bar_w + chrome_w)
        min_h = min(page_h + chrome_h, avail.height() - 60)
        self.setMinimumSize(min_w, min_h)
        self.resize(min_w, min_h)

    # ------------------------------------------------------------------
    # 数据同步（§3.2）
    # ------------------------------------------------------------------
    def collect_all(self):
        for tab in self.tabs_widgets:
            tab.collect(self.project)

    def apply_all(self):
        self._loading = True
        try:
            for tab in self.tabs_widgets:
                tab.apply(self.project)
        finally:
            self._loading = False
        self.update_output()
        self.dirty = False
        self._update_title()

    def _on_tab_changed(self):
        if self._loading:
            return
        self.update_output()
        self.dirty = True
        self._update_title()

    def update_output(self):
        self.collect_all()
        # 使用外部配置文件时直接展示其内容
        if self.project.use_ext_cfg and self.project.ext_cfg_file \
                and os.path.isfile(self.project.ext_cfg_file):
            try:
                text = self._read_config_text(self.project.ext_cfg_file)
            except OSError:
                text = None
            if text:
                self.tab_output.set_text(text)
                return
        basic, _ = build_config(self.project)
        self.tab_output.set_text(basic)

    def _refresh_tab_icons(self, *_):
        """页签图标刷新：未选中 = 单色墨 ICON_INK，选中 = 强调蓝 ACCENT_INK。

        兼容旧入口：页签只显示同源基础图标，不再叠加校验红/黄点（用户反馈
        红点干扰视觉）；刷新时机不变（装配后、页签切换时及外部调用）。
        """
        for i, name in enumerate(self._tab_base_icons):
            color = ACCENT_INK if self.tabwidget.currentIndex() == i else ICON_INK
            self.tabwidget.setTabIcon(i, get_icon(name, 16, color))

    # 向后兼容：旧名称（校验徽标时代入口）仍指向同一实现
    _update_tab_badges = _refresh_tab_icons

    def _reset_project(self):
        fresh = SFXProject()
        self.project.__dict__.update(fresh.__dict__)
        self._apply_startup_defaults()

    # ------------------------------------------------------------------
    # 窗口标题 / 状态栏
    # ------------------------------------------------------------------
    def _update_title(self):
        name = os.path.basename(self.cur_file) if self.cur_file else TR("status_no_file")
        star = "*" if self.dirty else ""
        self.setWindowTitle(f"{star}{name} - {TR('app_title')}")

    def _set_status(self, text: str):
        self.status_label.setText(text)

    def _update_cfg_row(self):
        """状态栏「当前配置脚本」行灰化：仅在已打开 SFX exe 时可操作。"""
        self.tab_sfx.set_cfg_widgets(self._exe_loaded)

    def show_error(self, err_key: str, extra: str = ""):
        tr_key = ERROR_TEXT.get(err_key, err_key)
        QMessageBox.critical(self, TR("error"), TR(tr_key, extra) if extra else TR(tr_key))

    # ------------------------------------------------------------------
    # 文件管理（T14）
    # ------------------------------------------------------------------
    @staticmethod
    def _read_config_text(path: str) -> str | None:
        """读取 .txt/.ini 或 exe 内嵌配置行（;!@Install@!UTF-8! 段 + 附加行）。"""
        from app.sfx_splitter import read_config_text
        return read_config_text(path)

    def _confirm_if_dirty(self) -> bool:
        """未保存时询问。返回 False 表示用户取消操作。"""
        if not self.dirty:
            return True
        box = QMessageBox(self)
        box.setWindowTitle(TR("question"))
        box.setText(TR("msg_cfg_modified"))
        btn_save = box.addButton(TR("save"), QMessageBox.AcceptRole)
        btn_discard = box.addButton(TR("btn_discard"), QMessageBox.DestructiveRole)
        btn_cancel = box.addButton(TR("cancel"), QMessageBox.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is btn_cancel:
            return False
        if clicked is btn_save and not self._do_save(self.cur_file):
            return False
        return True

    def open_file(self, path: str):
        lower = path.lower()
        # 7z/001 → 直接填入「7z 解压文件」；sfx → 填入「自解压模块」。
        # 对齐原版 _FileLoad：仅填充对应字段，不改当前工程文件（cur_file），
        # 避免 Ctrl+S 把配置文本写进二进制文件造成损坏。
        if lower.endswith((".7z", ".001")):
            self.tab_sfx.inp_arc.setText(self._display_path(path))
            self.tab_sfx.chk_arc.setChecked(True)
            self.tabwidget.setCurrentWidget(self.tab_sfx)
            self._set_status(TR("msfx_arc_set", path))
            return
        if lower.endswith(".sfx"):
            self.tab_sfx.inp_mod.setText(self._display_path(path))
            self.tab_sfx.chk_mod.setChecked(True)
            self.tabwidget.setCurrentWidget(self.tab_sfx)
            self._set_status(TR("msfx_mod_set", path))
            return
        self._open_config(path)

    def _apply_version_preset(self):
        """预置版本信息覆盖：非空预置字段写入工程（预置已配置即默认覆盖）。

        在打开 exe 包 / 配置文件解析完成后调用；空预置字段不影响从文件
        读到的原值。任一字段被覆盖即置 include_version，确保写入配置脚本。
        """
        preset = self.settings.load_version_preset()
        overrides = {name: getattr(preset, name)
                     for name in VERSION_PRESET_FIELDS if getattr(preset, name)}
        if not overrides:
            return
        for name, value in overrides.items():
            setattr(self.project.version_info, name, value)
        self.project.include_version = True

    def _open_config(self, path: str):
        if not self._confirm_if_dirty():
            return
        try:
            text = self._read_config_text(path)
        except OSError as exc:
            QMessageBox.critical(self, TR("error"), str(exc))
            return
        if text is None or not detect_cfg_valid(text):
            QMessageBox.warning(self, TR("warning"), TR("msg_invalid_cfg", path))
            return
        self._reset_project()
        parse_config(text, self.project)
        # 程序选项：载入配置无模块信息时自动使用默认模块
        if self.settings.load_main()["auto_select_module"] and \
                not self.project.sfx_module:
            self.project.use_default_module = True
        # 打开 SFX exe：纯 Python 拆解出 sfx.sfx / sfx.7z / sfx.ico / sfx.txt
        # （替代 SFXSPLIT.EXE），解压到 %TEMP%\7zSFXBuilder_N\sfx_files\
        self._exe_loaded = path.lower().endswith(".exe")
        self._update_cfg_row()
        if path.lower().endswith(".exe"):
            from app.sfx_splitter import split_sfx
            try:
                parts = split_sfx(path)
            except OSError:
                parts = None
            if parts:
                # 拆解回填期间屏蔽 changed→collect_all：否则 set_config_source
                # 触发 textChanged→collect_all 会用空控件值覆写刚回填的项目字段
                self._loading = True
                try:
                    p = self.project
                    p.archive = parts.get("archive", p.archive)
                    p.archive_checked = True
                    p.sfx_module = parts.get("module", p.sfx_module)
                    p.module_checked = True
                    p.use_default_module = False
                    p.sfx_icon = parts.get("icon", p.sfx_icon)
                    p.icon_checked = True
                    p.sfx_name = path
                    p.name_checked = True
                    # 与 tab_sfx.collect 的语义一致：配置脚本行有值即使用外部配置
                    p.use_ext_cfg = True
                    p.ext_cfg_file = parts["config"]
                    self.tab_sfx.set_config_source(self._display_path(parts["config"]))
                finally:
                    self._loading = False
        self.cur_file = path
        self._apply_version_preset()
        self.apply_all()
        self._push_mru(path)
        self._set_status(path)

    def on_ext_cfg_changed(self, path: str):
        """配置脚本行变更：填入有效路径时重置「配置脚本」页签，清空时恢复内置配置。"""
        if self._loading:
            return
        path = (path or "").strip()
        if not path:
            self.project.use_ext_cfg = False
            self.project.ext_cfg_file = ""
            return
        try:
            text = self._read_config_text(path)
        except OSError as exc:
            QMessageBox.critical(self, TR("error"), str(exc))
            return
        if text is None or not detect_cfg_valid(text):
            QMessageBox.warning(self, TR("warning"), TR("msg_invalid_cfg", path))
            return
        self._reset_project()
        parse_config(text, self.project)
        self.project.use_ext_cfg = True
        self.project.ext_cfg_file = path
        self.cur_file = path
        self._apply_version_preset()
        self.apply_all()
        self._push_mru(path)
        self._set_status(path)

    def on_open(self):
        path, _ = QFileDialog.getOpenFileName(self, TR("mi_open"), "",
                                              TR("filter_open"))
        if path:
            self.open_file(path)

    def on_reload(self):
        if self.cur_file:
            self.open_file(self.cur_file)

    def _do_save(self, path: str) -> bool:
        if not path:
            return False
        self.collect_all()
        _, full = build_config(self.project)
        try:
            with open(path, "w", encoding="utf-8-sig", newline="\r\n") as f:
                f.write(full)
        except OSError as exc:
            QMessageBox.critical(self, TR("error"), str(exc))
            return False
        self.cur_file = path
        self.dirty = False
        self._update_title()
        self._push_mru(path)
        self._set_status(TR("msg_saved", path))
        return True

    def on_save(self):
        if self.cur_file:
            self._do_save(self.cur_file)
        else:
            self.on_save_as()

    def on_save_as(self):
        path, _ = QFileDialog.getSaveFileName(self, TR("mi_saveas"), "",
                                              TR("filter_cfg"))
        if path:
            self._do_save(path)

    def on_close_file(self):
        if self.dirty:
            box = QMessageBox(self)
            box.setWindowTitle(TR("question"))
            box.setText(TR("msg_close_file"))
            btn_save = box.addButton(TR("save"), QMessageBox.AcceptRole)
            box.addButton(TR("btn_discard"), QMessageBox.DestructiveRole)
            btn_cancel = box.addButton(TR("cancel"), QMessageBox.RejectRole)
            box.exec()
            clicked = box.clickedButton()
            if clicked is btn_cancel:
                return
            if clicked is btn_save and not self._do_save(self.cur_file):
                return
        self._reset_project()
        self.cur_file = ""
        self._exe_loaded = False
        self.apply_all()
        self._update_cfg_row()
        self._set_status(TR("status_no_file"))

    # ---- MRU ----
    def _push_mru(self, path: str):
        items = self.settings.load_mru()
        path = os.path.normpath(os.path.abspath(path))
        items = [path] + [i for i in items if i != path]
        self.settings.save_mru(items[:5])
        self.rebuild_mru_menu()

    def rebuild_mru_menu(self):
        self.mru_menu.clear()
        items = self.settings.load_mru()
        for item in items:
            act = QAction(item, self.mru_menu)
            act.triggered.connect(lambda _=False, p=item: self.open_file(p))
            self.mru_menu.addAction(act)
        self.mru_menu.addSeparator()
        act_clear = QAction(TR("mi_mru_clear"), self.mru_menu)
        act_clear.triggered.connect(self._clear_mru)
        self.mru_menu.addAction(act_clear)

    def _clear_mru(self):
        self.settings.save_mru([])
        self.rebuild_mru_menu()

    # ------------------------------------------------------------------
    # 拖拽（P0-17）
    # ------------------------------------------------------------------
    def dragEnterEvent(self, event: QDragEnterEvent):
        urls = event.mimeData().urls()
        if urls and any(u.toLocalFile().lower().endswith(
                (".ini", ".txt", ".exe", ".7z", ".001", ".sfx"))
                or os.path.isdir(u.toLocalFile()) for u in urls):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        paths = [u.toLocalFile() for u in event.mimeData().urls()]
        self.ingest_dropped_paths(paths)

    def ingest_dropped_paths(self, paths: list) -> None:
        """处理拖入路径：文件夹加入待打包清单，其余按扩展名走 open_file。"""
        folders = []
        for path in paths:
            if os.path.isdir(path):
                folders.append(path)   # 文件夹 -> 待打包清单
                continue
            if path.lower().endswith((".ini", ".txt", ".exe", ".7z", ".001", ".sfx")):
                self.open_file(path)
                break
        if folders:
            added = 0
            for folder in folders:
                folder = os.path.normpath(os.path.abspath(folder))
                if folder not in self.project.files_to_archive:
                    self.project.files_to_archive.append(folder)
                    added += 1
            if added:
                self.update_output()
                self.dirty = True
                self._update_title()
                self._set_status(TR("msg_drop_folder", added,
                                    len(self.project.files_to_archive)))

    # ------------------------------------------------------------------
    # 构建（T15）
    # ------------------------------------------------------------------
    def start_build(self):
        self.collect_all()
        p = self.project
        opts = self.settings.load_main()
        # 配置校验器：构建前静态检查（error 阻断，warn 可继续）
        from app.config_validator import validate_project, format_issues
        issues = validate_project(p, self.app_dir)
        if issues:
            errors = [_m for lv, _m in issues if lv == "error"]
            box = QMessageBox(self)
            box.setWindowTitle(TR("validate_title"))
            if errors:
                box.setIcon(QMessageBox.Critical)
                box.setText(TR("validate_blocked", format_issues(issues)))
                box.exec()
                return
            box.setIcon(QMessageBox.Warning)
            box.setText(TR("validate_warnings", format_issues(issues)))
            cont = box.addButton(TR("continue_build"), QMessageBox.AcceptRole)
            box.addButton(TR("cancel"), QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is not cont:
                return
        # 模块校验
        if not p.sfx_module and not p.use_default_module:
            self.show_error("sfxmod_missing")
            return
        # 压缩包 / 文件校验
        if not p.archive and not p.files_to_archive:
            self.show_error("no_archive")
            return
        if p.files_to_archive and p.archive and os.path.isfile(p.archive):
            box = QMessageBox(self)
            box.setWindowTitle(TR("question"))
            box.setText(TR("msg_arc_vs_files", p.archive))
            yes = box.addButton(TR("yes"), QMessageBox.YesRole)
            no = box.addButton(TR("no"), QMessageBox.NoRole)
            box.exec()
            if box.clickedButton() is yes:
                p.files_to_archive = []
            else:
                p.archive = ""
        # 输出路径校验（AutoDetermineSFXPath）
        if not p.sfx_name:
            if not (p.archive and os.path.isfile(p.archive)) or not opts["auto_sfx_path"]:
                self.show_error("sfx_name_bad")
                return
        elif os.path.isfile(p.sfx_name) and not opts["overwrite_sfx"]:
            box = QMessageBox(self)
            box.setWindowTitle(TR("question"))
            box.setText(TR("msg_overwrite_sfx", p.sfx_name))
            yes = box.addButton(TR("yes"), QMessageBox.YesRole)
            no = box.addButton(TR("no"), QMessageBox.NoRole)
            box.exec()
            if box.clickedButton() is not yes:
                return
        # 构建期间禁用动作
        for a in self.actions_toolbar:
            a.setEnabled(False)
        dlg = BuildProgressDialog(self, self.project, self.app_dir,
                                  ignore_empty_vers=opts["ignore_empty_vers"])
        dlg.exec()
        for a in self.actions_toolbar:
            a.setEnabled(True)
        if dlg.exe_path:
            self._set_status(TR("msfx_done", dlg.exe_path))
            # 配置已固化进生成的 exe，视为已保存：退出/关闭不再提示保存
            # 中间配置文件。若生成后又改动任一控件，dirty 会被重新置位，
            # 仍会按规则提醒，避免丢失未固化的修改。
            self.dirty = False
            self._update_title()

    # ------------------------------------------------------------------
    # 菜单动作（T16）
    # ------------------------------------------------------------------
    def _display_path(self, path: str) -> str:
        """路径展示形式：程序资源相对化 / 临时目录环境变量化 / 分隔符统一。"""
        return display_path(path, self.app_dir)

    def on_version_preset(self):
        """预置版本信息：编辑随包默认版本信息（Settings.ini [VersionPreset]）。"""
        from ui.dialogs.version_preset_dialog import VersionPresetDialog
        VersionPresetDialog.edit(self, self.settings)

    def on_preset_manager(self):
        dlg = PresetManagerDialog(self, self.settings, self.project)
        dlg.exec()
        # 「应用」直接写入 project 后关闭，这里全量回填各页
        self.apply_all()

    def on_options(self):
        opts = self.settings.load_main()
        dlg = OptionsDialog(self, self.settings, opts)
        dlg.exec()
        if dlg.options:
            merged = {**opts, **dlg.options}
            pos = self.geometry()
            merged["x"], merged["y"] = pos.x(), pos.y()
            # 7z 路径等于随包路径时归一化为空串：不把绝对路径写死进 ini，
            # 程序挪目录后仍自动跟随 3rdParty/7z.exe。
            bundled = os.path.join(self.app_dir, "3rdParty", "7z.exe")
            if merged.get("7z_path") and \
                    os.path.normcase(merged["7z_path"]) == os.path.normcase(bundled):
                merged["7z_path"] = ""
            # UPX 路径同语义：等于随包路径时归一化为空串
            bundled_upx = os.path.join(self.app_dir, "3rdParty", "upx.exe")
            if merged.get("upx_path") and \
                    os.path.normcase(merged["upx_path"]) == os.path.normcase(bundled_upx):
                merged["upx_path"] = ""
            self.settings.save_main(merged)
            # 语言切换不热生效；但菜单勾选状态应与刚保存的值保持一致
            new_lang = merged.get("lang", "Chinese")
            self.act_lang_zh.setChecked(new_lang != "English")
            self.act_lang_en.setChecked(new_lang == "English")
            self._apply_startup_defaults()

    def on_switch_lang(self, lang_name: str):
        self.settings.set("Main", "Lang", lang_name)
        self.settings.save()
        self.act_lang_zh.setChecked(lang_name != "English")
        self.act_lang_en.setChecked(lang_name == "English")
        QMessageBox.information(self, TR("info"), TR("msg_lang_restart"))

    def on_open_chm(self, lang: str):
        path = os.path.join(self.app_dir, "3rdParty", CHM_FILES[lang])
        if os.path.isfile(path):
            os.startfile(path)
        else:
            self._set_status(TR("msg_help_missing", path))

    def on_open_help(self):
        """按当前界面语言打开对应的 CHM 帮助文档。"""
        lang = TR.get_lang()
        self.on_open_chm("en" if lang == "en" else "cn")

    def on_open_folder(self, folder: str):
        if os.path.isdir(folder):
            os.startfile(folder)
        else:
            self._set_status(TR("msg_help_missing", folder))

    def on_about(self):
        AboutDialog(self).exec()

    # ------------------------------------------------------------------
    # 关闭
    # ------------------------------------------------------------------
    def closeEvent(self, event):
        if not self._confirm_if_dirty():
            event.ignore()
            return
        pos = self.pos()
        self.settings.set("Main", "XPos", pos.x())
        self.settings.set("Main", "YPos", pos.y())
        self.settings.save()
        event.accept()
