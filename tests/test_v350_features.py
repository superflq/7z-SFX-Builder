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

    def test_sfx_tab_has_no_validation_badge(self):
        """页签只显示基础图标：缺配置时也不叠加校验红点（用户要求去掉）。

        v3.6 单色化后页签图标颜色随选中态变化（选中 ACCENT_INK / 未选中
        ICON_INK），断言改为按当前选中态取同色基准图，核心意图不变：
        纯基础图标、无徽标点叠加。
        """
        from ui.icons import ACCENT_INK, ICON_INK, get_icon
        base_img = get_icon(
            "package", 16,
            ACCENT_INK if self.win.tabwidget.currentIndex() == 0 else ICON_INK,
        ).pixmap(16, 16).toImage()
        self.win.apply_all()
        # 全新工程缺压缩包/待打包文件/输出路径，但页签仍是纯基础图标
        self.assertEqual(self.win.tabwidget.tabIcon(0).pixmap(16, 16).toImage(),
                         base_img)
        # 补齐配置后同样只有基础图标
        self.win.tab_sfx.inp_name.setText(
            os.path.join(tempfile.gettempdir(), "qa_badge_out.exe"))
        self.win.project.files_to_archive.append(os.path.abspath(__file__))
        self.win.apply_all()
        self.assertEqual(self.win.tabwidget.tabIcon(0).pixmap(16, 16).toImage(),
                         base_img)

    def test_options_dialog_module_selection_overrides_residue(self):
        """BUG-1 回归：选项框勾选默认模块保存后，总览页应显示实际使用的随包
        模块路径（展示值），勾选框保持未勾选，collect() 不得把
        use_default_module 拍回 False，配置脚本也不写显式模块路径。"""
        from unittest.mock import patch

        # 模拟拆解 SFX 后总览页残留旧显式模块路径
        self.win.tab_sfx.inp_mod.setText("C:\\old\\7zsd_LZMA.sfx")
        self.win.tab_sfx.chk_mod.setChecked(True)
        self.win.collect_all()
        self.assertFalse(self.win.project.use_default_module)

        class FakeDlg:
            def __init__(dlg_self, *a, **k):
                pass
            def exec(dlg_self):
                from PySide6.QtWidgets import QDialog
                return QDialog.Accepted
            options = {
                "use_upx": False, "upx_commands": "--best",
                "use_default_mod": True, "default_module": "7zsd_LZMA",
                "7z_path": os.path.join(APP_DIR, "3rdParty", "7z.exe"),
                "upx_path": os.path.join(APP_DIR, "3rdParty", "upx.exe"),
                "level": "Ultra", "method": "LZMA2",
                "dict": "64 MB", "block": "Solid",
            }

        with patch("ui.dialogs.sfx_options_dialog.SfxFileOptionsDialog", FakeDlg):
            self.win.tab_sfx.on_sfx_options()
        self.assertEqual(self.win.project.default_module, "7zsd_LZMA")
        self.assertTrue(self.win.project.use_default_module)
        # 残留显式路径被替换为实际使用的随包模块路径（'.\\' 展示形式），不勾选写入
        expected_mod = os.path.join(APP_DIR, "3rdParty", "Modules",
                                    "7zsd_LZMA.sfx")
        from app.paths import resolve_path
        self.assertEqual(resolve_path(self.win.tab_sfx.inp_mod.text(), APP_DIR),
                         expected_mod)
        self.assertFalse(self.win.tab_sfx.chk_mod.isChecked())
        # collect 之后 use_default_module 仍为 True（核心回归点）
        self.win.apply_all()
        self.assertTrue(self.win.project.use_default_module)
        # 展示路径不应写进配置脚本，只写 UseDefMod
        from app.config_builder import build_config
        full = build_config(self.win.project)[1]
        self.assertIn("7zSFXBuilder_UseDefMod=7zsd_LZMA", full)
        self.assertNotIn("7zSFXBuilder_SFXModule=", full)

    def test_apply_fills_default_module_path_for_display(self):
        """使用随包模块时，总览页路径框应回填实际模块路径（'.\\' 展示形式）。"""
        from app.paths import resolve_path
        p = self.win.project
        p.use_default_module = True
        p.default_module = "7zsd_LZMA2"
        p.sfx_module = ""
        self.win.apply_all()
        expected = os.path.join(APP_DIR, "3rdParty", "Modules",
                                "7zsd_LZMA2.sfx")
        text = self.win.tab_sfx.inp_mod.text()
        self.assertEqual(resolve_path(text, APP_DIR), expected)
        # 展示形式必须是相对程序目录的简洁路径
        self.assertTrue(text.startswith("."), text)
        self.assertFalse(self.win.tab_sfx.chk_mod.isChecked())
        self.assertTrue(p.use_default_module)

    def test_options_dialog_custom_7z_path_reaches_project(self):
        """BUG-2 回归：选项框自定义 7z 路径必须写入工程字段 custom_7z_path，
        且构建引擎优先使用自定义路径、回退随包路径。"""
        from unittest.mock import patch

        fake_7z = os.path.join(tempfile.gettempdir(), "fake_7z.exe")
        open(fake_7z, "wb").write(b"MZ")

        class FakeDlg:
            def __init__(dlg_self, *a, **k):
                pass
            def exec(dlg_self):
                from PySide6.QtWidgets import QDialog
                return QDialog.Accepted
            options = {
                "use_upx": False, "upx_commands": "--best",
                "use_default_mod": True, "default_module": "7zsd_LZMA2",
                "7z_path": fake_7z,
                "upx_path": os.path.join(APP_DIR, "3rdParty", "upx.exe"),
                "level": "Ultra", "method": "LZMA2",
                "dict": "64 MB", "block": "Solid",
            }

        with patch("ui.dialogs.sfx_options_dialog.SfxFileOptionsDialog", FakeDlg):
            self.win.tab_sfx.on_sfx_options()
        self.assertEqual(self.win.project.custom_7z_path, fake_7z)

        # 引擎优先使用自定义路径
        from app.sfx_maker import SFXBuilder
        builder = SFXBuilder(self.win.project, APP_DIR)
        self.assertEqual(builder._get_7zip(), fake_7z)

        # 自定义路径不存在时回退随包 3rdParty/7z.exe
        self.win.project.custom_7z_path = os.path.join(tmp := tempfile.mkdtemp(),
                                                       "nope.exe")
        self.assertEqual(builder._get_7zip(),
                         os.path.join(APP_DIR, "3rdParty", "7z.exe"))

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


