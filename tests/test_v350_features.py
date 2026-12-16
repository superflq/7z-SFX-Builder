# -*- coding: utf-8 -*-
"""v3.5.0 新功能回归：CLI 无界面构建、页签校验徽标、拖拽文件夹、诊断包。"""
import os
import shutil
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.dirname(ROOT)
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
        from PySide6.QtGui import QIcon
        self.win.apply_all()
        # 全新工程缺压缩包/待打包文件/输出路径 -> 总览页应有红点
        self.assertFalse(self.win.tabwidget.tabIcon(0).isNull())
        # 补齐后徽标消失
        self.win.tab_sfx.inp_name.setText(
            os.path.join(tempfile.gettempdir(), "qa_badge_out.exe"))
        self.win.project.files_to_archive.append(os.path.abspath(__file__))
        self.win.apply_all()
        self.assertTrue(self.win.tabwidget.tabIcon(0).isNull())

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
