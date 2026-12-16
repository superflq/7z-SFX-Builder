# -*- coding: utf-8 -*-
"""真实 SFX 端到端构建测试：直接调用 SFXBuilder（不经 UI），产出 exe 并用 7z.exe 校验。

运行：python tests/test_e2e.py

注：sfx_maker.py:120 直接打包文件时以 @"list.lst" 形式传参，7z 26.06 返回 rc=7
（Bug#5，已上报）。因此：
- test_direct_build_from_files：验证真实构建，当前必然失败（Bug#5 证据）；
- test_build_with_existing_archive：用测试自行打包的 .7z（arc_type=1 路径）
  验证后续管线（配置写入/模块拼接/exe 结构/7z l/t）。
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = ROOT  # 仓库根（3rdParty / Icon / Settings.ini 均在仓库内）
sys.path.insert(0, ROOT)

from app.config_builder import RunEntry, SFXProject  # noqa: E402
from app.sfx_maker import SFXBuilder  # noqa: E402

SEVENZIP = os.path.join(APP_DIR, "3rdParty", "7z.exe")
MODULE = os.path.join(APP_DIR, "3rdParty", "Modules", "7zsd_LZMA2.sfx")


def make_project(exe):
    p = SFXProject()
    p.use_default_module = True
    p.default_module = "7zsd_LZMA2"
    p.install_path = "C:\\SFXBuilder_QA_Test"
    p.temp_mode = False
    p.install_mode = 1
    p.gui_flags = "128+1024"
    p.finish_message = "QA 构建完成！"
    p.run_entries.append(
        RunEntry(param="RunProgram", prefix="hidcon:", file="测试文档.txt",
                 command="", quote=True))
    p.files_to_archive = [os.path.join(TMP, "payload", "测试文档.txt"),
                          os.path.join(TMP, "payload", "file_a.txt")]
    p.sfx_name = exe
    return p


TMP = tempfile.mkdtemp(prefix="qa_e2e_")
SRC = os.path.join(TMP, "payload")
os.makedirs(SRC, exist_ok=True)
F_CN = os.path.join(SRC, "测试文档.txt")
with open(F_CN, "w", encoding="utf-8") as f:
    f.write("这是中文文件名的内容\n" * 20)
F_A = os.path.join(SRC, "file_a.txt")
with open(F_A, "w", encoding="utf-8") as f:
    f.write("plain content\n" * 50)

LOGS = []


def build_and_log(p, exe):
    LOGS.clear()
    builder = SFXBuilder(p, APP_DIR, report=lambda t, k=0, x=None: LOGS.append((t, k)))
    return builder.build()


class TestE2E(unittest.TestCase):

    # ---------- Bug#5 修复回归：直接打包文件构建 ----------
    def test_direct_build_from_files(self):
        exe = os.path.join(TMP, "direct.exe")
        p = make_project(exe)
        result = build_and_log(p, exe)
        self.assertEqual(result, exe)
        self.assertTrue(os.path.isfile(exe), "直接打包文件应成功生成 exe")
        with open(exe, "rb") as f:
            self.assertEqual(f.read(2), b"MZ")
        rc, out = self._7z_on(exe, "t")
        self.assertEqual(rc, 0, f"直接构建的 exe 7z t 应通过：{out}")
        print("\n[直接构建] 成功；日志 =", LOGS)

    # ---------- 完整管线（现成压缩包路径） ----------
    @classmethod
    def setUpClass(cls):
        # 测试自行用正确形式打包（绕开 Bug#5），验证后续管线
        cls.arc = os.path.join(TMP, "CustomArc.7z")
        lst = os.path.join(TMP, "ArcFList.lst")
        with open(lst, "w", encoding="utf-8") as f:
            f.write("\r\n".join('"%s"' % x for x in (F_CN, F_A)))
        r = subprocess.run([SEVENZIP, "a", cls.arc, "@" + lst,
                            "-mx=9", "-m0=LZMA2", "-md=64m", "-ms=on",
                            "-sccUTF-8"],
                           capture_output=True, text=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        assert r.returncode == 0, f"测试自打包失败: {r.stdout}"
        cls.exe = os.path.join(TMP, "QA_Test_SFX.exe")
        p = make_project(cls.exe)
        p.archive = cls.arc       # 走 arc_type=1（现成压缩包）路径
        cls.result = build_and_log(p, cls.exe)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(TMP, ignore_errors=True)

    def _7z(self, *args):
        """对 self.exe 执行 7z 子命令。返回 (returncode, stdout)。"""
        return self._7z_on(self.exe, *args)

    def _7z_on(self, target, *args):
        """对指定文件执行 7z 子命令并解析 stdout。

        -sccUTF-8 强制 7z 控制台输出为 UTF-8：CI（英文 Windows，ANSI=cp1252）
        下按系统代码页输出的中文文件名会变成 `____.txt`，导致断言失败。
        解码保持 utf-8 → gb18030 回退链（兼容不支持该开关的旧版 7z）。
        """
        r = subprocess.run([SEVENZIP, *args, "-sccUTF-8", target],
                           capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            out = r.stdout.decode("utf-8")
        except UnicodeDecodeError:
            out = r.stdout.decode("gb18030", errors="replace")
        return r.returncode, out

    def test_build_ok(self):
        print("\n[构建日志]", LOGS)
        self.assertEqual(self.result, self.exe)
        self.assertTrue(os.path.isfile(self.exe), "exe 应已生成")

    def test_exe_structure(self):
        with open(self.exe, "rb") as f:
            data = f.read()
        self.assertGreater(len(data), 2, "exe 不应为空")
        self.assertEqual(data[:2], b"MZ", "exe 应为有效 PE")
        # 头部应是未改动的 7zSD 模块字节前缀
        with open(MODULE, "rb") as f:
            mod = f.read()
        self.assertTrue(data.startswith(mod), "exe 头部应与 7zsd_LZMA2.sfx 模块字节一致")
        # 尾部配置段（UTF-8 BOM + CRLF）
        tail = data[-4096:].decode("utf-8", errors="replace")
        self.assertIn(";!@Install@!UTF-8!", tail, "尾部应包含 SFX 配置头")
        self.assertIn(";!@InstallEnd@!", tail, "尾部应包含 SFX 配置尾")
        self.assertIn('InstallPath="C:\\\\SFXBuilder_QA_Test"', tail)
        self.assertIn('FinishMessage="QA 构建完成！"', tail)
        self.assertIn("hidcon:", tail)
        self.assertIn("GUIMode=\"1\"", tail)

    def test_7z_list(self):
        rc, out = self._7z("l")
        self.assertEqual(rc, 0, f"7z l 应成功：{out}")
        self.assertIn("测试文档.txt", out, "7z 应能识别中文名文件")
        self.assertIn("file_a.txt", out)
        print("\n[7z l 摘要]", [x for x in out.strip().splitlines()[-3:]])

    def test_7z_test_integrity(self):
        rc, out = self._7z("t")
        self.assertEqual(rc, 0, f"7z t 应通过：{out}")
        self.assertIn("Everything is Ok", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