class TestBuildVersionResource(unittest.TestCase):
    """v3.5.0.18 回归：exe 版本资源单一来源与关于界面版本行。"""

    def test_app_version_single_source(self):
        """APP_VERSION 四段且不含数字 4；两种语言 app_title 均引用它。"""
        from app.language import APP_VERSION, LANG
        parts = APP_VERSION.split(".")
        self.assertEqual(len(parts), 4, APP_VERSION)
        for seg in parts:
            self.assertTrue(seg.isdigit(), APP_VERSION)
            self.assertNotIn("4", seg, f"版本段含数字 4：{APP_VERSION}")
        for lang in ("zh", "en"):
            self.assertIn("v" + APP_VERSION, LANG[lang]["app_title"], lang)

    def test_about_text_contains_version(self):
        """关于界面分两组：原版作者 / 修改版本；末行为本版本署名。"""
        from app.language import APP_VERSION, LANG
        for lang in ("zh", "en"):
            text = LANG[lang]["about_text"]
            last = text.rstrip()
            self.assertTrue(last.endswith("v" + APP_VERSION + " · by ICE.Q"),
                            f"{lang}: {last[-48:]!r}")
            # 修改版本组须与原版作者组空行区分
            self.assertIn("\n\n修改版本：" if lang == "zh" else "\n\nModified builds:", text)

    def test_version_file_fields(self):
        """build_exe 生成的版本资源脚本含署名/版权/版本且可被解析。"""
        import build_exe
        vf = build_exe._write_version_file()
        with open(vf, encoding="utf-8") as f:
            text = f.read()
        from app.language import APP_VERSION
        self.assertIn("'CompanyName', 'by ICE.Q'", text)
        self.assertIn("'LegalCopyright', 'Copyright © 2026 by ICE.Q'", text)
        self.assertIn(f"'FileVersion', '{APP_VERSION}'", text)
        self.assertIn(f"'ProductVersion', '{APP_VERSION}'", text)


