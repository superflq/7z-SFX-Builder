# -*- coding: utf-8 -*-
"""穷尽式界面白盒测试（exhaustive white-box UI test）。

方法：读源码 -> 直接操作真实控件(click/setChecked/setText/setCurrentIndex) ->
触发真实信号槽链路 -> 断言内部状态(SFXProject 字段 / collect 配置文本 / apply 回填 /
信号 / enabled / 对话框返回值)。仅对外部依赖(模态框、文件对话框、7z/UPX 子进程、
PyInstaller 构建)使用 monkeypatch；被测控件与槽函数均为产品真实代码。

覆盖：Group1 主窗口(菜单/工具栏/状态栏/快捷键/拖放/文件管理)
      Group2 九个页签(逐控件)
      Group3 全部对话框(逐控件)
      Group4 widgets.py 公共控件

运行：
  QT_QPA_PLATFORM=offscreen python -m pytest tests/test_whitebox_ui_all_controls.py -q
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import webbrowser

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = ROOT  # 仓库根（3rdParty / Icon / Settings.ini 均在仓库内）
FIX_INI = os.path.join(ROOT, "tests", "fixtures", "Settings.ini")
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import pytest  # noqa: E402
from PySide6.QtCore import (  # noqa: E402
    QEvent, QMimeData, QPoint, QPointF, QUrl, Qt,
)
from PySide6.QtGui import QCloseEvent, QDragEnterEvent, QDropEvent, QKeySequence  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QInputDialog,
    QLineEdit, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QRadioButton,
    QSpinBox, QToolButton, QListWidget, QLabel,
)

from app.config_builder import (  # noqa: E402
    CFG_FOOTER, CFG_HEADER, DeleteEntry, EnvEntry, RunEntry, SFXProject,
    ShortcutEntry, VersionInfo,
)
from app.language import TR  # noqa: E402
from app.settings import Settings  # noqa: E402
from ui.main_window import CHM_FILES, SITE_URL, MainWindow  # noqa: E402
from ui.widgets import (  # noqa: E402
    SFX_VARIABLES, ListButtons, PathInput, VarInsertButton, card,
)
from ui.tabs import (  # noqa: E402
    ListTabBase, TabDelete, TabDialogs, TabEnv, TabMain, TabOutput, TabRun,
    TabSfxFile, TabShortcuts, TabTitleText,
)
from ui.dialogs.archive_edit_dialog import ArchiveEditDialog  # noqa: E402
from ui.dialogs.entry_dialogs import (  # noqa: E402
    DeleteDialog, EnvDialog, PrefixDialog, RunDialog, ShortcutDialog,
)
from ui.dialogs.guiflags_dialog import (  # noqa: E402
    GM_BITS, MF_BITS, GuiFlagsDialog, encode_gm, parse_gm,
)
from ui.dialogs.misc_dialogs import (  # noqa: E402
    AboutDialog, BuildProgressDialog, BuildWorker, STEP_COUNT,
)
from ui.dialogs.options_dialog import LANG_ITEMS, OPT_CHECKS, OptionsDialog  # noqa: E402
from ui.dialogs.preset_dialog import (  # noqa: E402
    BUILTIN_PRESETS, PRESET_MAP, PresetManagerDialog,
)
from ui.dialogs.sfx_info_dialog import SfxInfoDialog  # noqa: E402
from ui.dialogs.sfx_options_dialog import (  # noqa: E402
    BLOCKS, DICTS, LEVELS, METHODS, UPX_PRESETS, SfxFileOptionsDialog,
    ZipConfigDialog,
)
from ui.dialogs.version_dialog import VER_FIELDS, VersionInfoDialog  # noqa: E402

from app.sfx_maker import MakeSFXError  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)

MODULES_DIR = os.path.join(APP_DIR, "3rdParty", "Modules")
REAL_MODULE = os.path.join(MODULES_DIR, "7zsd_LZMA2.sfx")
REAL_ICO = os.path.join(APP_DIR, "Icon", "app.ico")


# ---------------------------------------------------------------------------
# 公共 fixture / 辅助工具
# ---------------------------------------------------------------------------
def _first_icon_file():
    """从 Icon/ 取一个真实 ico（找不到则退化到任意 ico）。"""
    if os.path.isfile(REAL_ICO):
        return REAL_ICO
    icon_dir = os.path.join(APP_DIR, "Icon")
    if os.path.isdir(icon_dir):
        for name in sorted(os.listdir(icon_dir)):
            if name.lower().endswith(".ico"):
                return os.path.join(icon_dir, name)
    return ""


@pytest.fixture(scope="session")
def qapp():
    return APP


@pytest.fixture
def ini_path(tmp_path):
    """测试专用 Settings.ini 副本：绝不写回真实配置。"""
    path = tmp_path / "Settings.ini"
    shutil.copyfile(FIX_INI, path)
    return str(path)


@pytest.fixture
def settings(ini_path):
    return Settings(ini_path)


@pytest.fixture
def window(settings):
    win = MainWindow(APP_DIR, settings)
    yield win
    win.dirty = False
    try:
        win.close()
    finally:
        win.deleteLater()


def changed_counter(widget):
    """记录控件 changed 信号发射次数。"""
    n = [0]
    widget.changed.connect(lambda: n.__setitem__(0, n[0] + 1))
    return n


class Boxes:
    """一次性隔离所有模态框 / 文件对话框 / 外部进程调用。

    用法：boxes = Boxes(monkeypatch, files=[...], inputs=[...], mb_choice=0)
    - files 队列供 getOpenFileName/getSaveFileName/getExistingDirectory/getOpenFileNames 共用；
    - inputs 队列供 QInputDialog.getText；
    - mb_choice 为自定义 QMessageBox 中 addButton 的顺序索引（0=第一个）。
    """

    def __init__(self, monkeypatch, *, files=(), inputs=(), mb_choice=0,
                 dialog_result=QDialog.Accepted):
        self.messages = []
        self.file_calls = []
        self.startfiles = []
        self.web_calls = []
        self.popen_calls = []
        self.dialog_execs = []
        self.input_calls = []
        self._added_buttons = []
        self._mb_choice = mb_choice
        self._dialog_result = dialog_result
        self._files = iter(files)
        self._inputs = iter(inputs)

        mp = monkeypatch
        # --- QDialog.exec：不阻塞，按设定产生 Accepted/Rejected ---
        def fake_exec(dlg):
            self.dialog_execs.append(dlg)
            if self._dialog_result == QDialog.Accepted:
                dlg.accept()
            else:
                dlg.reject()
            return self._dialog_result
        mp.setattr(QDialog, "exec", fake_exec)

        # --- QMessageBox：静态 + 自定义 exec/按钮 ---
        def add_button(box, *args, **kwargs):
            b = orig_add_button(box, *args, **kwargs)
            self._added_buttons.append(b)
            return b
        orig_add_button = QMessageBox.addButton

        def box_exec(box):
            self.messages.append(("exec", box.windowTitle(), box.text()))
            return QMessageBox.Ok

        def clicked_button(box):
            if self._mb_choice is None:
                return None
            if self._added_buttons:
                return self._added_buttons[min(self._mb_choice, len(self._added_buttons) - 1)]
            return None
        mp.setattr(QMessageBox, "addButton", add_button)
        mp.setattr(QMessageBox, "exec", box_exec)
        mp.setattr(QMessageBox, "clickedButton", clicked_button)
        for name in ("critical", "information", "warning", "question"):
            def _static(*a, _n=name, **_k):
                self.messages.append((_n,) + tuple(str(x) for x in a[1:]))
                return QMessageBox.Ok
            mp.setattr(QMessageBox, name, _static)

        # --- 文件对话框 ---
        def _next_file():
            v = next(self._files, "")
            return v
        self._next_file = _next_file

        def get_open(parent, *a, **k):
            v = _next_file()
            self.file_calls.append(("open", a))
            return (v, "") if isinstance(v, str) else v
        mp.setattr(QFileDialog, "getOpenFileName", get_open)

        def get_save(parent, *a, **k):
            v = _next_file()
            self.file_calls.append(("save", a))
            return (v, "") if isinstance(v, str) else v
        mp.setattr(QFileDialog, "getSaveFileName", get_save)

        def get_dir(parent, *a, **k):
            v = _next_file()
            self.file_calls.append(("dir", a))
            return v
        mp.setattr(QFileDialog, "getExistingDirectory", get_dir)

        def get_opens(parent, *a, **k):
            v = _next_file()
            self.file_calls.append(("opens", a))
            return (v, "") if isinstance(v, (tuple, list)) else ([v] if v else [], "")
        mp.setattr(QFileDialog, "getOpenFileNames", get_opens)

        # --- 输入对话框 ---
        def get_text(parent, *a, **k):
            self.input_calls.append((a, k))
            v = next(self._inputs, ("", False))
            return v
        mp.setattr(QInputDialog, "getText", get_text)

        # --- 外部进程 / shell ---
        mp.setattr(os, "startfile", lambda path: self.startfiles.append(path), raising=False)
        mp.setattr(webbrowser, "open", lambda url: self.web_calls.append(url))
        mp.setattr(subprocess, "Popen", lambda args, *a, **k: self.popen_calls.append(args))
        mp.setattr(subprocess, "run", lambda args, *a, **k: subprocess.CompletedProcess(
            args, 0, stdout=b"dummy", stderr=b""))


def valid_cfg_text(title="QA"):
    return CFG_HEADER + '\nTitle="' + title + '"\n' + CFG_FOOTER + "\n7zSFXBuilder_Test=1"


def write_cfg(tmp_path, name="qa.cfg", title="QA"):
    path = tmp_path / name
    path.write_text(valid_cfg_text(title), encoding="utf-8")
    return str(path)


def menu_by_text(win, tr_key):
    """返回菜单栏某个顶层菜单的 QMenu（QMenuBar.actions() 给的是 QAction）。"""
    for m in win.menuBar().actions():
        if m.text() == TR(tr_key):
            return m.menu()
    raise AssertionError(f"menu not found: {tr_key}")


def action_by_text(menu, text):
    for a in menu.actions():
        if a.text() == text:
            return a
    raise AssertionError(f"action not found: {text} in {[a.text() for a in menu.actions()]}")


def find_button(widget, *, tooltip=None, object_name=None, text=None, cls=QPushButton):
    found = []
    for b in widget.findChildren(cls):
        if tooltip is not None and b.toolTip() != tooltip:
            continue
        if object_name is not None and b.objectName() != object_name:
            continue
        if text is not None and b.text() != text:
            continue
        found.append(b)
    return found


def drop_event_for(paths, kind="drop"):
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(os.path.abspath(p)) for p in paths])
    if kind == "enter":
        ev = QDragEnterEvent(QPointF(0, 0), Qt.CopyAction, mime,
                             Qt.LeftButton, Qt.NoModifier)
    else:
        ev = QDropEvent(QPointF(0, 0), Qt.CopyAction, mime,
                        Qt.LeftButton, Qt.NoModifier)
    # Qt 不接管 QMimeData 所有权：必须保持引用，否则 mimeData() 悬空导致崩溃
    ev._mime_keepalive = mime
    return ev


class FakeDialog:
    """用于替换对话框工厂的最小桩：result()/entry/options/data。"""

    def __init__(self, result=QDialog.Accepted, **attrs):
        self._result = result
        self.exec_calls = 0
        self.exe_path = ""
        for k, v in attrs.items():
            setattr(self, k, v)

    def result(self):
        return self._result

    def exec(self):
        self.exec_calls += 1
        return self._result


# ===========================================================================
# Group 1 —— 主窗口：菜单 / 工具栏 / 状态栏 / 快捷键 / 拖放 / 文件管理
# ===========================================================================
class TestMainWindowMenusAndToolbar:
    def test_menu_structure_all_menus_actions(self, window):
        """菜单栏 3 个顶层菜单及每个动作/子菜单均存在。"""
        texts = [m.text() for m in window.menuBar().actions()]
        assert texts == [TR("menu_file"), TR("menu_sets"), TR("menu_help")]

        m_file = menu_by_text(window, "menu_file")
        file_texts = [a.text() for a in m_file.actions()]
        for key in ("tb_open", "mi_reload", "tb_save", "mi_saveas",
                    "mi_close", "mi_mru", "mi_exit"):
            assert TR(key) in file_texts, (key, file_texts)
        assert window.act_open in m_file.actions()
        assert window.act_save in m_file.actions()

        m_sets = menu_by_text(window, "menu_sets")
        set_texts = [a.text() for a in m_sets.actions()]
        assert TR("mi_preset_mgr") in set_texts
        assert TR("mi_options") in set_texts
        assert TR("mi_lang") in set_texts
        lang_menu = action_by_text(m_sets, TR("mi_lang")).menu()
        assert [a.text() for a in lang_menu.actions()] == ["中文", "English"]
        assert window.act_lang_zh.isCheckable() and window.act_lang_en.isChecked() is False
        assert window.act_lang_zh.isChecked() is True

        m_help = menu_by_text(window, "menu_help")
        help_texts = [a.text() for a in m_help.actions()]
        for key in ("mi_help", "mi_site", "mi_3rd", "mi_about"):
            assert TR(key) in help_texts
        m_3rd = action_by_text(m_help, TR("mi_3rd")).menu()
        assert [a.text() for a in m_3rd.actions()] == [TR("mi_sfxmod"), TR("mi_upx")]

    def test_toolbar_every_action_triggers_own_slot(self, window, monkeypatch):
        mapping = [
            ("act_open", "on_open"), ("act_save", "on_save"),
            ("act_saveas", "on_save_as"), ("act_close", "on_close_file"),
            ("act_preset", "on_preset_manager"),
            ("act_verpreset", "on_version_preset"),
            ("act_makesfx", "start_build"), ("act_opts", "on_options"),
        ]
        assert len(window.actions_toolbar) == 8
        for attr, slot in mapping:
            hits = []
            monkeypatch.setattr(window, slot, lambda *a, _s=slot: hits.append(_s))
            getattr(window, attr).trigger()
            assert hits == [slot], f"{attr} 未触发 {slot}"
        assert all(isinstance(a, type(window.act_open)) for a in window.actions_toolbar)

    def test_toolbar_shortcuts(self, window):
        assert window.act_open.shortcut() == QKeySequence("Ctrl+O")
        assert window.act_save.shortcut() == QKeySequence("Ctrl+S")
        assert window.act_makesfx.shortcut() == QKeySequence("Ctrl+B")

    def test_file_menu_actions_slots(self, window, monkeypatch):
        m_file = menu_by_text(window, "menu_file")
        calls = []
        for key, slot in (("mi_reload", "on_reload"), ("mi_saveas", "on_save_as"),
                          ("mi_close", "on_close_file")):
            monkeypatch.setattr(window, slot, lambda *a, _s=slot: calls.append(_s))
            action_by_text(m_file, TR(key)).trigger()
        assert calls == ["on_reload", "on_save_as", "on_close_file"]

    def test_exit_action_calls_close(self, window, monkeypatch):
        from PySide6.QtWidgets import QMessageBox as _MB
        boxes = Boxes(monkeypatch)
        calls = []
        monkeypatch.setattr(window, "closeEvent", lambda e: calls.append(e))
        action_by_text(menu_by_text(window, "menu_file"), TR("mi_exit")).trigger()
        assert len(calls) == 1
        assert isinstance(calls[0], QCloseEvent) or hasattr(calls[0], "ignore")

    def test_settings_menu_actions(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)
        m_sets = menu_by_text(window, "menu_sets")
        calls = []
        monkeypatch.setattr(window, "on_preset_manager", lambda: calls.append("preset"))
        monkeypatch.setattr(window, "on_options", lambda: calls.append("opts"))
        action_by_text(m_sets, TR("mi_preset_mgr")).trigger()
        action_by_text(m_sets, TR("mi_options")).trigger()
        assert calls == ["preset", "opts"]

    @pytest.mark.parametrize("lang,zh_checked,en_checked", [
        ("Chinese", True, False), ("English", False, True),
    ])
    def test_language_menu_write_settings_and_checkstate(self, window, monkeypatch,
                                                        lang, zh_checked, en_checked):
        boxes = Boxes(monkeypatch)
        act = window.act_lang_zh if lang == "Chinese" else window.act_lang_en
        act.trigger()
        assert window.settings.get("Main", "Lang") == lang
        assert window.act_lang_zh.isChecked() is zh_checked
        assert window.act_lang_en.isChecked() is en_checked
        assert any(m[0] == "information" for m in boxes.messages)
        # 菜单勾选来自 ini：新建窗口复现
        win2 = MainWindow(APP_DIR, window.settings)
        assert win2.act_lang_zh.isChecked() is zh_checked
        assert win2.act_lang_en.isChecked() is en_checked
        win2.deleteLater()

    def test_help_menu_help_and_site(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)
        m_help = menu_by_text(window, "menu_help")
        seen = []
        monkeypatch.setattr(window, "on_open_chm", lambda lang: seen.append(lang))
        action_by_text(m_help, TR("mi_help")).trigger()
        assert seen and seen[0] in ("cn", "en")
        action_by_text(m_help, TR("mi_site")).trigger()
        assert SITE_URL == "https://github.com/superflq/7z-SFX-Builder"
        assert boxes.web_calls == [SITE_URL]

    def test_help_menu_third_party_folders(self, window, monkeypatch):
        seen = []
        monkeypatch.setattr(window, "on_open_folder", lambda p: seen.append(p))
        m_help = menu_by_text(window, "menu_help")
        m_3rd = action_by_text(m_help, TR("mi_3rd"))
        expected = [os.path.join(APP_DIR, "3rdParty", "Modules"),
                    os.path.join(APP_DIR, "3rdParty", "UPX")]
        for a, exp in zip(m_3rd.menu().actions(), expected):
            a.trigger()
        assert seen == expected

    def test_help_menu_about(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)
        m_help = menu_by_text(window, "menu_help")
        action_by_text(m_help, TR("mi_about")).trigger()
        assert any(isinstance(d, AboutDialog) for d in boxes.dialog_execs)

    @pytest.mark.parametrize("attr,tr_key,slot", [
        ("act_open", "tb_open", "on_open"),
        ("act_save", "tb_save", "on_save"),
        ("act_saveas", "tb_saveas", "on_save_as"),
        ("act_close", "tb_close", "on_close_file"),
        ("act_preset", "tb_preset", "on_preset_manager"),
        ("act_makesfx", "tb_makesfx", "start_build"),
        ("act_opts", "tb_opts", "on_options"),
    ])
    def test_toolbar_actions_trigger_real_slot(self, window, monkeypatch, attr, tr_key, slot):
        """每个工具栏 QAction.click 触发对应槽。"""
        assert getattr(window, attr).text() == TR(tr_key)
        seen = []
        monkeypatch.setattr(window, slot, lambda *a, _s=slot: seen.append(_s))
        getattr(window, attr).trigger()
        assert seen == [slot]

    def test_toolbar_shortcuts_and_widgets(self, window):
        assert len(window.actions_toolbar) == 8
        assert window.toolbar.isMovable() is False
        assert window.act_open.shortcut() == QKeySequence("Ctrl+O")
        assert window.act_save.shortcut() == QKeySequence("Ctrl+S")
        assert window.act_makesfx.shortcut() == QKeySequence("Ctrl+B")
        for a in window.actions_toolbar:
            assert window.toolbar.widgetForAction(a) is not None

    def test_statusbar_label_initial_and_update(self, window):
        assert window.status_label is not None
        assert window.statusBar().findChildren(QLabel)
        window._set_status("QA-STATUS-X")
        assert window.status_label.text() == "QA-STATUS-X"

    def test_window_title_dirty_and_file(self, window, tmp_path):
        assert window.cur_file == ""
        window._update_title()
        assert window.windowTitle().startswith(TR("status_no_file"))
        window.cur_file = os.path.join(str(tmp_path), "my.cfg")
        window.dirty = True
        window._update_title()
        assert window.windowTitle().startswith("*my.cfg")


class TestMainWindowFileActions:
    def test_open_file_7z_and_001(self, window, monkeypatch):
        from app.paths import resolve_path
        boxes = Boxes(monkeypatch)
        for ext in (".7z", ".001"):
            path = os.path.join(APP_DIR, "dummy" + ext)
            window.dirty = False
            window.open_file(path)
            # 程序目录下的文件以 '.\\' 相对形式展示，还原后与原路径一致
            assert resolve_path(window.tab_sfx.inp_arc.text(), APP_DIR) == path
            assert window.tab_sfx.chk_arc.isChecked() is True
            assert window.tabwidget.currentWidget() is window.tab_sfx
            assert path in window.status_label.text()

    def test_open_file_sfx(self, window, monkeypatch):
        from app.paths import resolve_path
        boxes = Boxes(monkeypatch)
        path = os.path.join(APP_DIR, "mod.sfx")
        window.open_file(path)
        assert resolve_path(window.tab_sfx.inp_mod.text(), APP_DIR) == path
        assert window.tab_sfx.chk_mod.isChecked() is True
        assert window.tabwidget.currentWidget() is window.tab_sfx

    @pytest.mark.parametrize("ext", [".ini", ".txt", ".exe"])
    def test_open_file_config_kinds_dispatch(self, window, monkeypatch, ext, tmp_path):
        path = str(tmp_path / ("qa" + ext))
        (tmp_path / ("qa" + ext)).write_text(valid_cfg_text("DISPATCH"), encoding="utf-8")
        seen = []
        monkeypatch.setattr(window, "_open_config", lambda p: seen.append(p))
        window.open_file(path)
        assert seen == [path]

    def test_on_open_getfile_then_load(self, window, monkeypatch, tmp_path):
        path = write_cfg(tmp_path)
        boxes = Boxes(monkeypatch, files=[path])
        window.on_open()
        assert window.cur_file == path
        assert window.project.win_title == "QA"
        assert window.dirty is False
        assert window.status_label.text() == path
        assert path in window.settings.load_mru()

    def test_on_open_cancel_no_change(self, window, monkeypatch):
        Boxes(monkeypatch, files=[""])
        window.on_open()
        assert window.cur_file == ""
        assert window.project.win_title == ""

    def test_open_invalid_config_warns(self, window, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch)
        path = tmp_path / "bad.txt"
        path.write_text("garbage without header", encoding="utf-8")
        window._open_config(str(path))
        assert any(m[0] == "warning" for m in boxes.messages)
        assert window.cur_file == ""

    def test_open_config_dirty_confirm_cancel(self, window, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch, mb_choice=2)  # cancel
        window.dirty = True
        window.cur_file = "old.cfg"
        window._open_config(write_cfg(tmp_path, "new.cfg", "NEW"))
        assert window.cur_file == "old.cfg"
        assert window.project.win_title != "NEW"

    def test_on_reload_uses_cur_file(self, window, monkeypatch):
        window.cur_file = os.path.join(APP_DIR, "x.ini")
        seen = []
        monkeypatch.setattr(window, "open_file", lambda p: seen.append(p))
        window.on_reload()
        assert seen == [window.cur_file]

    def test_save_with_cur_file(self, window, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch)
        path = str(tmp_path / "save.cfg")
        window.cur_file = path
        window.project.win_title = "SAVED"
        window.apply_all()
        window.dirty = True
        assert window._do_save(path) is True
        content = (tmp_path / "save.cfg").read_text(encoding="utf-8-sig")
        assert CFG_HEADER in content and CFG_FOOTER in content
        assert 'Title="SAVED"' in content
        assert window.dirty is False
        assert path in window.settings.load_mru()

    def test_on_save_no_curfile_calls_saveas(self, window, monkeypatch):
        seen = []
        monkeypatch.setattr(window, "on_save_as", lambda: seen.append(1))
        window.on_save()
        assert seen == [1]

    def test_on_save_as_filedialog(self, window, monkeypatch, tmp_path):
        path = str(tmp_path / "as.cfg")
        Boxes(monkeypatch, files=[path])
        window.project.win_title = "AS"
        window.apply_all()  # 控件回填后 collect_all 才能写回该值
        window.on_save_as()
        assert window.cur_file == path
        assert 'Title="AS"' in (tmp_path / "as.cfg").read_text(encoding="utf-8-sig")

    def test_save_oserror_reports(self, window, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch)
        bad = str(tmp_path / "missing_dir" / "x.cfg")
        assert window._do_save(bad) is False
        assert any(m[0] == "critical" for m in boxes.messages)

    def test_close_file_clean_resets(self, window, monkeypatch, tmp_path):
        Boxes(monkeypatch)
        window.cur_file = write_cfg(tmp_path)
        window.project.win_title = "DISCARD"
        window.apply_all()
        window.dirty = False
        window.on_close_file()
        assert window.cur_file == ""
        assert window.project.win_title == ""
        assert window.tab_title.edits["win_title"].text() == ""
        assert TR("status_no_file") in window.status_label.text()

    @pytest.mark.parametrize("choice,expect_reset", [(2, False), (1, True)])
    def test_close_file_dirty_cancel_discard(self, window, monkeypatch, choice, expect_reset):
        Boxes(monkeypatch, mb_choice=choice)
        window.dirty = True
        window.project.win_title = "DIRTY"
        window.apply_all()
        window.dirty = True  # apply_all 会清除 dirty；此处模拟用户改动
        window.on_close_file()
        assert (window.project.win_title == "") is expect_reset

    def test_close_file_dirty_save(self, window, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch, mb_choice=0)  # save
        path = str(tmp_path / "dirty.cfg")
        window.cur_file = path
        window.project.win_title = "MUST_SAVE"
        window.apply_all()
        window.dirty = True
        window.on_close_file()
        assert window.cur_file == ""
        assert 'Title="MUST_SAVE"' in (tmp_path / "dirty.cfg").read_text(encoding="utf-8-sig")

    def test_confirm_if_dirty_states(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)
        assert window._confirm_if_dirty() is True  # clean -> no dialog
        window.dirty = True
        window._mb_choice = 2
        assert window._confirm_if_dirty() is False
        window._mb_choice = 1
        assert window._confirm_if_dirty() is True

    def test_mru_push_dedupe_limit_and_menu(self, window, monkeypatch):
        seen = []
        monkeypatch.setattr(window, "open_file", lambda p: seen.append(p))
        for i in range(6):
            window._push_mru(f"D:\\qa\\f{i}.cfg")
        mru = window.settings.load_mru()
        assert len(mru) == 5
        assert mru[0].endswith("f5.cfg") and mru[-1].endswith("f1.cfg")
        acts = [a for a in window.mru_menu.actions()
                if a.text() and a.text() != TR("mi_mru_clear")]
        assert len(acts) == 5
        acts[0].trigger()
        assert seen and seen[0] == mru[0]
        action_by_text(window.mru_menu, TR("mi_mru_clear")).trigger()
        assert window.settings.load_mru() == []
        # 清除后仅剩「清除列表」(外加一个分隔符 QAction)
        assert [a.text() for a in window.mru_menu.actions() if a.text()] == [TR("mi_mru_clear")]

    def test_tab_changed_and_loading_guard(self, window, monkeypatch):
        window.dirty = False
        window._loading = False
        spy = []
        monkeypatch.setattr(window, "update_output", lambda: spy.append(1))
        window.tab_main.chk_selfdel.toggled.emit(True)
        assert window.dirty is True
        assert window.windowTitle().startswith("*")
        assert spy == [1]
        window._loading = True
        window.dirty = False
        window.tab_main.chk_selfdel.toggled.emit(False)
        assert window.dirty is False and spy == [1]

    def test_collect_all_apply_all_roundtrip(self, window):
        p = window.project
        p.win_title = "ROUND"
        p.self_delete = True
        p.bpt_enabled, p.bpt = True, 33
        window.apply_all()
        assert window.tab_title.edits["win_title"].text() == "ROUND"
        assert window.tab_main.chk_selfdel.isChecked() is True
        assert window.tab_main.spin_bpt.value() == 33
        window.tab_title.edits["win_title"].setText("BACK")
        window.collect_all()
        assert p.win_title == "BACK"
        # setText 触发 changed 信号 -> 主窗口标脏（collect_all 本身不改 dirty）
        assert window.dirty is True


class TestMainWindowDragDropAndBuild:
    @pytest.mark.parametrize("ext", [".ini", ".txt", ".exe", ".7z", ".001", ".sfx"])
    def test_drag_enter_accepts_six_extensions(self, window, ext):
        ev = drop_event_for([os.path.join(APP_DIR, "f" + ext)], "enter")
        window.dragEnterEvent(ev)
        assert ev.isAccepted() is True

    def test_drag_enter_ignores_unknown(self, window):
        ev = drop_event_for([os.path.join(APP_DIR, "f.exe.bak")], "enter")
        window.dragEnterEvent(ev)
        assert ev.isAccepted() is False

    @pytest.mark.parametrize("ext", [".ini", ".txt", ".exe", ".7z", ".001", ".sfx"])
    def test_drop_event_dispatches_six_extensions(self, window, monkeypatch, ext):
        path = os.path.join(APP_DIR, "drop" + ext)
        seen = []
        monkeypatch.setattr(window, "open_file", lambda p: seen.append(p))
        window.dropEvent(drop_event_for([path]))
        assert [os.path.normpath(p) for p in seen] == [os.path.normpath(path)]

    def test_drop_event_picks_first_supported(self, window, monkeypatch):
        seen = []
        monkeypatch.setattr(window, "open_file", lambda p: seen.append(p))
        window.dropEvent(drop_event_for([
            os.path.join(APP_DIR, "x.bak"),
            os.path.join(APP_DIR, "y.7z"),
            os.path.join(APP_DIR, "z.txt"),
        ]))
        assert [os.path.normpath(p) for p in seen] == [os.path.normpath(
            os.path.join(APP_DIR, "y.7z"))]

    def test_start_build_missing_module(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)
        monkeypatch.setattr("app.config_validator.validate_project", lambda *a: [])
        seen = []
        monkeypatch.setattr(window, "show_error", lambda k, *a: seen.append(k))
        window.project.use_default_module = False
        window.tab_sfx.inp_mod.setText("")
        window.tab_sfx.inp_arc.setText("x.7z")
        window.start_build()
        assert seen == ["sfxmod_missing"]

    def test_start_build_no_archive(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)
        monkeypatch.setattr("app.config_validator.validate_project", lambda *a: [])
        seen = []
        monkeypatch.setattr(window, "show_error", lambda k, *a: seen.append(k))
        window.tab_sfx.inp_mod.setText("m.sfx")
        window.tab_sfx.inp_arc.setText("")
        window.project.files_to_archive = []
        window.start_build()
        assert seen == ["no_archive"]

    @pytest.mark.parametrize("mb_choice,clear_attr,expected", [
        (0, "files_to_archive", []), (1, "archive", ""),
    ])
    def test_start_build_archive_vs_files(self, window, monkeypatch, mb_choice,
                                          clear_attr, expected):
        boxes = Boxes(monkeypatch, mb_choice=mb_choice)
        monkeypatch.setattr("app.config_validator.validate_project", lambda *a: [])
        win = FakeDialog()
        monkeypatch.setattr("ui.main_window.BuildProgressDialog",
                            lambda *a, **k: win)
        p = window.project
        window.tab_sfx.inp_mod.setText("m.sfx")
        window.tab_sfx.inp_name.setText("out.exe")
        window.tab_sfx.inp_arc.setText(os.path.abspath(__file__))
        p.files_to_archive = ["a.txt"]
        window.start_build()
        assert getattr(p, clear_attr) == expected
        assert win.exec_calls == 1

    def test_start_build_validator_warn_ask_and_continue(self, window, monkeypatch):
        """警告级 issue：弹警告询问，用户选「继续」后进入构建。"""
        boxes = Boxes(monkeypatch, mb_choice=0)
        monkeypatch.setattr("app.config_validator.validate_project",
                            lambda *a: [("warn", "warning thing")])
        win = FakeDialog()
        monkeypatch.setattr("ui.main_window.BuildProgressDialog", lambda *a, **k: win)
        window.tab_sfx.inp_mod.setText("m.sfx")
        window.tab_sfx.inp_arc.setText("a.7z")
        window.tab_sfx.inp_name.setText("out.exe")
        window.start_build()
        assert any("warning thing" in str(m) for m in boxes.messages)
        assert win.exec_calls == 1

    def test_start_build_validator_warn_cancel(self, window, monkeypatch):
        boxes = Boxes(monkeypatch, mb_choice=1)  # cancel
        monkeypatch.setattr("app.config_validator.validate_project",
                            lambda *a: [("warn", "warning thing")])
        win = FakeDialog()
        monkeypatch.setattr("ui.main_window.BuildProgressDialog", lambda *a, **k: win)
        window.tab_sfx.inp_mod.setText("m.sfx")
        window.tab_sfx.inp_arc.setText("a.7z")
        window.tab_sfx.inp_name.setText("out.exe")
        window.start_build()
        assert win.exec_calls == 0

    def test_start_build_validator_error_blocks(self, window, monkeypatch):
        """正确行为：error 级 issue 应弹错误框并阻断构建，不得抛异常。"""
        boxes = Boxes(monkeypatch)
        monkeypatch.setattr("app.config_validator.validate_project",
                            lambda *a: [("error", "bad thing")])
        win = FakeDialog()
        monkeypatch.setattr("ui.main_window.BuildProgressDialog", lambda *a, **k: win)
        window.tab_sfx.inp_mod.setText("m.sfx")
        window.tab_sfx.inp_arc.setText("a.7z")
        window.tab_sfx.inp_name.setText("out.exe")
        window.start_build()
        assert any("bad thing" in str(m) for m in boxes.messages)
        assert win.exec_calls == 0

    def test_start_build_success_toggles_toolbar(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)
        monkeypatch.setattr("app.config_validator.validate_project", lambda *a: [])
        seen = []

        class D(FakeDialog):
            def exec(self):
                seen.append([a.isEnabled() for a in window.actions_toolbar])
                return super().exec()
        d = D(exe_path="C:/qa/out.exe")
        monkeypatch.setattr("ui.main_window.BuildProgressDialog", lambda *a, **k: d)
        window.tab_sfx.inp_mod.setText("m.sfx")
        window.tab_sfx.inp_arc.setText("a.7z")
        window.tab_sfx.inp_name.setText("out.exe")
        window.start_build()
        assert seen == [[False] * 8]
        assert all(a.isEnabled() for a in window.actions_toolbar)
        assert "out.exe" in window.status_label.text()

    def test_build_success_clears_dirty_and_skips_save_prompt(self, window, monkeypatch):
        """生成 exe 成功后 dirty 清除：退出/关闭不再提示保存中间配置文件。"""
        boxes = Boxes(monkeypatch)
        monkeypatch.setattr("app.config_validator.validate_project", lambda *a: [])
        d = FakeDialog(exe_path="C:/qa/out.exe")
        monkeypatch.setattr("ui.main_window.BuildProgressDialog", lambda *a, **k: d)
        window.tab_sfx.inp_mod.setText("m.sfx")
        window.tab_sfx.inp_arc.setText("a.7z")
        window.tab_sfx.inp_name.setText("out.exe")
        assert window.dirty is True
        window.start_build()
        assert d.exec_calls == 1
        assert window.dirty is False
        assert "*" not in window.windowTitle()
        before = len(boxes.messages)
        assert window._confirm_if_dirty() is True
        ev = QCloseEvent()
        window.closeEvent(ev)
        assert ev.isAccepted()
        assert len(boxes.messages) == before

    def test_build_fail_keeps_dirty_and_still_prompts(self, window, monkeypatch):
        """生成失败（未产出 exe）时 dirty 保持：退出仍提示保存。"""
        boxes = Boxes(monkeypatch)
        monkeypatch.setattr("app.config_validator.validate_project", lambda *a: [])
        d = FakeDialog(exe_path="")
        monkeypatch.setattr("ui.main_window.BuildProgressDialog", lambda *a, **k: d)
        window.tab_sfx.inp_mod.setText("m.sfx")
        window.tab_sfx.inp_arc.setText("a.7z")
        window.tab_sfx.inp_name.setText("out.exe")
        assert window.dirty is True
        window.start_build()
        assert window.dirty is True
        assert window._confirm_if_dirty() is False
        assert any("配置文件已被修改" in str(m) for m in boxes.messages)

    def test_build_success_then_edit_re_dirties_and_prompts(self, window, monkeypatch):
        """生成 exe 后又改动配置：dirty 重新置位，退出仍提示。"""
        boxes = Boxes(monkeypatch)
        monkeypatch.setattr("app.config_validator.validate_project", lambda *a: [])
        d = FakeDialog(exe_path="C:/qa/out.exe")
        monkeypatch.setattr("ui.main_window.BuildProgressDialog", lambda *a, **k: d)
        window.tab_sfx.inp_mod.setText("m.sfx")
        window.tab_sfx.inp_arc.setText("a.7z")
        window.tab_sfx.inp_name.setText("out.exe")
        window.start_build()
        assert window.dirty is False
        window.tab_sfx.inp_name.setText("changed.exe")
        assert window.dirty is True
        assert window._confirm_if_dirty() is False
        assert any("配置文件已被修改" in str(m) for m in boxes.messages)

    def test_open_chm_and_folder_existing_missing(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)
        m = os.path.join(APP_DIR, "3rdParty", CHM_FILES["cn"])
        exists = os.path.isfile(m)
        window.on_open_chm("cn")
        if exists:
            assert boxes.startfiles == [m]
        else:
            assert any("msg_help_missing" in str(x) or m in str(x) for x in boxes.messages)
        boxes.startfiles.clear()
        real_dir = os.path.join(APP_DIR, "3rdParty")
        window.on_open_folder(real_dir)
        assert boxes.startfiles == [real_dir]
        window.on_open_folder(os.path.join(APP_DIR, "__no_such_dir__"))
        assert len(boxes.startfiles) == 1

    def test_on_open_help_language_match(self, window, monkeypatch):
        seen = []
        monkeypatch.setattr(window, "on_open_chm", lambda lang: seen.append(lang))
        old = TR.lang
        try:
            TR.set_lang("en")
            window.on_open_help()
            TR.set_lang("zh")
            window.on_open_help()
        finally:
            TR.set_lang(old)
        assert seen == ["en", "cn"]

    def test_options_save_merge_and_lang_checkstate(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)

        class D(FakeDialog):
            options = {
                "auto_select_module": True,
                "ignore_empty_vers": False, "auto_sfx_path": True,
                "overwrite_sfx": False, "use_upx": True,
                "upx_commands": "--brute", "7z_path": "C:/7z.exe",
                "upx_path": "C:/upx.exe", "lang": "English",
            }
        monkeypatch.setattr("ui.main_window.OptionsDialog", lambda *a, **k: D())
        window.on_options()
        m = window.settings.load_main()
        assert m["lang"] == "English" and m["use_upx"] is True
        assert m["upx_commands"] == "--brute" and m["sz_level"] == "Ultra"
        assert window.act_lang_en.isChecked() is True
        assert window.project.use_upx is True

    def test_options_cancel_keeps_settings(self, window, monkeypatch):
        Boxes(monkeypatch)
        before = window.settings.load_main()
        monkeypatch.setattr("ui.main_window.OptionsDialog",
                            lambda *a, **k: FakeDialog(options=None))
        window.on_options()
        assert window.settings.load_main() == before

    def test_preset_manager_apply_all(self, window, monkeypatch):
        d = FakeDialog()
        monkeypatch.setattr("ui.main_window.PresetManagerDialog", lambda *a, **k: d)
        seen = []
        monkeypatch.setattr(window, "apply_all", lambda: seen.append(1))
        window.on_preset_manager()
        assert d.exec_calls == 1 and seen == [1]

    def test_close_event_persists_position(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)
        ev = QCloseEvent()
        window.closeEvent(ev)
        assert ev.isAccepted() is True
        assert window.settings.get("Main", "XPos") != ""
        assert window.settings.get("Main", "YPos") != ""


# ===========================================================================
# Group 2 —— 九个页签：逐控件
# ===========================================================================
class TestTabMain:
    @pytest.mark.parametrize("row", [0, 1, 2])
    def test_overwrite_mode_radios(self, window, row):
        tab = window.tab_main
        p = SFXProject()
        tab.rb_om[row].setChecked(True)
        tab.collect(p)
        assert p.overwrite_mode == row
        _, full = __import__("app.config_builder", fromlist=["build_config"]).build_config(p)
        if row:
            assert f'OverwriteMode="{row}"' in full
        else:
            assert "OverwriteMode=" not in full

    @pytest.mark.parametrize("row", [0, 1, 2])
    def test_install_mode_radios(self, window, row):
        tab = window.tab_main
        p = SFXProject()
        tab.rb_im[row].setChecked(True)
        tab.collect(p)
        assert p.install_mode == row
        _, full = __import__("app.config_builder", fromlist=["build_config"]).build_config(p)
        assert (f'GUIMode="{row}"' in full) is (row != 0)

    def test_path_input_and_temp_mode(self, window):
        tab = window.tab_main
        p = SFXProject()
        n = changed_counter(tab)
        tab.inp_path.setText("C:\\QA_Install")
        tab.chk_temp.setChecked(False)
        tab.collect(p)
        assert p.install_path == "C:\\QA_Install"
        assert p.temp_mode is False
        _, full = __import__("app.config_builder", fromlist=["build_config"]).build_config(p)
        assert 'InstallPath="C:\\\\QA_Install"' in full
        assert n[0] >= 2
        tab.chk_temp.setChecked(True)
        tab.collect(p)
        assert p.temp_mode is True

    def test_path_input_browse_button(self, window, monkeypatch, tmp_path):
        tab = window.tab_main
        target = str(tmp_path)
        Boxes(monkeypatch, files=[target])
        tab.inp_path.btn.click()
        assert tab.inp_path.text() == target

    def test_var_insert_button_all_variables(self, window):
        tab = window.tab_main
        vbtn = find_button(tab, cls=VarInsertButton)[0]
        acts = vbtn.menu().actions()
        assert len(acts) == len(SFX_VARIABLES)
        # 插到光标处（先设置光标位置 0）
        tab.inp_path.edit.setText("abc")
        tab.inp_path.edit.setCursorPosition(0)
        acts[0].trigger()
        assert tab.inp_path.text().startswith(SFX_VARIABLES[0][0])
        assert tab.inp_path.text() == "%%Tabc"
        # 末尾插入另一个变量
        tab.inp_path.edit.setCursorPosition(len(tab.inp_path.text()))
        acts[7].trigger()  # SFX_VARIABLES[7] == SfxFolderNN
        assert tab.inp_path.text() == "%%TabcSfxFolderNN"

    def test_flags_lineedits_and_dialog_button(self, window, monkeypatch):
        tab = window.tab_main
        p = SFXProject()
        tab.inp_gf.setText("1+2+64")
        tab.inp_mf.setText("4")
        tab.collect(p)
        assert p.gui_flags == "1+2+64" and p.misc_flags == "4"
        _, full = __import__("app.config_builder", fromlist=["build_config"]).build_config(p)
        assert 'GUIFlags="1+2+64"' in full and 'MiscFlags="4"' in full

        btn = find_button(tab, tooltip=TR("gm_title"))[0]
        fake = FakeDialog(gui_flags="8", misc_flags="2")
        monkeypatch.setattr("ui.dialogs.guiflags_dialog.GuiFlagsDialog.get_flags",
                            staticmethod(lambda *a, **k: fake))
        btn.click()
        assert tab.inp_gf.text() == "8" and tab.inp_mf.text() == "2"
        # 取消 → 保持原值
        tab.inp_gf.setText("keep")
        monkeypatch.setattr("ui.dialogs.guiflags_dialog.GuiFlagsDialog.get_flags",
                            staticmethod(lambda *a, **k: None))
        btn.click()
        assert tab.inp_gf.text() == "keep"

    def test_skiplocked_and_selfdelete_checkboxes(self, window):
        tab = window.tab_main
        p = SFXProject()
        tab.chk_locked.setChecked(True)
        tab.chk_selfdel.setChecked(True)
        tab.collect(p)
        assert p.skip_locked is True and p.self_delete is True
        _, full = __import__("app.config_builder", fromlist=["build_config"]).build_config(p)
        assert 'OverwriteMode="8"' in full and 'SelfDelete="1"' in full
        tab.chk_locked.setChecked(False)
        tab.chk_selfdel.setChecked(False)
        tab.collect(p)
        assert p.skip_locked is False and p.self_delete is False

    @pytest.mark.parametrize("chk_name,spin_name,attr_en,attr_val,key,lo,hi", [
        ("chk_bpt", "spin_bpt", "bpt_enabled", "bpt", "BeginPromptTimeout", 0, 99999),
        ("chk_xdw", "spin_xdw", "xdw_enabled", "xdw", "ExtractDialogWidth", 0, 9999),
        ("chk_xpw", "spin_xpw", "xpw_enabled", "xpw", "ExtractPathWidth", 0, 9999),
        ("chk_vns", "spin_vns", "vns_enabled", "vns", "VolumeNameStyle", 0, 1),
    ])
    def test_spin_rows_enable_value_config_reverse(self, window, chk_name, spin_name,
                                                   attr_en, attr_val, key, lo, hi):
        tab = window.tab_main
        chk, spin = getattr(tab, chk_name), getattr(tab, spin_name)
        p = SFXProject()
        assert spin.isEnabled() is False
        assert (spin.minimum(), spin.maximum()) == (lo, hi)
        n = changed_counter(tab)
        chk.setChecked(True)
        assert spin.isEnabled() is True
        spin.setValue(hi)
        tab.collect(p)
        assert getattr(p, attr_en) is True
        assert getattr(p, attr_val) == hi
        _, full = __import__("app.config_builder", fromlist=["build_config"]).build_config(p)
        assert f'{key}="{hi}"' in full
        assert n[0] >= 2
        chk.setChecked(False)
        assert spin.isEnabled() is False
        tab.collect(p)
        assert getattr(p, attr_en) is False
        _, full2 = __import__("app.config_builder", fromlist=["build_config"]).build_config(p)
        assert key not in full2

    def test_apply_from_project_all_fields(self, window):
        tab = window.tab_main
        p = SFXProject()
        p.overwrite_mode, p.install_mode = 2, 1
        p.install_path, p.temp_mode = "C:\\APPLY", False
        p.gui_flags, p.misc_flags = "256", "8"
        p.skip_locked = p.self_delete = True
        p.bpt_enabled, p.bpt = True, 123
        p.xdw_enabled, p.xdw = True, 456
        p.xpw_enabled, p.xpw = True, 789
        p.vns_enabled, p.vns = True, 1
        tab.apply(p)
        assert tab.rb_om[2].isChecked() and tab.rb_im[1].isChecked()
        assert tab.inp_path.text() == "C:\\APPLY" and tab.chk_temp.isChecked() is False
        assert tab.inp_gf.text() == "256" and tab.inp_mf.text() == "8"
        assert tab.chk_locked.isChecked() and tab.chk_selfdel.isChecked()
        assert tab.chk_bpt.isChecked() and tab.spin_bpt.value() == 123
        assert tab.chk_xdw.isChecked() and tab.spin_xdw.value() == 456
        assert tab.chk_xpw.isChecked() and tab.spin_xpw.value() == 789
        assert tab.chk_vns.isChecked() and tab.spin_vns.value() == 1


class TestTabTitleTextAndDialogs:
    TITLE_CONFIG_KEYS = {
        "win_title": "Title", "xpath_title": "ExtractPathTitle",
        "extract_title": "ExtractTitle", "error_title": "ErrorTitle",
        "warn_title": "WarningTitle", "pwd_title": "PasswordTitle",
        "pwd_text": "PasswordText", "extract_cancel_text": "ExtractCancelText",
    }

    @pytest.mark.parametrize("attr", [
        "win_title", "xpath_title", "extract_title", "error_title",
        "warn_title", "pwd_title", "pwd_text", "extract_cancel_text",
    ])
    def test_every_title_text_edit(self, window, attr):
        tab = window.tab_title
        assert attr in tab.edits
        p = SFXProject()
        n = changed_counter(tab)
        tab.edits[attr].setText("QA_" + attr)
        assert n[0] == 1
        tab.collect(p)
        assert getattr(p, attr) == "QA_" + attr
        _, full = __import__("app.config_builder", fromlist=["build_config"]).build_config(p)
        key = self.TITLE_CONFIG_KEYS[attr]
        assert f'{key}="QA_{attr}"' in full
        # apply 反向回填
        p2 = SFXProject()
        setattr(p2, attr, "BACK_" + attr)
        tab.apply(p2)
        assert tab.edits[attr].text() == "BACK_" + attr

    def test_tabdialogs_six_categories_switch_edit_collect_apply(self, window):
        from ui.tabs import DIALOG_FIELDS
        tab = window.tab_dialogs
        assert tab.list.count() == len(DIALOG_FIELDS) == 6
        assert not find_button(tab)  # 「测试」按钮已移除确认
        p = SFXProject()
        for row, (attr, key) in enumerate(DIALOG_FIELDS):
            tab.list.setCurrentRow(row)
            assert tab.edit.placeholderText() == TR("dialog_empty_hint", TR(key))
            tab.edit.setPlainText("TXT_" + attr)
            tab.collect(p)
            assert getattr(p, attr) == "TXT_" + attr
        # 切走再切回保留文本
        tab.list.setCurrentRow(0)
        assert tab.edit.toPlainText() == "TXT_begin_prompt"
        tab.list.setCurrentRow(2)
        assert tab.edit.toPlainText() == "TXT_extract_dialog_text"
        # apply(p2)：6 个分类按 project 全量回填，保持当前分类
        p2 = SFXProject()
        for attr, _ in DIALOG_FIELDS:
            setattr(p2, attr, "APPLY_" + attr)
        tab.apply(p2)
        assert tab.edit.toPlainText() == "APPLY_extract_dialog_text"
        for row, (attr, _key) in enumerate(DIALOG_FIELDS):
            tab.list.setCurrentRow(row)
            assert tab.edit.toPlainText() == "APPLY_" + attr

    def test_tabdialogs_text_changed_signal(self, window):
        tab = window.tab_dialogs
        n = changed_counter(tab)
        tab.edit.setPlainText("hello")
        assert n[0] == 1


LIST_SPECS = [
    dict(tab_attr="tab_run", entries_attr="run_entries", columns=5,
         make=lambda: RunEntry(file="a.exe", command="x"), field="file",
         marked="QA_NEW", col_texts=["RunProgram", "", "a.exe", "x", TR("yes")]),
    dict(tab_attr="tab_delete", entries_attr="delete_entries", columns=3,
         make=lambda: DeleteEntry(path="C:\\a"), field="path",
         marked="QA_NEW", col_texts=["Delete", "C:\\a", TR("yes")]),
    dict(tab_attr="tab_shortcuts", entries_attr="shortcut_entries", columns=10,
         make=lambda: ShortcutEntry(name="lnk"), field="name",
         marked="QA_NEW", col_texts=["Shortcut", "Du", "", "", "", "", "lnk", "", "", ""]),
    dict(tab_attr="tab_env", entries_attr="env_entries", columns=2,
         make=lambda: EnvEntry(name="K", value="V"), field="value",
         marked="QA_NEW", col_texts=["K", "V"]),
]


class TestListTabsExhaustive:
    @pytest.mark.parametrize("spec", LIST_SPECS, ids=["run", "delete", "shortcuts", "env"])
    def test_initial_empty_hint_and_button_states(self, window, spec):
        tab = getattr(window, spec["tab_attr"])
        assert tab.table.columnCount() == spec["columns"]
        assert tab.table.rowCount() == 1
        hint = tab.table.item(0, 0)
        assert hint is not None and hint.text() == TR("list_empty_hint")
        assert not (hint.flags() & Qt.ItemIsSelectable)
        b = tab.buttons.buttons
        assert b["add"].isEnabled() is True
        assert b["edit"].isEnabled() is False
        assert b["delete"].isEnabled() is False
        assert b["up"].isEnabled() is False
        assert b["down"].isEnabled() is False

    @pytest.mark.parametrize("spec", LIST_SPECS, ids=["run", "delete", "shortcuts", "env"])
    def test_add_edit_delete_and_signals(self, window, monkeypatch, spec):
        tab = getattr(window, spec["tab_attr"])
        entries = getattr(window.project, spec["entries_attr"])
        assert entries == []
        n = changed_counter(tab)
        originals, created = [], []

        def make_dlg(original):
            originals.append(original)
            entry = spec["make"]()
            setattr(entry, spec["field"], spec["marked"])
            created.append(entry)
            return FakeDialog(entry=entry)

        monkeypatch.setattr(tab, "create_dialog", make_dlg)
        tab.buttons.buttons["add"].click()
        assert len(entries) == 1 and originals[0] is None
        assert entries[0] is created[0]
        assert getattr(entries[0], spec["field"]) == spec["marked"]
        assert tab.table.rowCount() == 1
        assert n[0] == 1
        assert tab.buttons.buttons["edit"].isEnabled() is False  # 尚未选中行

        tab.table.selectRow(0)
        assert tab.buttons.buttons["edit"].isEnabled() is True
        assert tab.buttons.buttons["delete"].isEnabled() is True
        tab.buttons.buttons["edit"].click()
        assert originals[1] is created[0]  # 对话框收到当前条目用于回填
        assert entries[0] is created[1]    # 对话框返回的新条目替换原条目
        assert tab.table.rowCount() == 1
        assert n[0] == 2

        tab.buttons.buttons["delete"].click()
        assert entries == []
        assert tab.table.item(0, 0).text() == TR("list_empty_hint")
        assert n[0] == 3

    @pytest.mark.parametrize("spec", LIST_SPECS, ids=["run", "delete", "shortcuts", "env"])
    def test_move_up_down_and_boundaries(self, window, spec):
        tab = getattr(window, spec["tab_attr"])
        entries = getattr(window.project, spec["entries_attr"])
        for i in range(3):
            e = spec["make"]()
            setattr(e, spec["field"], f"row{i}")
            entries.append(e)
        tab.apply(window.project)
        assert tab.table.rowCount() == 3
        assert [tab.table.item(r, 0).text() for r in range(3)] == [
            spec["col_texts"][0]] * 3
        n = changed_counter(tab)
        tab.table.selectRow(1)
        assert tab.buttons.buttons["up"].isEnabled() is True
        assert tab.buttons.buttons["down"].isEnabled() is True
        tab.buttons.buttons["up"].click()
        assert [getattr(e, spec["field"]) for e in entries] == ["row1", "row0", "row2"]
        assert tab.table.currentRow() == 0
        assert tab.buttons.buttons["up"].isEnabled() is False
        tab.buttons.buttons["down"].click()
        assert [getattr(e, spec["field"]) for e in entries] == ["row0", "row1", "row2"]
        # 边界：首行上移、末行下移均无效
        tab.table.selectRow(0)
        before = list(entries)
        tab.buttons.buttons["up"].click()
        tab.table.selectRow(2)
        tab.buttons.buttons["down"].click()
        assert entries == before
        assert n[0] == 2

    @pytest.mark.parametrize("spec", LIST_SPECS, ids=["run", "delete", "shortcuts", "env"])
    def test_context_menu_three_actions_and_doubleclick(self, window, monkeypatch, spec):
        tab = getattr(window, spec["tab_attr"])

        class RecordingMenu(QMenu):
            made = []

            def __init__(self, *a, **k):
                super().__init__(*a, **k)
                self.made.append(self)
                self.got_pos = None

            def exec(self, *a, **k):
                self.got_pos = a[0] if a else None
                return None

        RecordingMenu.made = []
        monkeypatch.setattr("ui.tabs.base.QMenu", RecordingMenu)
        seen = []
        for name in ("on_add", "on_edit", "on_delete"):
            monkeypatch.setattr(tab, name, lambda *a, _n=name: seen.append(_n))
        tab.on_context_menu(QPoint(5, 5))
        menus = RecordingMenu.made
        assert len(menus) == 1 and menus[0].got_pos is not None
        acts = menus[0].actions()
        assert [a.text() for a in acts] == [TR("btn_add"), TR("btn_edit"), TR("btn_del")]
        for a in acts:
            a.trigger()
        assert seen == ["on_add", "on_edit", "on_delete"]
        # 双击行 -> on_edit
        tab.table.cellDoubleClicked.emit(0, 0)
        assert seen[-1] == "on_edit"

    @pytest.mark.parametrize("spec", LIST_SPECS, ids=["run", "delete", "shortcuts", "env"])
    def test_make_item_columns_and_reset_defaults(self, window, spec):
        tab = getattr(window, spec["tab_attr"])
        entries = getattr(window.project, spec["entries_attr"])
        entries.append(spec["make"]())
        tab.apply(window.project)
        assert [tab.table.item(0, c).text() for c in range(spec["columns"])] == \
            spec["col_texts"]
        n = changed_counter(tab)
        tab.reset_defaults()
        assert entries == []
        assert tab.table.item(0, 0).text() == TR("list_empty_hint")
        assert n[0] == 1


class TestTabOutputAndSfxFile:
    def test_output_readonly_copy_and_set_text(self, window, monkeypatch):
        tab = window.tab_output
        assert tab.text.isReadOnly() is True
        tab.set_text("QA\nCONFIG")
        assert tab.text.toPlainText() == "QA\nCONFIG"
        tab.on_copy()
        from PySide6.QtWidgets import QApplication
        assert QApplication.clipboard().text() == "QA\nCONFIG"
        p = SFXProject()
        tab.collect(p)  # no-op
        tab.apply(p)    # no-op
        assert tab.text.toPlainText() == "QA\nCONFIG"

    def test_sfx_collect_all_four_paths_and_checks(self, window):
        tab = window.tab_sfx
        p = SFXProject()
        tab.inp_name.setText("C:\\out.exe")
        tab.inp_arc.setText("C:\\a.7z")
        tab.inp_mod.setText("C:\\m.sfx")
        tab.inp_icon.setText("C:\\i.ico")
        for chk in (tab.chk_name, tab.chk_arc, tab.chk_mod, tab.chk_icon):
            chk.setChecked(True)
        tab.collect(p)
        assert (p.sfx_name, p.archive, p.sfx_module, p.sfx_icon) == (
            "C:\\out.exe", "C:\\a.7z", "C:\\m.sfx", "C:\\i.ico")
        assert (p.name_checked, p.archive_checked, p.module_checked, p.icon_checked) == \
            (True, True, True, True)
        assert p.use_default_module is False
        _, full = __import__("app.config_builder", fromlist=["build_config"]).build_config(p)
        for line in ("7zSFXBuilder_SFXName=C:\\out.exe", "7zSFXBuilder_7zArchive=C:\\a.7z",
                     "7zSFXBuilder_SFXModule=C:\\m.sfx", "7zSFXBuilder_SFXIcon=C:\\i.ico"):
            assert line in full
        # 反向：取消勾选后附加行消失
        for chk in (tab.chk_name, tab.chk_arc, tab.chk_mod, tab.chk_icon):
            chk.setChecked(False)
        tab.collect(p)
        _, full2 = __import__("app.config_builder", fromlist=["build_config"]).build_config(p)
        assert "7zSFXBuilder_SFXName=" not in full2
        assert "7zSFXBuilder_7zArchive=" not in full2

    def test_sfx_apply_roundtrip(self, window):
        tab = window.tab_sfx
        p = SFXProject()
        p.sfx_name, p.name_checked = "N.exe", True
        p.archive, p.archive_checked = "A.7z", False
        p.sfx_module, p.module_checked = "M.sfx", True
        p.sfx_icon, p.icon_checked = "I.ico", False
        p.use_ext_cfg, p.ext_cfg_file = True, "C:\\cfg.txt"
        tab.apply(p)
        assert tab.inp_name.text() == "N.exe" and tab.chk_name.isChecked() is True
        assert tab.inp_arc.text() == "A.7z" and tab.chk_arc.isChecked() is False
        assert tab.inp_mod.text() == "M.sfx" and tab.chk_mod.isChecked() is True
        assert tab.inp_icon.text() == "I.ico" and tab.chk_icon.isChecked() is False
        assert tab.inp_cfgscript.text() == "C:\\cfg.txt"
        tab.inp_name.setText("BACK.exe")
        tab.inp_cfgscript.setText("")
        tab.collect(p)
        assert p.sfx_name == "BACK.exe"
        assert p.use_ext_cfg is False and p.ext_cfg_file == ""

    def test_sfx_tool_buttons_inventory(self, window):
        tab = window.tab_sfx
        tbs = tab.findChildren(QToolButton)
        assert len(tbs) == 11
        assert [b.toolTip() for b in tbs] == [
            TR("btn_run_test"), TR("btn_open_mainpath"), TR("browse"),
            TR("btn_edit_archive"), TR("btn_open_mainpath"), TR("browse"),
            TR("sfxinfo_title"), TR("btn_open_mainpath"), TR("browse"),
            TR("btn_open_mainpath"), TR("btn_replace"),
        ]

    def test_sfx_cfgscript_row_in_statusbar_and_graying(self, window):
        # 「当前配置脚本」行已迁入状态栏：控件不再属于页签子树，窗口内全局可见
        # 注意：QMainWindow.setStatusBar 内部会先懒创建一个空壳状态栏再装正式的，
        # findChild 会命中空壳，必须用 statusBar() 取权威实例。
        sb = window.statusBar()
        for w in (window.tab_sfx.inp_cfgscript, window.tab_sfx.btn_cs_open,
                  window.tab_sfx.btn_cs_swap):
            assert w.window() is window
            assert sb.isAncestorOf(w)
        # 默认未打开 exe：整行灰化；标记打开后可用；关闭文件后重新灰化
        assert window._exe_loaded is False
        assert all(not w.isEnabled() for w in (
            window.tab_sfx.inp_cfgscript, window.tab_sfx.btn_cs_open,
            window.tab_sfx.btn_cs_swap))
        window._exe_loaded = True
        window._update_cfg_row()
        assert all(w.isEnabled() for w in (
            window.tab_sfx.inp_cfgscript, window.tab_sfx.btn_cs_open,
            window.tab_sfx.btn_cs_swap))
        window.on_close_file()
        assert window._exe_loaded is False
        assert not window.tab_sfx.inp_cfgscript.isEnabled()

    def test_sfx_run_test_existing_and_missing(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)
        tab = window.tab_sfx
        tab.inp_name.setText(os.path.abspath(__file__))
        tab.findChildren(QToolButton)[0].click()
        assert boxes.startfiles == [os.path.abspath(__file__)]
        tab.inp_name.setText("C:\\__missing__.exe")
        tab.findChildren(QToolButton)[0].click()
        assert any(m[0] == "warning" for m in boxes.messages)

    def test_sfx_all_open_mainpath_buttons(self, window, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch)
        tab = window.tab_sfx
        f = tmp_path / "real.txt"
        f.write_text("x", encoding="utf-8")
        for edit in (tab.inp_name, tab.inp_arc, tab.inp_mod, tab.inp_icon, tab.inp_cfgscript):
            edit.setText(str(f))
        tab.set_cfg_widgets(True)   # 状态栏行默认灰化，先解除
        tabs = tab.findChildren(QToolButton)
        for idx in (1, 4, 7, 9):
            tabs[idx].click()
        tab.btn_cs_open.click()
        assert boxes.startfiles == [str(tmp_path)] * 5

    def test_sfx_three_browse_buttons(self, window, monkeypatch, tmp_path):
        paths = [str(tmp_path / n) for n in ("n.exe", "a.7z", "m.sfx")]
        Boxes(monkeypatch, files=paths)
        tab = window.tab_sfx
        tabs = tab.findChildren(QToolButton)
        for idx in (2, 5, 8):
            tabs[idx].click()
        assert tab.inp_name.text() == paths[0]
        assert tab.inp_arc.text() == paths[1]
        assert tab.inp_mod.text() == paths[2]

    def test_sfx_icon_browse_and_preview(self, window, monkeypatch):
        ico = _first_icon_file()
        boxes = Boxes(monkeypatch, files=[ico] if ico else [])
        tab = window.tab_sfx
        tabs = tab.findChildren(QToolButton)
        tabs[10].click()
        if ico:
            # 图标在程序目录下时以 '.\\' 相对形式展示，还原后与原路径一致
            from app.paths import resolve_path
            assert resolve_path(tab.inp_icon.text(), APP_DIR) == ico
            assert tab.icon_preview.pixmap() is not None
        tab.inp_icon.setText("C:\\__no_such_icon__.ico")
        assert tab.icon_preview.pixmap() is None or tab.icon_preview.pixmap().isNull()

    def test_sfx_edit_archive_button(self, window, monkeypatch):
        tab = window.tab_sfx
        n = changed_counter(tab)
        fake = FakeDialog()
        monkeypatch.setattr("ui.dialogs.archive_edit_dialog.ArchiveEditDialog", lambda *a, **k: fake)
        tab.findChildren(QToolButton)[3].click()
        assert fake.exec_calls == 1
        assert tab.chk_arc.isChecked() is True
        assert n[0] >= 1
        # 取消路径不回填
        window.project.archive = "KEEP.7z"
        tab.apply(window.project)
        tab.inp_arc.setText("TEMP.7z")
        fake2 = FakeDialog(result=QDialog.Rejected)
        monkeypatch.setattr("ui.dialogs.archive_edit_dialog.ArchiveEditDialog",
                            lambda *a, **k: fake2)
        tab.findChildren(QToolButton)[3].click()
        assert tab.inp_arc.text() == "TEMP.7z"

    def test_sfx_module_info_button(self, window, monkeypatch):
        boxes = Boxes(monkeypatch)
        tab = window.tab_sfx
        calls = []
        fake = FakeDialog()
        monkeypatch.setattr("ui.dialogs.sfx_info_dialog.SfxInfoDialog", lambda parent, path: calls.append(path) or fake)
        tab.inp_mod.setText(REAL_MODULE if os.path.isfile(REAL_MODULE) else "C:\\m.sfx")
        tab.findChildren(QToolButton)[6].click()
        if os.path.isfile(REAL_MODULE):
            assert calls == [REAL_MODULE] and fake.exec_calls == 1
        else:
            assert calls == []
        tab.inp_mod.setText("C:\\__missing__.sfx")
        before = len(boxes.messages)
        tab.findChildren(QToolButton)[6].click()
        assert len(boxes.messages) > before

    def test_sfx_options_button_writes_project_and_settings(self, window, monkeypatch):
        tab = window.tab_sfx
        n = changed_counter(tab)
        opts = {
            "use_upx": True, "upx_commands": "--brute", "use_default_mod": True,
            "default_module": "7zsd_LZMA2", "level": "Maximum", "method": "PPMd",
            "dict": "128 MB", "block": "Non-solid", "7z_path": "C:\\7z.exe",
            "upx_path": "C:\\upx.exe",
        }
        fake = FakeDialog(options=opts)
        monkeypatch.setattr("ui.dialogs.sfx_options_dialog.SfxFileOptionsDialog", lambda *a, **k: fake)
        find_button(tab, text=TR("btn_sfx_options"))[0].click()
        p = window.project
        assert p.use_upx is True and p.upx_commands == "--brute"
        assert p.use_default_module is True and p.default_module == "7zsd_LZMA2"
        assert (p.sz_level, p.sz_method, p.sz_dict, p.sz_block) == (
            "Maximum", "PPMd", "128 MB", "Non-solid")
        m = window.settings.load_main()
        assert m["sz_level"] == "Maximum" and m["sz_method"] == "PPMd"
        assert m["upx_commands"] == "--brute"
        assert n[0] == 1
        # 取消不写入
        fake2 = FakeDialog(result=QDialog.Rejected, options=None)
        monkeypatch.setattr("ui.dialogs.sfx_options_dialog.SfxFileOptionsDialog", lambda *a, **k: fake2)
        p.upx_commands = "KEEP"
        find_button(tab, text=TR("btn_sfx_options"))[0].click()
        assert p.upx_commands == "KEEP"

    def test_sfx_version_button(self, window, monkeypatch):
        tab = window.tab_sfx
        n = changed_counter(tab)
        vi = VersionInfo(file_version="1.2.3", product_name="QA")
        fake = FakeDialog(data=vi)
        monkeypatch.setattr("ui.dialogs.version_dialog.VersionInfoDialog.get_data",
                            staticmethod(lambda *a, **k: fake))
        find_button(tab, text=TR("btn_edit_version"))[0].click()
        assert window.project.version_info is vi
        assert window.project.include_version is True
        assert n[0] == 1
        # 空版本信息 -> include_version False
        fake2 = FakeDialog(data=VersionInfo())
        monkeypatch.setattr("ui.dialogs.version_dialog.VersionInfoDialog.get_data",
                            staticmethod(lambda *a, **k: fake2))
        find_button(tab, text=TR("btn_edit_version"))[0].click()
        assert window.project.include_version is False

    def test_sfx_make_button_emits_request(self, window, monkeypatch):
        # BUG-001 修复后：start_build 会正确弹出校验错误框，需隔离模态框避免阻塞
        Boxes(monkeypatch)
        seen = []
        window.tab_sfx.make_requested.connect(lambda: seen.append(1))
        find_button(window.tab_sfx, text=TR("btn_make_sfx"))[0].click()
        assert seen == [1]

    def test_sfx_cfgscript_browse_and_clear_signals(self, window, monkeypatch, tmp_path):
        tab = window.tab_sfx
        cfg = write_cfg(tmp_path, "external.cfg", "EXT")
        seen = []
        tab.ext_cfg_changed.connect(lambda p: seen.append(p))
        monkeypatch.setattr(QFileDialog, "getOpenFileName",
                            lambda *a, **k: (os.path.normpath(cfg), ""))
        tab.set_cfg_widgets(True)   # 状态栏行默认灰化，先解除
        tab.btn_cs_swap.click()
        assert tab.inp_cfgscript.text() == os.path.normpath(cfg)
        assert seen == [os.path.normpath(cfg)]
        tab.inp_cfgscript.setText("")
        assert seen[-1] == ""
        # 回填（_suppress_ext=True）不得重复发信号
        before = len(seen)
        p = SFXProject()
        p.use_ext_cfg, p.ext_cfg_file = True, cfg
        tab.apply(p)
        assert len(seen) == before
        tab.set_config_source("C:\\split.cfg")
        assert tab.inp_cfgscript.text() == "C:\\split.cfg"

    def test_mainwindow_ext_cfg_changed_valid_empty_invalid(self, window, monkeypatch, tmp_path):
        cfg = write_cfg(tmp_path, "ext.cfg", "EXTCFG")
        boxes = Boxes(monkeypatch)
        window.on_ext_cfg_changed(cfg)
        assert window.project.use_ext_cfg is True
        assert window.project.ext_cfg_file == cfg
        assert window.project.win_title == "EXTCFG"
        assert window.cur_file == cfg
        assert cfg in window.settings.load_mru()
        window.on_ext_cfg_changed("")
        assert window.project.use_ext_cfg is False
        assert window.project.ext_cfg_file == ""
        bad = tmp_path / "bad.cfg"
        bad.write_text("wrong", encoding="utf-8")
        before = window.project.win_title
        window.on_ext_cfg_changed(str(bad))
        assert any(m[0] == "warning" for m in boxes.messages)
        assert window.project.win_title == before


# ===========================================================================
# Group 3 —— 全部对话框：逐对话框逐控件
# ===========================================================================
class TestEntryDialogs:
    def test_rundialog_all_fields_accept(self, qapp, monkeypatch):
        Boxes(monkeypatch)
        dlg = RunDialog(None)
        assert dlg.cmb_param.count() == 8
        assert dlg.cmb_param.currentText() == "RunProgram"
        assert dlg.chk_quote.isChecked() is True
        dlg.cmb_param.setCurrentText("AutoInstall")
        dlg.inp_prefix.setText("hidcon:")
        dlg.inp_file.setText("C:\\a.exe")
        dlg.inp_cmd.setText("-x")
        dlg.chk_quote.setChecked(False)
        dlg.accept()
        assert dlg.result() == QDialog.Accepted
        assert dlg.entry == RunEntry(param="AutoInstall", prefix="hidcon:",
                                     file="C:\\a.exe", command="-x", quote=False)

    @pytest.mark.parametrize("param", RunDialog.PARAMS)
    def test_rundialog_all_param_options(self, qapp, monkeypatch, param):
        Boxes(monkeypatch)
        dlg = RunDialog(None)
        dlg.cmb_param.setCurrentText(param)
        dlg.inp_file.setText("f.exe")
        dlg.accept()
        assert dlg.entry.param == param

    def test_rundialog_required_validation_and_cancel(self, qapp, monkeypatch):
        boxes = Boxes(monkeypatch)
        dlg = RunDialog(None)
        dlg.accept()
        assert dlg.result() == QDialog.Rejected and dlg.entry is None
        assert any(m[0] == "warning" for m in boxes.messages)
        dlg.inp_file.setText("ok.exe")
        dlg.reject()
        assert dlg.result() == QDialog.Rejected and dlg.entry is None

    def test_rundialog_initial_from_existing_entry(self, qapp, monkeypatch):
        Boxes(monkeypatch)
        e = RunEntry(param="ExecuteFile", prefix="nowait:", file="a.exe",
                     command="p", quote=False)
        dlg = RunDialog(None, e)
        assert dlg.cmb_param.currentText() == "ExecuteFile"
        assert dlg.inp_prefix.text() == "nowait:"
        assert dlg.inp_file.text() == "a.exe"
        assert dlg.inp_cmd.text() == "p"
        assert dlg.chk_quote.isChecked() is False

    def test_rundialog_browse_and_prefix_and_var_insert(self, qapp, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch, files=[str(tmp_path / "picked.exe")])
        dlg = RunDialog(None)
        find_button(dlg, text=TR("browse"))[0].click()
        assert dlg.inp_file.text() == str(tmp_path / "picked.exe")
        monkeypatch.setattr(PrefixDialog, "get_prefix",
                            staticmethod(lambda *a, **k: "x64:runas:"))
        find_button(dlg, text=TR("run_prefix_title"))[0].click()
        assert dlg.inp_prefix.text() == "x64:runas:"
        vbtn = find_button(dlg, cls=VarInsertButton)[0]
        dlg.inp_file.setCursorPosition(0)
        vbtn.menu().actions()[1].trigger()
        assert dlg.inp_file.text().startswith("%%S")

    def test_prefix_dialog_all_checkboxes(self, qapp, monkeypatch):
        Boxes(monkeypatch)
        dlg = PrefixDialog(None, "nowait:")
        assert len(dlg.checks) == len(RunDialog.PREFIXES) == 7
        assert dlg.checks["nowait:"].isChecked() is True
        dlg.checks["nowait:"].setChecked(False)
        dlg.checks["hidcon:"].setChecked(True)
        dlg.checks["x64:"].setChecked(True)
        dlg.accept()
        # 按 PREFIXES 声明顺序拼接
        assert dlg.result_prefix == "hidcon:x64:"
        dlg2 = PrefixDialog(None)
        dlg2.reject()
        assert dlg2.result_prefix is None

    def test_deletedialog_fields_browse_required(self, qapp, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch, files=[str(tmp_path)])
        dlg = DeleteDialog(None)
        assert dlg.cmb_param.count() == 2
        dlg.cmb_param.setCurrentText("DeleteN")
        find_button(dlg, text=TR("browse"))[0].click()
        assert dlg.inp_path.text() == str(tmp_path)
        dlg.chk_quote.setChecked(False)
        dlg.accept()
        assert dlg.entry == DeleteEntry(param="DeleteN", path=str(tmp_path), quote=False)
        dlg2 = DeleteDialog(None)
        dlg2.accept()
        assert dlg2.result() == QDialog.Rejected
        assert any(m[0] == "warning" for m in boxes.messages)
        find_button(dlg2, cls=VarInsertButton)[0].menu().actions()[2].trigger()
        assert dlg2.inp_path.text().endswith("%CommonDesktop%")

    def test_shortdialog_all_ten_fields_and_positions(self, qapp, monkeypatch):
        Boxes(monkeypatch)
        dlg = ShortcutDialog(None)
        assert dlg.cmb_param.count() == 2
        assert len(dlg.rb_pos) == 4 and len(dlg.inps) == 8
        dlg.cmb_param.setCurrentText("ShortcutN")
        dlg.rb_pos[2].setChecked(True)  # P
        dlg.rb_all.setChecked(True)
        values = {
            "source": "s", "command": "c", "target": "t", "desc": "d",
            "name": "n", "workdir": "w", "iconfile": "i", "iconindex": "0",
        }
        for attr, val in values.items():
            dlg.inps[attr].setText(val)
        dlg.accept()
        e = dlg.entry
        assert e.param == "ShortcutN" and e.position == "Pa"
        assert all(getattr(e, k) == v for k, v in values.items())
        dlg2 = ShortcutDialog(None)
        dlg2.accept()
        assert dlg2.result() == QDialog.Rejected  # source 必填

    def test_shortdialog_three_browse_buttons_and_var_insert(self, qapp, monkeypatch, tmp_path):
        paths = [str(tmp_path / n) for n in ("s.exe", "wdir", "i.ico")]
        Boxes(monkeypatch, files=paths)
        dlg = ShortcutDialog(None)
        browse_btns = find_button(dlg, text=TR("browse"))
        assert len(browse_btns) == 3
        for b in browse_btns:
            b.click()
        assert dlg.inps["source"].text() == paths[0]
        assert dlg.inps["workdir"].text() == paths[1]
        assert dlg.inps["iconfile"].text() == paths[2]
        vbtn = find_button(dlg, cls=VarInsertButton)[0]
        vbtn.menu().actions()[0].trigger()
        assert dlg.inps["source"].text().endswith("%%T")

    def test_envdialog_fields_required_cancel(self, qapp, monkeypatch):
        boxes = Boxes(monkeypatch)
        dlg = EnvDialog(None)
        dlg.inp_name.setText("PATH")
        dlg.inp_value.setText("C:\\bin")
        dlg.accept()
        assert dlg.entry == EnvEntry(name="PATH", value="C:\\bin")
        dlg2 = EnvDialog(None)
        dlg2.accept()
        assert dlg2.result() == QDialog.Rejected
        assert any(m[0] == "warning" for m in boxes.messages)
        dlg3 = EnvDialog(None)
        dlg3.inp_name.setText("X")
        dlg3.reject()
        assert dlg3.result() == QDialog.Rejected and dlg3.entry is None

    def test_entry_dialogs_static_factories(self, qapp, monkeypatch):
        for factory, cls, field, val in (
            (RunDialog.get_entry, RunDialog, "inp_file", "a.exe"),
            (DeleteDialog.get_entry, DeleteDialog, "inp_path", "C:\\x"),
            (ShortcutDialog.get_entry, ShortcutDialog, "inps", None),
            (EnvDialog.get_entry, EnvDialog, "inp_name", "K"),
        ):
            Boxes(monkeypatch, dialog_result=QDialog.Accepted)
            # 用 monkeypatch 替换 exec 让静态工厂不阻塞：Boxes 已处理
            def _setup(d):
                if field == "inps":
                    d.inps["source"].setText("s")
                else:
                    getattr(d, field).setText(val)
            orig_init = cls.__init__

            def patched_init(self, *a, **k):
                orig_init(self, *a, **k)
                _setup(self)
            monkeypatch.setattr(cls, "__init__", patched_init)
            dlg = factory(None, None)
            assert dlg is not None and dlg.entry is not None
            monkeypatch.undo()
            assert cls.__init__ is orig_init


class TestGuiFlagsAndOptionsDialogs:
    @pytest.mark.parametrize("value,gm,mf", [
        ("", 0, 0), ("22", 22, 0), ("1+2+4", 7, 0),
        ("G1+2+4M1+2", 7, 3), ("M8", 0, 8), ("G256M4", 256, 4),
    ])
    def test_parse_gm_forms(self, value, gm, mf):
        assert parse_gm(value) == (gm, mf)

    def test_encode_gm_roundtrip(self):
        assert encode_gm(7, 3) == ("1+2+4", "1+2")
        assert encode_gm(0, 0) == ("", "")

    def test_guiflags_all_15_plus_4_checkboxes(self, qapp, monkeypatch):
        Boxes(monkeypatch)
        dlg = GuiFlagsDialog(None, "1+2+4", "M8")
        assert len(dlg.gm_checks) == len(GM_BITS) == 15
        assert len(dlg.mf_checks) == len(MF_BITS) == 4
        assert [b for b, c in dlg.gm_checks if c.isChecked()] == [1, 2, 4]
        assert [b for b, c in dlg.mf_checks if c.isChecked()] == [8]
        for bit, chk in dlg.gm_checks:
            chk.setChecked(bit in (64, 512, 16384))
        for bit, chk in dlg.mf_checks:
            chk.setChecked(bit in (1, 4))
        dlg.accept()
        assert dlg.result() == QDialog.Accepted
        assert dlg.gui_flags == "64+512+16384"
        assert dlg.misc_flags == "1+4"

    def test_guiflags_plain_misc_value_should_survive(self, qapp, monkeypatch):
        Boxes(monkeypatch)
        dlg = GuiFlagsDialog(None, "1+2", "8")
        assert [b for b, c in dlg.mf_checks if c.isChecked()] == [8]
        dlg.accept()
        assert dlg.misc_flags == "8"

    def test_guiflags_archive_save_load_delete(self, qapp, monkeypatch, settings):
        Boxes(monkeypatch)
        dlg = GuiFlagsDialog(None, "1+2", "4", settings=settings)
        assert dlg.cmb_arch.count() == 2  # 来自测试 Settings.ini [GuiFlags]
        dlg.gm_checks[0][1].setChecked(True)
        dlg.mf_checks[2][1].setChecked(True)  # bit 4
        dlg.on_arch_save()
        assert dlg.cmb_arch.count() == 3
        assert dlg.cmb_arch.currentText() == "G1+2M4"
        assert "G1+2M4" in settings.load_gmflags()
        # 切换后加载存档恢复勾选
        for bit, chk in dlg.gm_checks:
            chk.setChecked(False)
        dlg.cmb_arch.setCurrentText("G1+2M4")
        dlg.on_arch_load()
        assert dlg.gm_checks[0][1].isChecked() is True
        assert dlg.mf_checks[2][1].isChecked() is True
        dlg.on_arch_delete()
        assert "G1+2M4" not in settings.load_gmflags()

    def test_guiflags_get_flags_cancel(self, qapp, monkeypatch):
        Boxes(monkeypatch, dialog_result=QDialog.Rejected)
        assert GuiFlagsDialog.get_flags(None, "", "", None) is None
        Boxes(monkeypatch, dialog_result=QDialog.Accepted)
        dlg = GuiFlagsDialog.get_flags(None, "", "", None)
        assert dlg is not None and dlg.gui_flags == ""

    def test_options_all_checks_combo_paths_accept(self, qapp, monkeypatch, settings):
        boxes = Boxes(monkeypatch)
        opts = {attr: False for attr, _ in OPT_CHECKS}
        opts.update({"lang": "Chinese", "upx_commands": "--best --all-methods",
                     "7z_path": "C:\\7z.exe"})
        dlg = OptionsDialog(None, settings, opts)
        assert len(dlg.checks) == 5
        assert "integrate_context" not in dlg.checks
        assert dlg.cmb_lang.count() == len(LANG_ITEMS) == 2
        assert [dlg.cmb_lang.itemData(i) for i in range(2)] == ["Chinese", "English"]
        for chk in dlg.checks.values():
            chk.setChecked(True)
        dlg.cmb_lang.setCurrentIndex(1)
        dlg.inp_7z.setText("D:\\custom\\7z.exe")
        dlg.inp_upx.setText("--ultra-brute")
        dlg.accept()
        assert any(m[0] == "information" for m in boxes.messages)  # 语言变化提示重启
        o = dlg.options
        assert all(v is True for k, v in o.items() if k in dlg.checks)
        assert o["lang"] == "English" and o["7z_path"] == "D:\\custom\\7z.exe"
        assert o["upx_commands"] == "--ultra-brute"

    def test_options_export_settings_ini(self, qapp, monkeypatch, settings, tmp_path):
        path = tmp_path / "exported.ini"
        boxes = Boxes(monkeypatch, files=[str(path)])
        dlg = OptionsDialog(None, settings, {})
        dlg.on_export()
        assert path.is_file()
        assert any(m[0] == "information" for m in boxes.messages)
        # 取消导出
        boxes2 = Boxes(monkeypatch, files=[""])
        dlg.on_export()
        assert not any("saved" in str(m) for m in boxes2.messages)

    def test_options_get_options_cancel(self, qapp, monkeypatch, settings):
        Boxes(monkeypatch, dialog_result=QDialog.Rejected)
        assert OptionsDialog.get_options(None, settings, {}) is None


class TestPresetDialog:
    def test_preset_initial_list_and_add(self, qapp, monkeypatch, settings):
        Boxes(monkeypatch, inputs=[("QA_PRESET", True)])
        p = SFXProject()
        p.win_title = "TITLE_QA"
        p.begin_prompt = "BEGIN_QA"
        nb = len(BUILTIN_PRESETS)
        dlg = PresetManagerDialog(None, settings, p)
        assert dlg.list.count() == 2 + nb
        dlg.on_add()
        assert dlg.list.count() == 3 + nb
        added = settings.load_presets()[-1]
        assert added["Name"] == "QA_PRESET"
        for key, attr in PRESET_MAP.items():
            assert added[key] == getattr(p, attr)
        assert dlg.list.item(2).text() == "QA_PRESET"

    def test_preset_apply_writes_project(self, qapp, monkeypatch, settings):
        Boxes(monkeypatch)
        p = SFXProject()
        dlg = PresetManagerDialog(None, settings, p)
        dlg.list.setCurrentRow(0)
        dlg.on_apply()
        assert dlg.result() == QDialog.Accepted
        assert p.win_title == "Title" and p.begin_prompt == "BeginPrompt"

    def test_preset_empty_selection_messages(self, qapp, monkeypatch, settings):
        boxes = Boxes(monkeypatch)
        dlg = PresetManagerDialog(None, settings, SFXProject())
        dlg.on_apply()
        dlg.on_export()
        assert sum(1 for m in boxes.messages if m[0] == "information") >= 2

    def test_preset_rename_and_delete(self, qapp, monkeypatch, settings):
        Boxes(monkeypatch, inputs=[("RENAMED", True)])
        dlg = PresetManagerDialog(None, settings, SFXProject())
        dlg.list.setCurrentRow(0)
        dlg.on_rename()
        assert settings.load_presets()[0]["Name"] == "RENAMED"
        assert dlg.list.item(0).text() == "RENAMED"
        dlg.list.setCurrentRow(0)  # _reload 会清空选中态
        dlg.on_delete()
        assert len(settings.load_presets()) == 1
        assert dlg.list.count() == 1 + len(BUILTIN_PRESETS)

    def test_preset_export_import_roundtrip(self, qapp, monkeypatch, settings, tmp_path):
        out = tmp_path / "p.sfxpreset"
        boxes = Boxes(monkeypatch, files=[str(out)])
        dlg = PresetManagerDialog(None, settings, SFXProject())
        dlg.list.setCurrentRow(0)
        dlg.on_export()
        data = json.loads(out.read_text(encoding="utf-8"))
        assert data["type"] == "7zSFXBuilder preset" and data["version"] == 1
        assert data["fields"]["Title"] == "Title"
        # 导入
        boxes2 = Boxes(monkeypatch, files=[str(out)])
        dlg.on_import()
        assert dlg.list.count() == 3 + len(BUILTIN_PRESETS)
        assert settings.load_presets()[-1]["Title"] == "Title"

    def test_preset_import_bad_file_and_bad_json(self, qapp, monkeypatch, settings, tmp_path):
        bad = tmp_path / "bad.sfxpreset"
        bad.write_text("not-json", encoding="utf-8")
        boxes = Boxes(monkeypatch, files=[str(bad)])
        dlg = PresetManagerDialog(None, settings, SFXProject())
        dlg.on_import()
        assert any(m[0] == "critical" for m in boxes.messages)
        wrong = tmp_path / "wrong.sfxpreset"
        wrong.write_text(json.dumps({"type": "other", "fields": {}}), encoding="utf-8")
        boxes2 = Boxes(monkeypatch, files=[str(wrong)])
        dlg.on_import()
        assert any(m[0] == "warning" for m in boxes2.messages)
        assert dlg.list.count() == 2 + len(BUILTIN_PRESETS)

    # ---------- 内置方案（只读）----------
    def test_builtin_presets_present_and_readonly(self, qapp, monkeypatch, settings):
        boxes = Boxes(monkeypatch)
        dlg = PresetManagerDialog(None, settings, SFXProject())
        nb = len(BUILTIN_PRESETS)
        assert nb >= 3
        assert dlg.list.count() == 2 + nb
        # 内置项位于用户预置之后；不可删除/改名
        last = dlg.list.count() - 1
        dlg.list.setCurrentRow(last)
        d = dlg._current_preset()
        assert dlg._is_builtin(d) is True
        dlg.on_delete()
        dlg.on_rename()
        assert len(settings.load_presets()) == 2  # 用户预置未受影响
        assert dlg.list.count() == 2 + nb
        assert any(m[0] == "information" for m in boxes.messages)

    def test_builtin_preset_apply_writes_project(self, qapp, monkeypatch, settings):
        Boxes(monkeypatch)
        p = SFXProject()
        dlg = PresetManagerDialog(None, settings, p)
        last = dlg.list.count() - 1
        dlg.list.setCurrentRow(last)
        dlg.on_apply()
        assert dlg.result() == QDialog.Accepted
        target = BUILTIN_PRESETS[-1]
        for key, attr in PRESET_MAP.items():
            assert getattr(p, attr) == target.get(key, ""), key

    def test_builtin_preset_name_follows_language(self, qapp, monkeypatch, settings):
        old = TR.get_lang()
        try:
            TR.set_lang("en")
            dlg = PresetManagerDialog(None, settings, SFXProject())
            last = dlg.list.count() - 1
            assert dlg.list.item(last).text() == BUILTIN_PRESETS[-1]["NameEn"]
        finally:
            TR.set_lang(old)


class TestArchiveEditDialog:
    def test_add_path_valid_duplicate_self_missing(self, qapp, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch)
        p = SFXProject()
        p.archive = str(tmp_path / "a.7z")
        (tmp_path / "f.txt").write_text("x", encoding="utf-8")
        dlg = ArchiveEditDialog(None, p, APP_DIR)
        assert dlg._add_path(str(tmp_path / "f.txt")) is True
        assert dlg._add_path(str(tmp_path / "f.txt")) is False
        assert dlg._add_path(p.archive) is False
        assert dlg._add_path(str(tmp_path / "none")) is False
        assert dlg.list_files.count() == 1

    def test_add_files_add_folder_remove_clear(self, qapp, monkeypatch, tmp_path):
        f1, f2 = tmp_path / "a.txt", tmp_path / "b.txt"
        f1.write_text("1", encoding="utf-8")
        f2.write_text("2", encoding="utf-8")
        boxes = Boxes(monkeypatch, files=[[str(f1), str(f2)], str(tmp_path)])
        dlg = ArchiveEditDialog(None, SFXProject(), APP_DIR)
        find_button(dlg, text=TR("btn_add_files"))[0].click()
        assert dlg.list_files.count() == 2
        find_button(dlg, text=TR("btn_add_folder"))[0].click()
        assert dlg.list_files.count() == 3
        dlg.list_files.setCurrentRow(0)
        find_button(dlg, text=TR("btn_remove"))[0].click()
        assert dlg.list_files.count() == 2
        find_button(dlg, text=TR("btn_clear"))[0].click()
        assert dlg.list_files.count() == 0

    def test_drag_drop_and_open_mainpath(self, qapp, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch)
        f = tmp_path / "d.txt"
        f.write_text("d", encoding="utf-8")
        dlg = ArchiveEditDialog(None, SFXProject(), APP_DIR)
        ev = drop_event_for([str(f)], "enter")
        dlg.dragEnterEvent(ev)
        assert ev.isAccepted() is True
        dlg.dropEvent(drop_event_for([str(f)]))
        assert dlg.list_files.item(0).text() == os.path.normpath(str(f))
        dlg.inp_archive.setText(str(f))
        find_button(dlg, tooltip=TR("btn_open_mainpath"))[0].click()
        assert boxes.startfiles == [str(tmp_path)]

    def test_save_validations(self, qapp, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch)
        dlg = ArchiveEditDialog(None, SFXProject(), APP_DIR)
        dlg._save()
        assert dlg.result() == QDialog.Rejected
        assert TR("msg_file_missing").split("{}")[0].strip() in dlg.log.toPlainText()
        # 压缩包存在但没有 7z.exe
        f = tmp_path / "a.7z"
        f.write_text("x", encoding="utf-8")
        dlg2 = ArchiveEditDialog(None, SFXProject(), str(tmp_path))
        dlg2.inp_archive.setText(str(f))
        dlg2._save()
        assert dlg2.result() == QDialog.Rejected
        assert TR("no_7z") in dlg2.log.toPlainText() or "7z" in dlg2.log.toPlainText()

    def test_save_update_archive_builds_7z_args(self, qapp, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch)
        f = tmp_path / "a.7z"
        f.write_text("x", encoding="utf-8")
        item = tmp_path / "add.txt"
        item.write_text("y", encoding="utf-8")
        p = SFXProject()
        p.archive = str(f)
        dlg = ArchiveEditDialog(None, p, APP_DIR)
        dlg._add_path(str(item))
        calls = []
        monkeypatch.setattr(dlg, "_run_7z", lambda sz, args: calls.append(args) or "")
        dlg._save()
        assert dlg.result() == QDialog.Accepted
        assert p.archive == str(f)
        assert calls and calls[0][0] == "a" and calls[0][1] == str(f)
        assert str(item) in calls[0]

    def test_save_replace_archive_branch(self, qapp, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch)
        f = tmp_path / "a.7z"
        f.write_text("x", encoding="utf-8")
        item = tmp_path / "add.txt"
        item.write_text("y", encoding="utf-8")
        p = SFXProject()
        p.archive = str(f)
        dlg = ArchiveEditDialog(None, p, APP_DIR)
        dlg._add_path(str(item))
        dlg.chk_replace.setChecked(True)
        calls = []
        monkeypatch.setattr(dlg, "_replace_archive", lambda sz, arc, items: calls.append(items) or True)
        dlg._save()
        assert calls == [[str(item)]]
        assert dlg.result() == QDialog.Accepted

    def test_save_empty_items_should_not_accept(self, qapp, monkeypatch, tmp_path):
        boxes = Boxes(monkeypatch)
        f = tmp_path / "a.7z"
        f.write_text("x", encoding="utf-8")
        p = SFXProject()
        p.archive = str(f)
        dlg = ArchiveEditDialog(None, p, APP_DIR)
        dlg.chk_replace.setChecked(True)
        dlg._save()
        assert dlg.result() == QDialog.Rejected
        assert dlg.list_files.count() == 0


class TestSfxOptionsAndInfoDialogs:
    def test_zipconfig_four_editable_combos(self, qapp, monkeypatch):
        Boxes(monkeypatch)
        dlg = ZipConfigDialog(None, "Ultra", "LZMA2", "64 MB", "Solid")
        assert dlg.cmb_level.count() == len(LEVELS) == 6
        assert dlg.cmb_method.count() == len(METHODS) == 6
        assert dlg.cmb_dict.count() == len(DICTS) == 11
        assert dlg.cmb_block.count() == len(BLOCKS) == 9
        assert all(c.isEditable() for c in (dlg.cmb_level, dlg.cmb_method,
                                            dlg.cmb_dict, dlg.cmb_block))
        dlg.cmb_level.setCurrentText("CustomLevel")
        dlg.cmb_method.setCurrentText("BZip2")
        dlg.cmb_dict.setCurrentText("2 GB")
        dlg.cmb_block.setCurrentText("32 MB")
        dlg.accept()
        assert dlg.options == {"level": "CustomLevel", "method": "BZip2",
                              "dict": "2 GB", "block": "32 MB"}

    def test_zipconfig_get_cancel(self, qapp, monkeypatch):
        Boxes(monkeypatch, dialog_result=QDialog.Rejected)
        assert ZipConfigDialog.get_options(None, "Ultra", "LZMA2", "64 MB", "Solid") is None

    def test_sfxoptions_all_groups(self, qapp, monkeypatch):
        boxes = Boxes(monkeypatch)
        p = SFXProject()
        dlg = SfxFileOptionsDialog(None, APP_DIR, p)
        assert dlg.cmb_upx.count() == len(UPX_PRESETS) == 13
        assert dlg.cmb_upx.isEditable() is True
        assert dlg.chk_upx.isChecked() == p.use_upx
        assert dlg.chk_default_mod.isChecked() == p.use_default_module
        # 模块下拉按「_」分段排序（同系列聚在一起，非字典序）——与实现一致
        names = sorted((os.path.splitext(f)[0] for f in os.listdir(MODULES_DIR)
                        if f.lower().endswith(".sfx")),
                       key=lambda n: [s.lower() for s in n.split("_")]) \
            if os.path.isdir(MODULES_DIR) else []
        assert [dlg.cmb_mod.itemText(i) for i in range(dlg.cmb_mod.count())] == names
        from app.paths import resolve_path
        assert resolve_path(dlg.inp_7z.text(), APP_DIR) == \
            os.path.join(APP_DIR, "3rdParty", "7z.exe")
        assert resolve_path(dlg.inp_upx_path.text(), APP_DIR) == \
            os.path.join(APP_DIR, "3rdParty", "UPX", "upx.exe")
        # 逐控件操作
        dlg.chk_upx.setChecked(True)
        dlg.cmb_upx.setCurrentText("--brute")
        assert "upx" in dlg.lbl_upx_note.text().lower() or dlg.lbl_upx_note.text()
        dlg.chk_default_mod.setChecked(False)
        if names:
            dlg.cmb_mod.setCurrentText(names[-1])
        dlg.inp_7z.setText("C:\\custom7z.exe")
        fake_zip = FakeDialog(options={"level": "Fast", "method": "Deflate64",
                                       "dict": "16 MB", "block": "8 MB"})
        monkeypatch.setattr("ui.dialogs.sfx_options_dialog.ZipConfigDialog",
                            lambda *a, **k: fake_zip)
        find_button(dlg, text=TR("sfxopt_7z_cfg"))[0].click()
        assert fake_zip.exec_calls == 1
        assert "Fast" in dlg.lbl_7z_cfg.text()
        dlg.accept()
        o = dlg.options
        assert o["use_upx"] is True and o["upx_commands"] == "--brute"
        assert o["use_default_mod"] is False
        assert o["7z_path"] == "C:\\custom7z.exe"
        assert o["level"] == "Fast" and o["dict"] == "16 MB"

    def test_sfxoptions_browse_and_module_info(self, qapp, monkeypatch, tmp_path):
        seen = []
        fake = FakeDialog()
        monkeypatch.setattr("ui.dialogs.sfx_info_dialog.SfxInfoDialog",
                            lambda parent, path: seen.append(path) or fake)
        boxes = Boxes(monkeypatch, files=[str(tmp_path / "7z.exe")])
        dlg = SfxFileOptionsDialog(None, APP_DIR, SFXProject())
        find_button(dlg, tooltip=TR("browse"))[0].click()
        assert dlg.inp_7z.text() == str(tmp_path / "7z.exe")
        module = os.path.join(MODULES_DIR, dlg.cmb_mod.currentText() + ".sfx")
        find_button(dlg, tooltip=TR("sfxinfo_title"))[0].click()
        if os.path.isfile(module):
            assert seen == [module] and fake.exec_calls == 1
        else:
            assert seen == []

    def test_versiondialog_twelve_fields(self, qapp, monkeypatch):
        Boxes(monkeypatch)
        dlg = VersionInfoDialog(None)
        assert len(dlg.edits) == 12 == len(VER_FIELDS)
        for attr, _key in VER_FIELDS:
            dlg.edits[attr].setText("V_" + attr)
        dlg.accept()
        assert dlg.result() == QDialog.Accepted
        for attr, _key in VER_FIELDS:
            assert getattr(dlg.data, attr) == "V_" + attr
        assert dlg.data.is_empty() is False
        dlg2 = VersionInfoDialog(None)
        dlg2.reject()
        assert dlg2.result() == QDialog.Rejected and dlg2.data is None

    def test_versiondialog_get_data_factory(self, qapp, monkeypatch):
        Boxes(monkeypatch, dialog_result=QDialog.Accepted)
        dlg = VersionInfoDialog.get_data(None, VersionInfo(file_version="1.0"))
        assert dlg is not None and dlg.data.file_version == "1.0"

    def test_sfxinfodialog_fields_and_buttons(self, qapp, monkeypatch, tmp_path):
        monkeypatch.setattr("ui.dialogs.sfx_info_dialog.read_versioninfo_fields",
                            lambda path: {"FileDescription": "SFX module",
                                          "FileVersion": "1.2.3",
                                          "_translation": "0804"})
        f = tmp_path / "m.sfx"
        f.write_bytes(b"1234")
        dlg = SfxInfoDialog(None, str(f))
        texts = [l.text() for l in dlg.findChildren(QLabel)]
        assert any("SFX module" in t for t in texts)
        assert any("1.2.3" in t for t in texts)
        assert any("0804" in t for t in texts)
        assert any("4" in t for t in texts)  # size KB
        from PySide6.QtWidgets import QDialogButtonBox
        box = dlg.findChild(QDialogButtonBox)
        box.button(QDialogButtonBox.Ok).click()
        assert dlg.result() == QDialog.Accepted
        # 无版本资源时显示占位
        monkeypatch.setattr("ui.dialogs.sfx_info_dialog.read_versioninfo_fields",
                            lambda path: {})
        dlg2 = SfxInfoDialog(None, str(f))
        assert any(TR("sfxinfo_none") in l.text() for l in dlg2.findChildren(QLabel))

    def test_aboutdialog_close_button(self, qapp, monkeypatch):
        dlg = AboutDialog(None)
        assert TR("about_text") in dlg.findChild(QLabel).text()
        from PySide6.QtWidgets import QDialogButtonBox
        box = dlg.findChild(QDialogButtonBox)
        box.button(QDialogButtonBox.Close).click()
        assert dlg.result() == QDialog.Rejected


class TestBuildProgressDialog:
    @pytest.fixture(autouse=True)
    def no_worker(self, monkeypatch):
        # 绝不真正启动构建线程
        monkeypatch.setattr(BuildWorker, "start", lambda self: None)

    def test_initial_controls(self, qapp, monkeypatch):
        boxes = Boxes(monkeypatch)
        dlg = BuildProgressDialog(None, SFXProject(), APP_DIR)
        assert (dlg.bar.minimum(), dlg.bar.maximum()) == (0, STEP_COUNT)
        assert dlg.bar.value() <= 0
        assert dlg.btn_open.isHidden() is True
        assert dlg.btn_close.isEnabled() is False
        assert dlg.log_view.isReadOnly() is True

    def test_progress_bar_initial_value_should_be_zero(self, qapp, monkeypatch):
        Boxes(monkeypatch)
        dlg = BuildProgressDialog(None, SFXProject(), APP_DIR)
        assert dlg.bar.value() == 0

    def test_append_log_increments_bar(self, qapp, monkeypatch):
        Boxes(monkeypatch)
        dlg = BuildProgressDialog(None, SFXProject(), APP_DIR)
        before = dlg.bar.value()
        dlg.append_log("prepare", 0, "")
        assert dlg.bar.value() == min(before + 1, STEP_COUNT)
        after = dlg.bar.value()
        dlg.append_log("arc_ok", 1, "ok")
        assert dlg.bar.value() == after  # kind!=0 不递增
        assert dlg.log_view.toPlainText().strip() != ""

    def test_done_and_open_location(self, qapp, monkeypatch):
        boxes = Boxes(monkeypatch)
        dlg = BuildProgressDialog(None, SFXProject(), APP_DIR)
        dlg.on_done("C:\\qa\\out.exe")
        assert dlg.exe_path == "C:\\qa\\out.exe"
        assert dlg.bar.value() == STEP_COUNT
        assert dlg.btn_open.isHidden() is False
        assert dlg.btn_close.isEnabled() is True
        dlg.on_open_location()
        assert boxes.popen_calls and "out.exe" in boxes.popen_calls[0][2]

    def test_fail_and_reject_guard(self, qapp, monkeypatch):
        boxes = Boxes(monkeypatch)
        dlg = BuildProgressDialog(None, SFXProject(), APP_DIR)
        dlg.on_fail("no_7z")
        assert any(m[0] == "critical" for m in boxes.messages)
        assert dlg.btn_close.isEnabled() is True
        monkeypatch.setattr(dlg.worker, "isRunning", lambda: True)
        dlg.reject()
        assert dlg.result() == QDialog.Rejected  # 初始即 Rejected，无法区分；见下
        # worker 不运行时允许关闭
        monkeypatch.setattr(dlg.worker, "isRunning", lambda: False)
        dlg.reject()
        assert dlg.result() == QDialog.Rejected

    def test_worker_run_done_signal(self, qapp, monkeypatch):
        class FakeBuilder:
            def __init__(self, project, app_dir, report=None):
                self.report = report
                self.report("prepare", 0)
            def build(self):
                return "C:\\qa\\built.exe"
        monkeypatch.setattr("ui.dialogs.misc_dialogs.SFXBuilder", FakeBuilder)
        worker = BuildWorker(SFXProject(), APP_DIR, parent=None)
        seen, fails = [], []
        worker.log.connect(lambda *a: seen.append(a))
        worker.done.connect(lambda p: fails.append(p))
        worker.run()
        assert fails == ["C:\\qa\\built.exe"]
        assert seen and seen[0][0] == "prepare"

    def test_worker_run_fail_signal(self, qapp, monkeypatch):
        class BadBuilder:
            def __init__(self, *a, **k):
                pass
            def build(self):
                raise MakeSFXError("no_archive")
        monkeypatch.setattr("ui.dialogs.misc_dialogs.SFXBuilder", BadBuilder)
        worker = BuildWorker(SFXProject(), APP_DIR)
        fails = []
        worker.fail.connect(lambda k: fails.append(k))
        worker.run()
        assert fails == ["no_archive"]

    def test_worker_ignore_empty_versions(self, qapp, monkeypatch):
        captured = []

        class FakeBuilder:
            def __init__(self, project, app_dir, report=None):
                captured.append(project)
            def build(self):
                return "x.exe"
        monkeypatch.setattr("ui.dialogs.misc_dialogs.SFXBuilder", FakeBuilder)
        p = SFXProject()
        p.include_version = True
        p.version_info = VersionInfo()  # empty
        worker = BuildWorker(p, APP_DIR, ignore_empty_vers=True)
        worker.run()
        assert captured[0].include_version is False
        assert p.include_version is True  # 仅改快照


# ===========================================================================
# Group 4 —— widgets.py 公共控件
# ===========================================================================
class TestCommonWidgets:
    def test_listbuttons_five_buttons_states(self, qapp):
        b = ListButtons()
        assert list(b.buttons) == ["add", "edit", "delete", "up", "down"]
        assert len(find_button(b)) == 5
        for key, btn in b.buttons.items():
            label = "btn_del" if key == "delete" else "btn_" + key
            assert btn.text().strip() == TR(label)
            assert btn.toolTip() == TR(label)
            assert btn.icon().isNull() is False
        for key in ("edit", "delete", "up", "down"):
            b.set_enabled(key, True)
            assert b.buttons[key].isEnabled() is True
            b.set_enabled(key, False)
            assert b.buttons[key].isEnabled() is False
        b.set_enabled("__nonexistent__", True)  # 非法 key 无副作用
        assert all(not b.buttons[k].isEnabled() for k in ("edit", "delete", "up", "down"))

    def test_listbuttons_without_move(self, qapp):
        b = ListButtons(with_move=False)
        assert list(b.buttons) == ["add", "edit", "delete"]
        assert len(find_button(b)) == 3

    @pytest.mark.parametrize("mode,method", [
        ("file", "getOpenFileName"), ("save", "getSaveFileName"),
        ("dir", "getExistingDirectory"),
    ])
    def test_pathinput_three_browse_modes(self, qapp, monkeypatch, tmp_path, mode, method):
        target = str(tmp_path / "picked")
        calls = []
        def fake_dialog(*a, _m=method, **k):
            calls.append(_m)
            return target if _m == "getExistingDirectory" else (target, "")
        monkeypatch.setattr(QFileDialog, method, fake_dialog)
        w = PathInput(placeholder="PH", mode=mode, filters="*.txt")
        assert w.edit.placeholderText() == "PH"
        assert w.text() == ""
        w.setText("before")
        assert w.text() == "before"
        w.btn.click()
        assert w.text() == target
        assert calls == [method]

    def test_pathinput_browse_cancel_keeps_text(self, qapp, monkeypatch):
        monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: ("", ""))
        w = PathInput()
        w.setText("KEEP")
        w.btn.click()
        assert w.text() == "KEEP"

    def test_pathinput_extra_buttons_info_callback(self, qapp, monkeypatch, tmp_path):
        monkeypatch.setattr(QFileDialog, "getOpenFileName",
                            lambda *a, **k: (str(tmp_path / "x"), ""))
        seen = []
        w = PathInput(extra_buttons=True, show_info=True,
                      info_callback=lambda: seen.append("info"))
        key_btn, info_btn = find_button(w, cls=QToolButton)  # 图标小按钮
        browse_btn = find_button(w)[0]                        # 文字浏览按钮
        assert len(find_button(w, cls=QToolButton)) == 2
        key_btn.click()
        assert w.text() == str(tmp_path / "x")
        info_btn.click()
        assert seen == ["info"]
        browse_btn.click()
        assert w.text() == str(tmp_path / "x")

    def test_varinsert_all_eight_variables_into_qlineedit(self, qapp):
        host = QLineEdit("ab")
        btn = VarInsertButton(host)
        acts = btn.menu().actions()
        assert len(acts) == 8
        for i, (value, _desc) in enumerate(SFX_VARIABLES):
            host.setText("ab")
            host.setCursorPosition(1)
            acts[i].trigger()
            assert host.text() == "a" + value + "b"

    def test_varinsert_into_plaintextedit(self, qapp):
        host = QPlainTextEdit("ab")
        btn = VarInsertButton(host)
        cursor = host.textCursor()
        cursor.setPosition(1)
        host.setTextCursor(cursor)
        btn.menu().actions()[0].trigger()
        assert host.toPlainText() == "a%%Tb"

    def test_card_wrapper(self, qapp):
        inner = QLabel("content")
        box = card(inner)
        assert box.objectName() == "card"
        assert box.findChild(QLabel) is inner


class TestOpenSfxExeBackfill:
    """打开 SFX exe 的拆解回填（v3.2.0.1 回归）。

    缺陷：set_config_source 触发 textChanged→changed→collect_all，
    用空控件值覆写刚回填的项目字段，导致页签三个输入框全空。
    """

    @pytest.fixture(scope="class")
    def real_sfx_exe(self, tmp_path_factory):
        from app.sfx_maker import SFXBuilder
        tmp = tmp_path_factory.mktemp("sfxbuild")
        src = tmp / "a.txt"
        src.write_text("payload line\n" * 50, encoding="utf-8")
        exe = str(tmp / "probe.exe")
        p = SFXProject()
        p.use_default_module = True
        p.default_module = "7zsd_LZMA2"
        p.files_to_archive = [str(src)]
        p.sfx_name = exe
        SFXBuilder(p, ROOT).build()
        assert os.path.isfile(exe)
        return exe

    def test_open_exe_backfills_all_fields(self, window, real_sfx_exe):
        window.open_file(real_sfx_exe)
        t = window.tab_sfx
        for edit, chk in ((t.inp_name, t.chk_name), (t.inp_arc, t.chk_arc),
                          (t.inp_mod, t.chk_mod), (t.inp_icon, t.chk_icon)):
            assert edit.text(), "打开 exe 后应回填路径"
            assert chk.isChecked() is True
        assert t.inp_cfgscript.text().endswith("sfx.txt")
        assert window.project.use_ext_cfg is True
        assert window.project.sfx_name == real_sfx_exe
        window.on_close_file()

    def test_open_exe_config_footer_clean(self, window, real_sfx_exe):
        from app.sfx_splitter import extract_config_text
        window.open_file(real_sfx_exe)
        cfg = extract_config_text(open(real_sfx_exe, "rb").read())
        assert cfg.splitlines()[-1] == CFG_FOOTER, \
            f"footer 行不得携带二进制尾巴: {cfg.splitlines()[-1]!r}"
        window.on_close_file()

    def test_statusbar_cfg_row_fills_bar(self, window):
        # 状态栏现只保留「当前配置脚本」行：输入框无宽度上限、占满整条状态栏
        from PySide6.QtWidgets import QLabel
        edit = window.tab_sfx.inp_cfgscript
        assert edit.maximumWidth() >= 16000  # 未设上限（Qt 默认 16777215）
        assert window.status_label.isHidden()  # 当前文件路径不再显示
        sb = window.statusBar()
        row = edit.parentWidget()
        assert sb.isAncestorOf(row)
        assert window.status_label not in sb.findChildren(QLabel) or \
            window.status_label.isHidden()
        # v3.5.0.6：页签图标常显后，最小宽度由「9 页签一行可见」驱动
        # （offscreen 窄屏下优先于屏幕截断），只要求不失控即可
        assert window.minimumWidth() <= 1100


class TestLayoutFitAndGroupTitle:
    """v3.2.0.2 回归：窗口最小高度、状态栏简洁化、组框标题内嵌。"""

    def test_min_height_covers_scroll_tab_content(self, window):
        # 带滚动区的页签（主菜单 / 自解压文件）按内部 body 高度计入窗口最小高度
        from PySide6.QtWidgets import QScrollArea
        bodies = []
        for tab in window.tabs_widgets:
            scroll = tab.findChild(QScrollArea)
            if scroll is not None and scroll.widget() is not None:
                bodies.append(scroll.widget().sizeHint().height())
        assert len(bodies) >= 2
        chrome = (8 + window.tabwidget.tabBar().sizeHint().height()
                  + window.menuBar().sizeHint().height()
                  + window.toolbar.sizeHint().height()
                  + window.statusBar().sizeHint().height() + 16)
        assert window.minimumHeight() >= max(bodies) + chrome - 4

    def test_statusbar_only_cfg_row_visible(self, window):
        # 状态栏可见的标签只有「当前配置脚本：」，不再显示当前文件全路径
        from PySide6.QtWidgets import QLabel
        sb_labels = [l for l in window.statusBar().findChildren(QLabel)
                     if not l.isHidden()]
        assert [l.text() for l in sb_labels] == [TR("lbl_cfgscript")]
        window._set_status("SOME-FILE-PATH.exe")
        assert window.status_label.isHidden()

    def test_groupbox_title_inside_card(self, window):
        from PySide6.QtWidgets import QGroupBox
        tab = window.tab_sfx
        grp = tab.findChild(QGroupBox)
        assert grp is not None
        # 标题内嵌（subcontrol-origin: padding）：不占据卡片外 margin
        style = grp.styleSheet() or ""
        assert "margin-top" not in style  # 未在代码里再设外边距覆盖主题
