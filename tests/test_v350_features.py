# -*- coding: utf-8 -*-
"""v3.5.0 新功能回归：CLI 无界面构建、页签校验徽标、拖拽文件夹、诊断包。"""
import os
import shutil
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = ROOT  # 仓库根（3rdParty / Icon / Settings.ini 均在仓库内）
sys.path.insert(0, ROOT)

from app.cli import EXIT_BAD_CFG, EXIT_OK, EXIT_VALIDATION, main as cli_main  # noqa: E402
from app.config_builder import SFXProject, build_config  # noqa: E402
from app.config_validator import validate_project_detailed  # noqa: E402

SEVENZIP = os.path.join(ROOT, "3rdParty", "7z.exe")
MODULE = os.path.join(ROOT, "3rdParty", "Modules", "7zsd_LZMA2.sfx")
HAS_TOOLS = os.path.isfile(SEVENZIP) and os.path.isfile(MODULE)


def _make_cfg(path: str, payload: str) -> str:
    """生成一份可构建的完整配置文件（含待打包文件）。"""
    p = SFXProject()
    p.win_title = "CLI 构建"
    p.install_path = "C:\\QA_CLI"
    p.temp_mode = False
    p.files_to_archive = [payload]
    p.sfx_name = os.path.join(os.path.dirname(path), "cli_out.exe")
    _, full = build_config(p)
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(full)
    return path