class TestPathDisplay(unittest.TestCase):
    """v3.5.0.19 回归：路径展示层简洁化（相对程序目录 / %TEMP% 环境变量 / 分隔符统一）。"""

    def test_display_app_dir_relative(self):
        from app.paths import display_path, resolve_path
        app = r"D:\download\7z SFX Builder"
        p = os.path.join(app, "3rdParty", "Modules", "7zsd_LZMA2.sfx")
        self.assertEqual(display_path(p, app), r".\3rdParty\Modules\7zsd_LZMA2.sfx")
        # 还原闭环
        self.assertEqual(resolve_path(display_path(p, app), app), p)

    def test_display_temp_env_var(self):
        from app.paths import display_path, resolve_path
        work = os.path.join(tempfile.gettempdir(), "7zSFXBuilder_0",
                            "sfx_files", "sfx.7z")
        shown = display_path(work, ROOT)
        self.assertTrue(shown.startswith("%TEMP%"), shown)
        self.assertEqual(resolve_path(shown, ROOT), work)
        # 普通临时目录（非程序工作目录）不压缩，避免歧义
        plain = os.path.join(tempfile.gettempdir(), "other_tool", "a.txt")
        self.assertEqual(display_path(plain, ROOT), plain)

    def test_display_unifies_separators(self):
        from app.paths import display_path
        self.assertEqual(display_path("D:/download/test.exe", ROOT),
                         r"D:\download\test.exe")

    def test_resolve_keeps_plain_absolute(self):
        from app.paths import resolve_path
        self.assertEqual(resolve_path(r"C:\a\b.txt", ROOT), r"C:\a\b.txt")
        self.assertEqual(resolve_path("", ROOT), "")
        # %TEMP% 变量形式可直接展开
        shown = resolve_path(r"%TEMP%\x.txt", ROOT)
        self.assertEqual(shown, os.path.join(tempfile.gettempdir(), "x.txt"))


