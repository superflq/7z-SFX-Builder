# -*- coding: utf-8 -*-
"""SFX 结合可用性闭环测试（真实 7z.exe + 真实模块）。

覆盖：构建 -> 拆解四件套 -> 配置文本往返 -> 用拆解件再构建 -> 二次拆解。
运行：python tests/test_sfx_integration.py  或  pytest tests/test_sfx_integration.py

无 7z.exe / 模块时（如精简分发环境）相关用例自动跳过，不阻断纯逻辑测试。
"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from app.config_builder import CFG_FOOTER, CFG_HEADER, RunEntry, SFXProject  # noqa: E402
from app.config_loader import detect_cfg_valid, parse_config  # noqa: E402
from app.sfx_maker import SFXBuilder  # noqa: E402
from app.sfx_splitter import read_config_text, split_sfx  # noqa: E402

MODULES = os.path.join(ROOT, "3rdParty", "Modules", "7zsd_LZMA2.sfx")
SEVENZIP = os.path.join(ROOT, "3rdParty", "7z.exe")
HAS_TOOLS = os.path.isfile(MODULES) and os.path.isfile(SEVENZIP)


@unittest.skipUnless(HAS_TOOLS, "需要 3rdParty 下的真实 7z.exe 与 SFX 模块")
class TestSfxIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="qa_integration_")
        cls.src = os.path.join(cls.tmp, "载荷.txt")
        with open(cls.src, "w", encoding="utf-8") as f:
            f.write("结合测试内容\n" * 40)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _project(self, exe):
        p = SFXProject()
        p.use_default_module = True
        p.default_module = "7zsd_LZMA2"
        p.files_to_archive = [self.src]
        p.win_title = "闭环安装器"
        p.install_path = "C:\\QA_Loop"
        p.temp_mode = False
        p.finish_message = "闭环完成"
        p.include_version = True
        p.version_info.file_version = "1.2.3.4"
        p.version_info.product_name = "LoopApp"
        p.run_entries.append(RunEntry(param="RunProgram", prefix="hidcon:", file="载荷.txt"))
        p.sfx_name = exe
        return p

    def test_full_loop(self):
        """构建 -> 拆解 -> 解析往返 -> 再构建 -> 二次拆解，全链路闭环。"""
        exe = os.path.join(self.tmp, "loop.exe")
        self.assertEqual(SFXBuilder(self._project(exe), ROOT).build(), exe)
        with open(exe, "rb") as f:
            self.assertEqual(f.read(2), b"MZ")

        parts = split_sfx(exe, work_dir=os.path.join(self.tmp, "sp"))
        self.assertIsNotNone(parts)
        for key in ("module", "archive", "config", "icon"):
            self.assertIn(key, parts)
            self.assertGreater(os.path.getsize(parts[key]), 0, key)

        cfg_text = read_config_text(parts["config"])
        self.assertTrue(detect_cfg_valid(cfg_text))
        self.assertIn(CFG_HEADER, cfg_text)
        self.assertIn(CFG_FOOTER, cfg_text)
        self.assertNotIn(";!@InstallEnd@!7z", cfg_text)  # 无二进制尾巴乱码

        p2 = parse_config(cfg_text, SFXProject())
        self.assertEqual(p2.win_title, "闭环安装器")
        self.assertEqual(p2.install_path, "C:\\QA_Loop")
        self.assertEqual(p2.finish_message, "闭环完成")
        self.assertEqual(len(p2.run_entries), 1)
        self.assertEqual(p2.run_entries[0].file, "载荷.txt")

        # 用拆解出的模块/归档/图标 + 外部配置再构建（等价「打开 exe 后重新打包」）
        p3 = SFXProject()
        p3.use_default_module = False
        p3.sfx_module = parts["module"]
        p3.archive = parts["archive"]
        p3.sfx_icon = parts["icon"]
        p3.use_ext_cfg = True
        p3.ext_cfg_file = parts["config"]
        p3.sfx_name = os.path.join(self.tmp, "rebuild.exe")
        out = SFXBuilder(p3, ROOT).build()
        with open(out, "rb") as f:
            self.assertEqual(f.read(2), b"MZ")

        parts2 = split_sfx(out, work_dir=os.path.join(self.tmp, "sp2"))
        self.assertIsNotNone(parts2)
        self.assertTrue(detect_cfg_valid(read_config_text(parts2["config"])))


if __name__ == "__main__":
    unittest.main(verbosity=2)
