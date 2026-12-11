# -*- coding: utf-8 -*-
"""第 2 轮 · 白盒测试：分支覆盖 / 异常路径 / 边界值 / 静态分析。

运行：python tests/test_round2_whitebox.py
"""
import ast
import os
import py_compile
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.dirname(ROOT)
sys.path.insert(0, ROOT)

from app.config_builder import (  # noqa: E402
    DeleteEntry, EnvEntry, RunEntry, SFXProject, VersionInfo, build_config,
)
from app.config_loader import parse_config  # noqa: E402
from app.language import LANG  # noqa: E402
from app.sfx_maker import MakeSFXError, SFXBuilder  # noqa: E402
from app import settings as settings_mod  # noqa: E402

MODULE = os.path.join(APP_DIR, "3rdParty", "Modules", "7zsd_LZMA2.sfx")

FAILED = []


def _collect_raise_keys():
    """AST 扫描 app/ 下所有 MakeSFXError("<key>") 字面量。"""
    keys = {}
    app_src = os.path.join(ROOT, "app")
    for fn in os.listdir(app_src):
        if not fn.endswith(".py"):
            continue
        path = os.path.join(app_src, fn)
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call)
                    and getattr(node.func, "id", "") == "MakeSFXError"
                    and node.args and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                keys.setdefault(node.args[0].value, []).append(f"{fn}:{node.lineno}")
    return keys


def _tr_literal_keys():
    """AST 扫描 app/ 与 ui/ 下所有 TR("key") 字面量调用。"""
    used = {}
    for sub in ("app", "ui"):
        src_dir = os.path.join(ROOT, sub)
        for dirpath, _, files in os.walk(src_dir):
            for fn in files:
                if not fn.endswith(".py"):
                    continue
                path = os.path.join(dirpath, fn)
                with open(path, encoding="utf-8") as f:
                    tree = ast.parse(f.read())
                rel = os.path.relpath(path, ROOT)
                for node in ast.walk(tree):
                    if (isinstance(node, ast.Call)
                            and isinstance(node.func, ast.Name)
                            and node.func.id == "TR"
                            and node.args
                            and isinstance(node.args[0], ast.Constant)
                            and isinstance(node.args[0].value, str)):
                        used.setdefault(node.args[0].value,
                                        []).append(f"{rel}:{node.lineno}")
    return used