class TestVersionPreset(unittest.TestCase):
    """v3.5.0.19 回归：预置版本信息持久化、打开文件时按「已配置即覆盖」带入。"""

    def setUp(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        self.app = QApplication.instance() or QApplication([])
        tmp = tempfile.mkdtemp(prefix="qa_verpreset_")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        ini = os.path.join(tmp, "Settings.ini")
        shutil.copyfile(os.path.join(ROOT, "tests", "fixtures", "Settings.ini"), ini)
        from app.settings import Settings
        from ui.main_window import MainWindow
        self.win = MainWindow(APP_DIR, Settings(ini))
        self.addCleanup(self.win.deleteLater)
        self.settings = self.win.settings

    def test_settings_roundtrip(self):
        from app.config_builder import VersionInfo
        vi = VersionInfo(company_name="by ICE.Q", legal_copyright="Copyright © 2026",
                         file_version="1.2.3.5")
        self.settings.save_version_preset(vi)
        back = self.settings.load_version_preset()
        self.assertEqual(back.company_name, "by ICE.Q")
        self.assertEqual(back.legal_copyright, "Copyright © 2026")
        self.assertEqual(back.file_version, "1.2.3.5")
        self.assertEqual(back.product_name, "")   # 未配置字段为空

    def test_open_config_applies_preset_override(self):
        """打开配置文件：非空预置字段覆盖文件里的值，空字段保留原值。"""
        from app.config_builder import VersionInfo
        self.settings.save_version_preset(VersionInfo(
            company_name="PRESET-公司", legal_copyright="PRESET-版权"))
        cfg = os.path.join(tempfile.mkdtemp(prefix="qa_vp_cfg_"), "in.cfg")
        self.addCleanup(shutil.rmtree, os.path.dirname(cfg), ignore_errors=True)
        with open(cfg, "w", encoding="utf-8-sig", newline="\r\n") as f:
            f.write(";!@Install@!UTF-8!\n"
                    "Title=\"工程里的标题\"\n"
                    "7zSFXBuilder_Res_CompanyName=文件里的公司\n"
                    "7zSFXBuilder_Res_ProductName=文件里的产品\n"
                    "7zSFXBuilder_Res_FileVersion=9.9.9.9\n"
                    ";!@InstallEnd@!\n")
        self.win.open_file(cfg)
        vi = self.win.project.version_info
        self.assertEqual(vi.company_name, "PRESET-公司")   # 预置覆盖
        self.assertEqual(vi.legal_copyright, "PRESET-版权")
        self.assertEqual(vi.product_name, "文件里的产品")    # 预置为空 → 保留
        self.assertEqual(vi.file_version, "9.9.9.9")
        self.assertTrue(self.win.project.include_version)

    def test_open_config_without_preset_keeps_values(self):
        from app.config_builder import VersionInfo
        self.settings.save_version_preset(VersionInfo())   # 全空预置
        cfg = os.path.join(tempfile.mkdtemp(prefix="qa_vp_cfg2_"), "in.cfg")
        self.addCleanup(shutil.rmtree, os.path.dirname(cfg), ignore_errors=True)
        with open(cfg, "w", encoding="utf-8-sig", newline="\r\n") as f:
            f.write(";!@Install@!UTF-8!\n"
                    "7zSFXBuilder_Res_CompanyName=文件里的公司\n"
                    ";!@InstallEnd@!\n")
        self.win.open_file(cfg)
        self.assertEqual(self.win.project.version_info.company_name, "文件里的公司")

    def test_preset_dialog_persists(self):
        from ui.dialogs.version_preset_dialog import VersionPresetDialog
        dlg = VersionPresetDialog(self.win, self.settings)
        dlg.edits["company_name"].setText("by ICE.Q")
        dlg.edits["legal_copyright"].setText("Copyright © 2026 by ICE.Q")
        dlg.accept()
        back = self.settings.load_version_preset()
        self.assertEqual(back.company_name, "by ICE.Q")
        self.assertEqual(back.legal_copyright, "Copyright © 2026 by ICE.Q")

    def test_toolbar_and_options_entry_exist(self):
        from app.language import TR
        self.assertEqual(self.win.act_verpreset.text(), TR("tb_verpreset"))
        self.assertIn(self.win.act_verpreset, self.win.actions_toolbar)
        # 设置菜单含「预置版本信息」项
        from app.language import TR as _TR
        texts = [a.text() for m in self.win.menuBar().actions()
                 for a in m.menu().actions()]
        self.assertIn(_TR("mi_verpreset"), texts)

    def test_options_dialog_prefills_bundled_7z(self):
        from app.paths import resolve_path
        from ui.dialogs.options_dialog import OptionsDialog
        dlg = OptionsDialog(None, self.settings, {"7z_path": ""})
        # 显示为相对主程序目录的简洁形式，还原后等于随包路径
        self.assertEqual(resolve_path(dlg.inp_7z.text(), APP_DIR),
                         os.path.join(APP_DIR, "3rdParty", "7z.exe"))
        # 已配置的自定义路径不被覆盖（非 app_dir 下的绝对路径原样展示）
        dlg2 = OptionsDialog(None, self.settings, {"7z_path": r"D:\x\7z.exe"})
        self.assertEqual(resolve_path(dlg2.inp_7z.text(), APP_DIR), r"D:\x\7z.exe")


class TestVersionAutofill(unittest.TestCase):
    """v3.5.0.19 回归：编辑版本信息按输出文件名自动补全空字段。"""

    def test_autofill_from_sfx_name(self):
        from app.config_builder import VersionInfo
        from ui.dialogs.version_dialog import VersionInfoDialog
        dlg = VersionInfoDialog(None, VersionInfo(file_version="1.0.0.1"),
                                {"sfx_name": "D:/download/test.exe"})
        self.assertEqual(dlg.edits["file_description"].text(), "test")
        self.assertEqual(dlg.edits["product_name"].text(), "test")
        self.assertEqual(dlg.edits["internal_name"].text(), "test")
        self.assertEqual(dlg.edits["original_file_name"].text(), "test.exe")
        self.assertEqual(dlg.edits["file_version"].text(), "1.0.0.1")   # 已有不覆盖
        self.assertEqual(dlg.edits["company_name"].text(), "")          # 无来源不填

    def test_autofill_no_context(self):
        from app.config_builder import VersionInfo
        from ui.dialogs.version_dialog import VersionInfoDialog
        dlg = VersionInfoDialog(None, VersionInfo())
        self.assertEqual(dlg.edits["file_description"].text(), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
