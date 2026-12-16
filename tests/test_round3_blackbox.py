# -*- coding: utf-8 -*-
"""第 3 轮 · 黑盒测试（纯功能视角）：8 个用户场景，产物全部经 7z.exe 校验。

运行：python tests/test_round3_blackbox.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = ROOT  # 仓库根（3rdParty / Icon / Settings.ini 均在仓库内）
sys.path.insert(0, ROOT)

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from app.config_builder import RunEntry  # noqa: E402
from app.language import TR  # noqa: E402
from app.settings import Settings  # noqa: E402
from ui.dialogs.entry_dialogs import (  # noqa: E402
    DeleteDialog, EnvDialog, PrefixDialog, RunDialog, ShortcutDialog,
)
from ui.dialogs.guiflags_dialog import GuiFlagsDialog  # noqa: E402
from ui.dialogs.misc_dialogs import AboutDialog, BuildWorker  # noqa: E402
from ui.dialogs.options_dialog import OptionsDialog  # noqa: E402
from ui.dialogs.preset_dialog import PRESET_MAP, PresetManagerDialog  # noqa: E402
from ui.dialogs.sfx_options_dialog import SfxOptionsDialog  # noqa: E402
from ui.dialogs.version_dialog import VersionInfoDialog  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402

SEVENZIP = os.path.join(APP_DIR, "3rdParty", "7z.exe")
REAL_INI = os.path.join(APP_DIR, "Settings.ini")

APP = QApplication.instance() or QApplication(sys.argv)
TMP = tempfile.mkdtemp(prefix="qa_bb_")
WORK_SETTINGS = None  # 副本 Settings，避免污染真实 ini


def make_settings_copy():
    global WORK_SETTINGS
    path = os.path.join(TMP, "Settings_copy.ini")
    shutil.copy2(REAL_INI, path)
    WORK_SETTINGS = Settings(path)
    return WORK_SETTINGS


def wait_worker(worker):
    loop = QEventLoop()
    worker.done.connect(lambda *_: loop.quit())
    worker.fail.connect(lambda *_: loop.quit())
    QTimer.singleShot(120000, loop.quit)  # 超时保护
    loop.exec()
    worker.wait(5000)


def sevenz(target, *args):
    r = subprocess.run([SEVENZIP, *args, target], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        out = r.stdout.decode("utf-8")
    except UnicodeDecodeError:
        out = r.stdout.decode("gb18030", errors="replace")
    return r.returncode, out


def verify_exe(testcase, exe, expect_text=()):
    testcase.assertTrue(os.path.isfile(exe), f"exe 未生成: {exe}")
    with open(exe, "rb") as f:
        data = f.read()
    testcase.assertEqual(data[:2], b"MZ")
    rc, out = sevenz(exe, "l")
    testcase.assertEqual(rc, 0, f"7z l 失败: {out}")
    rc, out = sevenz(exe, "t")
    testcase.assertEqual(rc, 0, f"7z t 失败: {out}")
    tail = data[-4096:].decode("utf-8", errors="replace")
    for text in expect_text:
        testcase.assertIn(text, tail, f"配置段缺少 {text}")


class TestBlackBox(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        make_settings_copy()
        cls.win = MainWindow(app_dir=APP_DIR, settings=WORK_SETTINGS)
        cls.win.show()
        # 场景素材
        cls.src = os.path.join(TMP, "files")
        os.makedirs(cls.src, exist_ok=True)
        cls.f1 = os.path.join(cls.src, "主程序.exe")
        open(cls.f1, "wb").write(b"MZ" + os.urandom(2048))
        cls.f2 = os.path.join(cls.src, "说明文档.txt")
        open(cls.f2, "w", encoding="utf-8").write("使用说明\n" * 30)

    @classmethod
    def tearDownClass(cls):
        cls.win.deleteLater()
        shutil.rmtree(TMP, ignore_errors=True)

    # ---------- S1 全新配置 → 填写 → 生成 exe ----------
    def test_s01_fresh_config_build(self):
        win = self.win
        win.project = type(win.project)()  # 全新工程
        win.cur_file, win.dirty = "", False
        # 用户在 UI 上操作
        win.tab_main.rb_im[2].setChecked(True)            # 静默安装
        win.tab_main.inp_path.setText("C:\\QA_BlackBox")   # 临时模式取消
        win.tab_main.chk_temp.setChecked(False)
        win.tab_title.edits["win_title"].setText("QA 黑盒安装器")
        win.project.run_entries.clear()
        win.project.run_entries.append(
            RunEntry(param="RunProgram", prefix="hidcon:", file="主程序.exe",
                     command="/S", quote=True))
        win.project.files_to_archive = [self.f1, self.f2]
        exe = os.path.join(TMP, "s1_out.exe")
        win.project.sfx_name = exe
        worker = BuildWorker(win.project, APP_DIR)
        worker.start()
        wait_worker(worker)
        self.assertEqual(worker.exe_path if hasattr(worker, "exe_path") else exe, exe)
        # BuildWorker 无 exe_path 属性时以文件存在性为准
        verify_exe(self, exe, expect_text=(
            ';!@Install@!UTF-8!', 'InstallPath="C:\\\\QA_BlackBox"',
            'GUIMode="2"', 'Title="QA 黑盒安装器"', "hidcon:"))
        # 用户再「打开」该 SFX：应读回配置（清 dirty 以跳过模态保存确认）
        win.dirty = False
        win.project = type(win.project)()
        win.open_file(exe)
        self.assertEqual(win.project.install_path, "C:\\QA_BlackBox")
        self.assertEqual(win.project.install_mode, 2)
        self.assertEqual(win.project.win_title, "QA 黑盒安装器")
        self.assertEqual(win.project.run_entries[0].file, "主程序.exe")

    # ---------- S2 预置 → 应用 → 保存 → 重开 ----------
    def test_s02_preset_apply_save_reload(self):
        win = self.win
        presets = WORK_SETTINGS.load_presets()
        self.assertGreaterEqual(len(presets), 2)
        p = presets[0]
        # 用户在预置管理器里点「应用」
        dlg = PresetManagerDialog(win, WORK_SETTINGS, win.project)
        dlg.list.setCurrentRow(0)
        dlg.on_apply()
        for key, attr in PRESET_MAP.items():
            self.assertEqual(getattr(win.project, attr), p.get(key, ""), key)
        win.apply_all()  # 与 MainWindow.on_preset_manager 一致：应用后全量回填各页
        # 保存 → 重开
        path = os.path.join(TMP, "s2_saved.txt")
        self.assertTrue(win._do_save(path))
        win.dirty = False
        win._reset_project()
        win.open_file(path)
        for key, attr in PRESET_MAP.items():
            self.assertEqual(getattr(win.project, attr), p.get(key, ""),
                             f"重开后 {key} 不一致")

    # ---------- S3 列表页增删改/上移/下移 ----------
    def _accepted(self, dlg):
        dlg.accept()
        self.assertEqual(dlg.result(), QDialog.Accepted)
        return dlg

    def test_s03_list_pages_crud(self):
        win = self.win
        win.project = type(win.project)()
        # 运行页：添加两条 → 上移 → 下移 → 编辑 → 删除
        r1 = self._accepted(_mk_run("a.exe", "/a"))
        r2 = self._accepted(_mk_run("b.exe", "/b"))
        tab = win.tab_run
        tab._project = win.project
        _patch_get_entry(self, RunDialog, [r1, r2])
        tab.on_add(); tab.on_add()
        self.assertEqual([e.file for e in win.project.run_entries], ["a.exe", "b.exe"])
        tab.table.selectRow(1)
        tab.buttons.buttons["up"].click()
        self.assertEqual([e.file for e in win.project.run_entries], ["b.exe", "a.exe"])
        tab.table.selectRow(0)
        tab.buttons.buttons["down"].click()
        self.assertEqual([e.file for e in win.project.run_entries], ["a.exe", "b.exe"])
        r_edit = self._accepted(_mk_run("a2.exe", "/a2"))
        _patch_get_entry(self, RunDialog, [r_edit])
        tab.table.selectRow(0)
        tab.on_edit()
        self.assertEqual(win.project.run_entries[0].file, "a2.exe")
        tab.table.selectRow(0)
        tab.buttons.buttons["delete"].click()
        self.assertEqual([e.file for e in win.project.run_entries], ["b.exe"])
        # 删除页 / 快捷方式页 / 环境页 各一次添加
        d1 = self._accepted(_mk_delete("tmp.log"))
        tab_d = win.tab_delete
        tab_d._project = win.project
        _patch_get_entry(self, DeleteDialog, [d1])
        tab_d.on_add()
        self.assertEqual(win.project.delete_entries[0].path, "tmp.log")
        s1 = self._accepted(_mk_shortcut())
        tab_s = win.tab_shortcuts
        tab_s._project = win.project
        _patch_get_entry(self, ShortcutDialog, [s1])
        tab_s.on_add()
        self.assertEqual(win.project.shortcut_entries[0].position, "Du")
        e1 = self._accepted(_mk_env())
        tab_e = win.tab_env
        tab_e._project = win.project
        _patch_get_entry(self, EnvDialog, [e1])
        tab_e.on_add()
        self.assertEqual(win.project.env_entries[0].name, "QA_HOME")
        self.assertEqual(tab_e.table.rowCount(), 1)

    # ---------- S4 全部对话框打开/关闭不崩 ----------
    def test_s04_all_dialogs_open_close(self):
        win = self.win
        win.project = type(win.project)()
        win.project.gui_flags = "128+1024"
        win.project.version_info = win.project.version_info.__class__(
            file_version="1.0.0.0", product_name="QA")
        cases = [
            lambda: AboutDialog(win),
            lambda: OptionsDialog(win, WORK_SETTINGS, WORK_SETTINGS.load_main()),
            lambda: PresetManagerDialog(win, WORK_SETTINGS, win.project),
            lambda: GuiFlagsDialog(win, "128+1024", "4"),
            lambda: SfxOptionsDialog(win, "Ultra", "LZMA2", "64 MB", "Solid"),
            lambda: VersionInfoDialog(win, win.project.version_info),
            lambda: RunDialog(win, None),
            lambda: RunDialog(win, win.project.run_entries[0]
                              if win.project.run_entries else None),
            lambda: DeleteDialog(win, None),
            lambda: ShortcutDialog(win, None),
            lambda: EnvDialog(win, None),
            lambda: PrefixDialog(win, "hidcon:fm20:"),
        ]
        for i, factory in enumerate(cases):
            with self.subTest(i=i):
                dlg = factory()
                self.assertIsNotNone(dlg)
                dlg.reject()  # 关闭（不 exec，直接走关闭路径）
                dlg.deleteLater()

    # ---------- S5 外部配置文件构建 ----------
    def test_s05_external_config_build(self):
        cfg = os.path.join(TMP, "ext.txt")
        with open(cfg, "w", encoding="utf-8-sig", newline="\r\n") as f:
            f.write(';!@Install@!UTF-8!\n'
                    'Title="外部配置"\nBeginPrompt="继续？"\n'
                    ';!@InstallEnd@!')
        p = type(self.win.project)()
        p.use_ext_cfg, p.ext_cfg_file = True, cfg
        p.archive = self._make_arc("s5.7z")
        p.sfx_name = os.path.join(TMP, "s5_out.exe")
        worker = BuildWorker(p, APP_DIR)
        worker.start()
        wait_worker(worker)
        verify_exe(self, p.sfx_name, expect_text=('Title="外部配置"', "BeginPrompt"))

    # ---------- S6 压缩参数组合（黑盒选项对话框语义） ----------
    def test_s06_compression_options(self):
        # 选项对话框打开/关闭
        dlg = SfxOptionsDialog(self.win, "Fastest", "LZMA", "4 MB", "Solid")
        self.assertIsNotNone(dlg)
        dlg.reject()
        dlg.deleteLater()
        # Store 等级（无方法/字典行）也能构建
        p = type(self.win.project)()
        p.sz_level, p.sz_method, p.sz_dict, p.sz_block = "Store", "LZMA", "1 MB", "Solid"
        p.files_to_archive = [self.f2]
        p.sfx_name = os.path.join(TMP, "s6_store.exe")
        worker = BuildWorker(p, APP_DIR)
        worker.start()
        wait_worker(worker)
        verify_exe(self, p.sfx_name)

    # ---------- S7 语言切换 + 重启生效 ----------
    def test_s07_language_switch_restart(self):
        TR.set_lang("zh")
        TR.set_lang("en")
        win2 = MainWindow(app_dir=APP_DIR, settings=WORK_SETTINGS)
        self.assertEqual(win2.tabwidget.tabText(0), "Files")
        self.assertEqual(win2.tabwidget.tabText(1), "General")
        self.assertEqual(win2.tabwidget.tabText(8), "Config Script")
        self.assertTrue(win2.windowTitle().endswith("(Python Edition)"))
        win2.deleteLater()
        TR.set_lang("zh")
        win3 = MainWindow(app_dir=APP_DIR, settings=WORK_SETTINGS)
        self.assertEqual(win3.tabwidget.tabText(0), "文件总览")
        self.assertEqual(win3.tabwidget.tabText(1), "基本设置")
        win3.deleteLater()

    # ---------- S8 GUIFlags 档案真实保存/加载（副本 ini） ----------
    def test_s08_flags_profiles(self):
        WORK_SETTINGS.save_gmflags(["G2+4+16M8", "128+1024+64"])
        self.assertEqual(WORK_SETTINGS.load_gmflags(), ["G2+4+16M8", "128+1024+64"])
        # 用户在 GUIFlags 对话框加载档案
        flags = WORK_SETTINGS.load_gmflags()
        self.assertIn("128+1024+64", flags)

    # ---- 辅助 ----
    def _make_arc(self, name):
        arc = os.path.join(TMP, name)
        lst = os.path.join(TMP, name + ".lst")
        with open(lst, "w", encoding="utf-8") as f:
            f.write('"%s"\r\n"%s"' % (self.f1, self.f2))
        r = subprocess.run([SEVENZIP, "a", arc, "@" + lst], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        assert r.returncode == 0, r.stdout
        return arc


# ---------- S3 辅助工厂 ----------
def _mk_run(file, cmd):
    d = RunDialog(None, None)
    d.inp_file.setText(file)
    d.inp_cmd.setText(cmd)
    d.chk_quote.setChecked(True)
    d.inp_prefix.setText("hidcon:")
    return d


def _mk_delete(path):
    d = DeleteDialog(None, None)
    d.inp_path.setText(path)
    d.chk_quote.setChecked(True)
    return d


def _mk_shortcut():
    d = ShortcutDialog(None, None)
    d.inps["source"].setText("{%T}\\app.exe")
    d.inps["desc"].setText("QA 描述")
    d.inps["name"].setText("QA 名称")
    return d


def _mk_env():
    d = EnvDialog(None, None)
    d.inp_name.setText("QA_HOME")
    d.inp_value.setText("C:\\QA")
    return d


def _patch_get_entry(testcase, dialog_cls, queue):
    """把 XxxDialog.get_entry 替换为返回预先 accept 的对话框（绕开模态 exec）。"""
    def fake_get_entry(parent, entry):
        if queue:
            return queue.pop(0)
        return None
    original = dialog_cls.__dict__["get_entry"]
    dialog_cls.get_entry = staticmethod(fake_get_entry)
    testcase.addCleanup(lambda: setattr(dialog_cls, "get_entry", original))


if __name__ == "__main__":
    unittest.main(verbosity=2)