class TestCli(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qa_cli_")
        cls.payload = os.path.abspath(__file__)
        cls.cfg = _make_cfg(os.path.join(cls.tmp, "cli.cfg"), cls.payload)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_check_ok(self):
        self.assertEqual(cli_main([self.cfg, "--check"], app_dir=ROOT), EXIT_OK)

    def test_validation_blocked(self):
        empty = os.path.join(self.tmp, "empty.cfg")
        p = SFXProject()
        _, full = build_config(p)
        with open(empty, "w", encoding="utf-8-sig") as f:
            f.write(full)
        self.assertEqual(cli_main([empty, "--check"], app_dir=ROOT), EXIT_VALIDATION)

    def test_bad_config_returns_3(self):
        bad = os.path.join(self.tmp, "bad.txt")
        with open(bad, "w", encoding="utf-8") as f:
            f.write("not a sfx config")
        self.assertEqual(cli_main([bad], app_dir=ROOT), EXIT_BAD_CFG)

    def test_missing_config_returns_4(self):
        self.assertEqual(cli_main([os.path.join(self.tmp, "no.cfg")],
                                  app_dir=ROOT), 4)

    def test_out_override(self):
        out = os.path.join(self.tmp, "override.exe")
        self.assertEqual(cli_main([self.cfg, "-o", out, "--check"], app_dir=ROOT),
                         EXIT_OK)

    @unittest.skipUnless(HAS_TOOLS, "需要真实 7z.exe 与 SFX 模块")
    def test_cli_real_build(self):
        out = os.path.join(self.tmp, "real.exe")
        code = cli_main([self.cfg, "-o", out, "--quiet"], app_dir=ROOT)
        self.assertEqual(code, EXIT_OK)
        with open(out, "rb") as f:
            self.assertEqual(f.read(2), b"MZ")


class TestValidatorTabMapping(unittest.TestCase):
    def test_issues_carry_tab_attr(self):
        issues = validate_project_detailed(SFXProject(), None)
        self.assertTrue(issues)
        for lv, msg, tab in issues:
            self.assertIn(lv, ("error", "warn"))
            self.assertIsInstance(tab, str)
        # 全新工程的问题都归属总览页
        self.assertTrue(any(tab == "tab_sfx" for _l, _m, tab in issues))

    def test_run_prefix_issue_maps_to_run_tab(self):
        from app.config_builder import RunEntry
        p = SFXProject()
        p.archive = __file__
        p.sfx_name = os.path.join(tempfile.gettempdir(), "qa.exe")
        p.use_default_module = True
        p.run_entries.append(RunEntry(param="RunProgram", prefix="bogus:", file="x"))
        tabs = {tab for _l, _m, tab in validate_project_detailed(p, ROOT)}
        self.assertIn("tab_run", tabs)


class TestUiBadgesAndDrop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def setUp(self):
        import shutil as _sh

        from app.settings import Settings
        from ui.main_window import MainWindow
        tmp = tempfile.mkdtemp(prefix="qa_badge_")
        self.addCleanup(_sh.rmtree, tmp, ignore_errors=True)
        ini = os.path.join(tmp, "Settings.ini")
        _sh.copyfile(os.path.join(ROOT, "tests", "fixtures", "Settings.ini"), ini)
        self.win = MainWindow(APP_DIR, Settings(ini))
        self.addCleanup(self.win.deleteLater)

    def test_error_badge_on_sfx_tab_and_clears(self):
        from ui.icons import get_icon
        base_img = get_icon("package", 16).pixmap(16, 16).toImage()
        self.win.apply_all()
        # 全新工程缺压缩包/待打包文件/输出路径 -> 总览页应有红点徽标
        self.assertFalse(self.win.tabwidget.tabIcon(0).isNull())
        self.assertNotEqual(self.win.tabwidget.tabIcon(0).pixmap(16, 16).toImage(),
                            base_img)
        # 补齐后徽标消失，恢复纯基础图标（页签图标不再被清空）
        self.win.tab_sfx.inp_name.setText(
            os.path.join(tempfile.gettempdir(), "qa_badge_out.exe"))
        self.win.project.files_to_archive.append(os.path.abspath(__file__))
        self.win.apply_all()
        self.assertEqual(self.win.tabwidget.tabIcon(0).pixmap(16, 16).toImage(),
                         base_img)

    def test_drop_folder_adds_to_archive_list(self):
        tmp = tempfile.mkdtemp(prefix="qa_drop_")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        folder = os.path.join(tmp, "载荷目录")
        os.makedirs(folder)
        self.win.ingest_dropped_paths([folder, "readme.md"])
        norm = os.path.normpath(os.path.abspath(folder))
        self.assertIn(norm, self.win.project.files_to_archive)
        self.assertIn("1", self.win._set_status.__doc__ or "1")  # 状态接口存在
        # 重复拖入去重
        self.win.ingest_dropped_paths([folder])
        self.assertEqual(self.win.project.files_to_archive.count(norm), 1)


class TestUiPolishRound4(unittest.TestCase):
    """v3.5.0.6 UI 打磨回归：弹层 QSS、页签图标合成、标准按钮中文化。"""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_combo_popup_qss_applies_after_set_view(self):
        """默认弹出视图不吃 QSS（行高 22px 原生）；换普通 QListView 后生效。"""
        from PySide6.QtWidgets import QComboBox
        from ui.theme import _ComboPopupThemeFilter, QSS
        flt = _ComboPopupThemeFilter()
        flt.install(self.app)
        self.addCleanup(self.app.removeEventFilter, flt._qobj)
        prev_qss = self.app.styleSheet()
        self.app.setStyleSheet(QSS)
        self.addCleanup(self.app.setStyleSheet, prev_qss)
        combo = QComboBox()
        for i in range(3):
            combo.addItem("项目%d" % i)
        combo.ensurePolished()   # 触发 Polish 事件 -> 事件过滤器换视图
        h = combo.view().visualRect(combo.view().model().index(0, 0)).height()
        self.assertGreaterEqual(h, 28, "弹出列表条目应应用 QSS 最小行高")
        combo.showPopup()
        self.app.processEvents()
        self.assertGreaterEqual(
            combo.view().visualRect(combo.view().model().index(0, 0)).height(), 28)
        combo.hide()

    def test_tab_icon_compose(self):
        from ui.icons import get_icon, get_tab_icon
        plain = get_tab_icon("package")
        self.assertFalse(plain.isNull())
        # 无徽标 = 纯基础图标；有徽标 = 叠加圆点，像素必有差异
        self.assertEqual(plain.pixmap(16, 16).toImage(),
                         get_icon("package", 16).pixmap(16, 16).toImage())
        for badge in ("error", "warn"):
            composed = get_tab_icon("package", badge)
            self.assertNotEqual(plain.pixmap(16, 16).toImage(),
                                composed.pixmap(16, 16).toImage())

    def test_qt_standard_buttons_zh(self):
        from PySide6.QtWidgets import QDialogButtonBox
        from app.language import TR, install_qt_button_translator
        translator = install_qt_button_translator(self.app)
        self.addCleanup(self.app.removeTranslator, translator)
        prev = TR.get_lang()
        try:
            TR.set_lang("zh")
            box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
            self.assertEqual(box.button(QDialogButtonBox.Ok).text(), "确定")
            self.assertEqual(box.button(QDialogButtonBox.Cancel).text(), "取消")
            box2 = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Close)
            self.assertEqual(box2.button(QDialogButtonBox.Save).text(), "保存")
            self.assertEqual(box2.button(QDialogButtonBox.Close).text(), "关闭")
            TR.set_lang("en")
            box3 = QDialogButtonBox(QDialogButtonBox.Ok)
            self.assertEqual(box3.button(QDialogButtonBox.Ok).text(), "OK")
        finally:
            TR.set_lang(prev)


if __name__ == "__main__":
    unittest.main(verbosity=2)