class TestBranchCoverage(unittest.TestCase):
    """build_config 每个 if 分支。"""

    def test_guiflags_placeholder_matrix(self):
        cases = [
            # (gui_flags, bp, xpt, 期望 bp 输出, 期望 xpt 输出)
            ("64+2048", "", "", '" "', '" "'),          # 含64：双双占位
            ("64", "x", "", '"x"', '" "'),
            ("2+4", " ", " ", None, None),              # 无64无128：清空
            ("128+1024", " ", "", None, '" "'),         # 含128：xpt 占位
            ("", "", "", None, None),
            ("164", "", "", '" "', '" "'),              # 子串命中（与原版 StringInStr 一致）
        ]
        for gf, bp, xpt, exp_bp, exp_xpt in cases:
            p = SFXProject()
            p.gui_flags, p.begin_prompt, p.extract_path_text = gf, bp, xpt
            basic, _ = build_config(p, include_extra=False)
            bp_line = [ln for ln in basic.splitlines() if ln.startswith("BeginPrompt=")]
            xpt_line = [ln for ln in basic.splitlines() if ln.startswith("ExtractPathText=")]
            if exp_bp is None:
                self.assertEqual(bp_line, [], f"gf={gf} bp 应清空")
            else:
                self.assertEqual(bp_line, [f"BeginPrompt={exp_bp}"], f"gf={gf}")
            if exp_xpt is None:
                self.assertEqual(xpt_line, [], f"gf={gf} xpt 应清空")
            else:
                self.assertEqual(xpt_line, [f"ExtractPathText={exp_xpt}"], f"gf={gf}")

    def test_temp_mode_and_install_path(self):
        p = SFXProject()  # 默认 temp_mode=True
        p.install_path = "C:\\X"
        basic, _ = build_config(p, include_extra=False)
        self.assertNotIn("InstallPath=", basic)
        p.temp_mode = False
        basic2, _ = build_config(p, include_extra=False)
        self.assertIn('InstallPath="C:\\\\X"', basic2)
        # temp_mode=False 但路径为空 → 不写
        p3 = SFXProject()
        p3.temp_mode = False
        basic3, _ = build_config(p3, include_extra=False)
        self.assertNotIn("InstallPath=", basic3)

    def test_vns_values(self):
        for vns, present in ((0, True), (1, True), (2, False), (5, False)):
            p = SFXProject()
            p.vns_enabled, p.vns = True, vns
            basic, _ = build_config(p, include_extra=False)
            line = [ln for ln in basic.splitlines() if ln.startswith("VolumeNameStyle=")]
            self.assertEqual(bool(line), present, f"vns={vns}")
            if present:
                self.assertEqual(line, [f'VolumeNameStyle="{vns}"'])

    def test_bpt_xdw_xpw_enabled_and_digit(self):
        for attr, key in (("bpt", "BeginPromptTimeout"), ("xdw", "ExtractDialogWidth"),
                          ("xpw", "ExtractPathWidth")):
            p = SFXProject()
            setattr(p, f"{attr}_enabled", True)
            setattr(p, attr, 0)  # 0 是合法数字
            basic, _ = build_config(p, include_extra=False)
            self.assertIn(f'{key}="0"', basic, key)
            setattr(p, attr, 99999)
            basic2, _ = build_config(p, include_extra=False)
            self.assertIn(f'{key}="99999"', basic2, key)

    def test_overwrite_matrix(self):
        for mode, locked, expect in ((0, False, None), (1, False, '"1"'),
                                     (2, False, '"2"'), (0, True, '"8"'),
                                     (1, True, '"1+8"'), (2, True, '"2+8"')):
            p = SFXProject()
            p.overwrite_mode, p.skip_locked = mode, locked
            basic, _ = build_config(p, include_extra=False)
            lines = [ln for ln in basic.splitlines() if ln.startswith("OverwriteMode=")]
            if expect is None:
                self.assertEqual(lines, [], f"mode={mode} locked={locked}")
            else:
                self.assertEqual(lines, [f"OverwriteMode={expect}"],
                                 f"mode={mode} locked={locked}")

    def test_extra_lines_flags(self):
        p = SFXProject()
        p.archive, p.archive_checked = "C:\\a.7z", True
        p.sfx_name, p.name_checked = "C:\\out.exe", True
        p.sfx_icon, p.icon_checked = "C:\\i.ico", False  # 未勾选 → 不写
        p.use_upx, p.upx_commands = True, "--best"
        p.files_to_archive = ["C:\\1.txt"]
        p.sz_level, p.sz_method, p.sz_dict, p.sz_block = "Store", "LZMA", "1 MB", "Solid"
        _, full = build_config(p, include_extra=True)
        self.assertIn("7zSFXBuilder_7zArchive=C:\\a.7z", full)
        self.assertIn("7zSFXBuilder_SFXName=C:\\out.exe", full)
        self.assertNotIn("7zSFXBuilder_SFXIcon=", full)
        self.assertIn("7zSFXBuilder_UPXCommands=--best", full)
        self.assertIn("7zSFXBuilder_SFXFile_1=C:\\1.txt", full)
        self.assertIn("7zSFXBuilder_7Zip_Level=Store", full)
        # include_version=False → 不写版本行
        self.assertNotIn("7zSFXBuilder_Res_", full)
        # 空值勾选分支
        p2 = SFXProject()
        p2.archive_checked = True
        _, full2 = build_config(p2, include_extra=True)
        self.assertNotIn("7zSFXBuilder_7zArchive", full2)

    def test_version_info_empty(self):
        vi = VersionInfo()
        self.assertTrue(vi.is_empty())
        self.assertEqual(vi.keys()["7zSFXBuilder_Res_FileVersion"], "")


class TestExceptionPaths(unittest.TestCase):
    """MakeSFXError 全部 raise 键：映射无遗漏 + 逐一触发可触发者。"""

    def test_all_keys_mapped(self):
        keys = _collect_raise_keys()
        from ui.dialogs.misc_dialogs import ERROR_TEXT
        print("\n[raise 键清单]", {k: v[0] for k, v in keys.items()})
        unmapped = [k for k in keys if k not in ERROR_TEXT and k not in LANG["zh"]]
        self.assertEqual(unmapped, [], f"未映射的错误键: {unmapped}")
        # MakeSFXError.message 属性可用（此前 Bug#7）
        try:
            raise MakeSFXError("no_archive")
        except MakeSFXError as exc:
            self.assertEqual(exc.message, "no_archive")
            self.assertEqual(ERROR_TEXT.get(exc.message), "msg_select_archive")

    def test_trigger_each_error(self):
        tmp = tempfile.mkdtemp(prefix="qa_exc_")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        empty_dir = os.path.join(tmp, "empty_app")
        os.makedirs(empty_dir)  # 无 3rdParty/7z.exe、无 Modules

        def build(p, app_dir=APP_DIR):
            return SFXBuilder(p, app_dir,
                              report=lambda t, k=0, x=None: None).build()

        # external_config_missing / ext_cfg_invalid（需带压缩包走到配置校验处）
        p = SFXProject()
        p.use_ext_cfg, p.ext_cfg_file = True, os.path.join(tmp, "no.txt")
        p.sfx_name = os.path.join(tmp, "a.exe")
        p.archive = os.path.join(tmp, "a.7z")  # 让 no_archive 校验通过
        import subprocess
        dummy = os.path.join(tmp, "d.txt")
        open(dummy, "w").write("x")
        r = subprocess.run([os.path.join(APP_DIR, "3rdParty", "7z.exe"), "a",
                            p.archive, dummy], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        assert r.returncode == 0
        with self.assertRaises(MakeSFXError) as cm:
            build(p)
        self.assertEqual(cm.exception.message, "external_config_missing")
        bad_cfg = os.path.join(tmp, "bad.txt")
        with open(bad_cfg, "w", encoding="utf-8") as f:
            f.write("垃圾内容")
        p.ext_cfg_file = bad_cfg
        with self.assertRaises(MakeSFXError) as cm:
            build(p)
        self.assertEqual(cm.exception.message, "ext_cfg_invalid")
        # 合法 ext cfg 走通（同时覆盖 use_ext_cfg 分支）
        good_cfg = os.path.join(tmp, "good.txt")
        with open(good_cfg, "w", encoding="utf-8-sig", newline="\r\n") as f:
            f.write(';!@Install@!UTF-8!\nGUIMode="1"\n;!@InstallEnd@!')
        p2 = SFXProject()
        p2.use_ext_cfg, p2.ext_cfg_file = True, good_cfg
        p2.sfx_name = os.path.join(tmp, "a.exe")
        p2.archive = os.path.join(tmp, "a.7z")
        out = build(p2)
        self.assertTrue(os.path.isfile(out))
        with open(out, "rb") as f:
            self.assertIn(b"\xef\xbb\xbf;!@Install@!UTF-8!", f.read())

        # sfx_name_bad：无名且无压缩包
        p3 = SFXProject()
        p3.files_to_archive = [dummy]
        with self.assertRaises(MakeSFXError) as cm:
            build(p3)
        self.assertEqual(cm.exception.message, "sfx_name_bad")
        # sfx_name_bad：相对路径
        p3.sfx_name = "bare.exe"
        with self.assertRaises(MakeSFXError) as cm:
            build(p3)
        self.assertEqual(cm.exception.message, "sfx_name_bad")

        # sfxmod_missing / sfxmod_bad
        p4 = SFXProject()
        p4.use_default_module = False
        p4.sfx_module = ""
        p4.files_to_archive = [dummy]
        p4.sfx_name = os.path.join(tmp, "b.exe")
        with self.assertRaises(MakeSFXError) as cm:
            build(p4)
        self.assertEqual(cm.exception.message, "sfxmod_missing")
        p4.sfx_module = dummy  # 非 .sfx
        with self.assertRaises(MakeSFXError) as cm:
            build(p4)
        self.assertEqual(cm.exception.message, "sfxmod_bad")
        p4.sfx_module = os.path.join(tmp, "ghost.sfx")  # 不存在
        with self.assertRaises(MakeSFXError) as cm:
            build(p4)
        self.assertEqual(cm.exception.message, "sfxmod_bad")

        # no_archive
        p5 = SFXProject()
        p5.sfx_name = os.path.join(tmp, "c.exe")
        with self.assertRaises(MakeSFXError) as cm:
            build(p5)
        self.assertEqual(cm.exception.message, "no_archive")

        # no_7z（app_dir 无 7z.exe；显式给合法模块避免 sfxmod 校验先行拦截）
        p6 = SFXProject()
        p6.use_default_module = False
        p6.sfx_module = MODULE
        p6.files_to_archive = [dummy]
        p6.sfx_name = os.path.join(tmp, "e.exe")
        with self.assertRaises(MakeSFXError) as cm:
            build(p6, app_dir=empty_dir)
        self.assertEqual(cm.exception.message, "no_7z")

        # arc_fail：用假 7z（返回码非 0 且不产文件）；补上合法模块避免模块校验先行拦截
        fake_7z = os.path.join(tmp, "fake7z.exe")
        shutil.copy2(os.path.join(os.environ["WINDIR"], "System32", "cmd.exe"), fake_7z)
        os.makedirs(os.path.join(tmp, "app2", "3rdParty", "Modules"))
        shutil.copy2(fake_7z, os.path.join(tmp, "app2", "3rdParty", "7z.exe"))
        shutil.copy2(MODULE,
                     os.path.join(tmp, "app2", "3rdParty", "Modules", "7zsd_LZMA2.sfx"))
        p7 = SFXProject()
        p7.files_to_archive = [dummy]
        p7.sfx_name = os.path.join(tmp, "f.exe")
        with self.assertRaises(MakeSFXError) as cm:
            build(p7, app_dir=os.path.join(tmp, "app2"))
        self.assertEqual(cm.exception.message, "arc_fail")

        # run_test 的 sfxmod_missing（TEST.SFX 缺失）
        from app.sfx_maker import run_test
        with self.assertRaises(MakeSFXError) as cm:
            run_test(empty_dir, ';!@Install@!UTF-8!\n;!@InstallEnd@!', 1)
        self.assertEqual(cm.exception.message, "sfxmod_missing")


class TestBoundaryValues(unittest.TestCase):
    """空工程 / 超长文本 / 特殊字符 / 数值边界。"""

    def test_empty_project(self):
        basic, full = build_config(SFXProject(), include_extra=True)
        self.assertEqual(basic.splitlines(),
                         [";!@Install@!UTF-8!", ";!@InstallEnd@!"])
        # full 仅含默认模块附加行
        self.assertEqual(full.splitlines(),
                         [";!@Install@!UTF-8!", ";!@InstallEnd@!",
                          "7zSFXBuilder_UseDefMod=7zsd_LZMA2"])
        q = parse_config(basic, SFXProject())
        self.assertEqual(q.gui_flags, "")

    def test_long_text(self):
        big = ("第一行内容 ABC 123\n" * 512)  # ~10KB
        p = SFXProject()
        p.begin_prompt = big
        p.finish_message = big
        basic, _ = build_config(p, include_extra=False)
        q = parse_config(basic, SFXProject())
        self.assertEqual(q.begin_prompt, big)
        self.assertEqual(q.finish_message, big)

    def test_special_chars_roundtrip(self):
        cases = [
            ('引号"内嵌', "win_title"),
            ("反斜杠C:\\dir\\子目录\\file.exe", "win_title"),
            ("中文＋繁體＋emoji🙂🚀", "win_title"),
            ('斜杠/路径mixed\\混用', "xpath_title"),
        ]
        for value, attr in cases:
            p = SFXProject()
            setattr(p, attr, value)
            basic, _ = build_config(p, include_extra=False)
            q = parse_config(basic, SFXProject())
            self.assertEqual(getattr(q, attr), value,
                             f"{attr} 特殊字符往返失败: {value!r}")
        # RunEntry 文件名含 emoji + 中文
        p = SFXProject()
        p.run_entries.append(RunEntry(param="RunProgram", prefix="hidcon:",
                                      file="启动器🙂.exe", command="/S 中文参数",
                                      quote=True))
        basic, _ = build_config(p, include_extra=False)
        q = parse_config(basic, SFXProject())
        self.assertEqual(q.run_entries[0].file, "启动器🙂.exe")
        self.assertEqual(q.run_entries[0].command, "/S 中文参数")

    def test_numeric_bounds(self):
        p = SFXProject()
        p.bpt_enabled, p.bpt = True, 0
        p.xdw_enabled, p.xdw = True, 0
        p.xpw_enabled, p.xpw = True, 1
        basic, _ = build_config(p, include_extra=False)
        q = parse_config(basic, SFXProject())
        self.assertEqual((q.bpt, q.xdw, q.xpw), (0, 0, 1))
        # 负数 / 超范围（spinbox 拦不住的脏数据）
        p2 = SFXProject()
        p2.bpt_enabled, p2.bpt = True, -1
        p2.vns_enabled, p2.vns = True, 65536
        basic2, _ = build_config(p2, include_extra=False)
        self.assertNotIn("BeginPromptTimeout=", basic2)  # isdigit 对 "-1" False
        self.assertNotIn("VolumeNameStyle=", basic2)     # 非 0/1 不写
        # GUIFlags "0" / 空格
        p3 = SFXProject()
        p3.gui_flags = "0"
        basic3, _ = build_config(p3, include_extra=False)
        self.assertIn('GUIFlags="0"', basic3)


class TestStaticAnalysis(unittest.TestCase):
    """compileall 全量语法 + 模块导入 + TR() 键差集。"""

    def test_compileall(self):
        bad = []
        for dirpath, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", "tests")]
            for fn in files:
                if fn.endswith(".py"):
                    path = os.path.join(dirpath, fn)
                    try:
                        py_compile.compile(path, doraise=True)
                    except py_compile.PyCompileError as exc:
                        bad.append(f"{path}: {exc}")
        self.assertEqual(bad, [], "存在语法错误：\n" + "\n".join(bad))

    def test_import_all_modules(self):
        import importlib
        mods = ["app.config_builder", "app.config_loader", "app.language",
                "app.settings", "app.sfx_maker", "app.win_resources",
                "ui.tabs", "ui.widgets", "ui.icons", "ui.theme",
                "ui.main_window",
                "ui.dialogs.entry_dialogs", "ui.dialogs.guiflags_dialog",
                "ui.dialogs.misc_dialogs", "ui.dialogs.options_dialog",
                "ui.dialogs.preset_dialog", "ui.dialogs.sfx_options_dialog",
                "ui.dialogs.version_dialog"]
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication  # noqa: F401
        _ = QApplication.instance() or QApplication(sys.argv)
        errs = []
        for m in mods:
            try:
                importlib.import_module(m)
            except Exception as exc:
                errs.append(f"{m}: {exc!r}")
        self.assertEqual(errs, [], "模块导入失败：\n" + "\n".join(errs))

    def test_tr_keys_diff(self):
        zh_keys = set(LANG["zh"].keys())
        en_keys = set(LANG["en"].keys())
        used = _tr_literal_keys()
        missing = {k: v[:2] for k, v in used.items() if k not in zh_keys}
        only_zh = zh_keys - en_keys
        print("\n[TR 字面量键] 共", len(used), "个；zh 定义", len(zh_keys),
              "en 定义", len(en_keys))
        if missing:
            print("[缺失键（TR 使用但 zh 未定义）]", missing)
        if only_zh:
            print("[en 缺失键]", sorted(only_zh))
        self.assertEqual(missing, {}, "TR 调用了未定义的键")
        self.assertEqual(only_zh, set(), "en 语言包缺键")
        # 未使用键仅提示（动态键或预留），不算失败
        unused = zh_keys - set(used)
        print("[未直连使用的键（可能是动态键）]", len(unused), sorted(unused)[:10])


if __name__ == "__main__":
    unittest.main(verbosity=2)
