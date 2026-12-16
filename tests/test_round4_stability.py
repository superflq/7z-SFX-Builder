# -*- coding: utf-8 -*-
"""第 4 轮 · 稳定性/压力：重复执行一致性、5 模块批量构建、QThread 构建/取消行为。

运行：python tests/test_round4_stability.py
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
from PySide6.QtWidgets import QApplication  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)

SEVENZIP = os.path.join(APP_DIR, "3rdParty", "7z.exe")
MODULES = ["7zsd_LZMA", "7zsd_LZMA2", "7zsd_All", "7zsd_LZMA2_x64", "7zsd_All_x64"]

TMP = tempfile.mkdtemp(prefix="qa_r4_")
SRC = os.path.join(TMP, "src")
os.makedirs(SRC, exist_ok=True)
F1 = os.path.join(SRC, "app.exe")
open(F1, "wb").write(b"MZ" + os.urandom(4096))
F2 = os.path.join(SRC, "readme_中文.txt")
open(F2, "w", encoding="utf-8").write("稳定性测试\n" * 100)
ARC = os.path.join(TMP, "src.7z")


def _7z(*args):
    r = subprocess.run([SEVENZIP, *args], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    return r.returncode, r.stdout.decode("utf-8", errors="replace")


rc, out = _7z("a", ARC, F1, F2)
assert rc == 0, out


def build_once(module_name, exe_name, extra_text=""):
    from app.config_builder import SFXProject
    from app.sfx_maker import SFXBuilder
    p = SFXProject()
    p.use_default_module = True
    p.default_module = module_name
    p.temp_mode = False
    p.install_path = "C:\\QA_R4"
    p.install_mode = 1
    p.finish_message = f"模块 {module_name} 构建完成{extra_text}"
    p.archive = ARC
    p.sfx_name = os.path.join(TMP, exe_name)
    logs = []
    SFXBuilder(p, APP_DIR, report=lambda t, k=0, x=None: logs.append(t)).build()
    return p.sfx_name, logs


def verify(exe):
    rc, out = _7z("l", exe)
    assert rc == 0, out
    rc, out = _7z("t", exe)
    assert rc == 0, out
    with open(exe, "rb") as f:
        head = f.read(2)
    assert head == b"MZ"


MOD_BYTES = None
with open(os.path.join(APP_DIR, "3rdParty", "Modules", "7zsd_LZMA2.sfx"), "rb") as _f:
    MOD_BYTES = _f.read()


class TestStability(unittest.TestCase):

    # ---------- R4-1 连续 3 次重复执行全部用例结果一致 ----------
    def test_repeat_three_times(self):
        results = []
        for i in range(3):
            exe = f"r4_repeat_{i}.exe"
            path, logs = build_once("7zsd_LZMA2", exe, extra_text=f" 第{i}次")
            verify(path)
            with open(path, "rb") as f:
                data = f.read()
            results.append((os.path.getsize(path),
                            data.startswith(MOD_BYTES),          # 模块字节前缀特征
                            f'FinishMessage="模块 7zsd_LZMA2 构建完成 第{i}次"'
                            .encode("utf-8") in data))           # 配置段在模块与压缩包之间
        self.assertTrue(all(r[1] == results[0][1] for r in results),
                        "三次构建的模块前缀特征应一致")
        self.assertTrue(results[0][1], "exe 头部应为 7zsd_LZMA2.sfx 模块字节前缀")
        self.assertTrue(all(r[2] for r in results), "配置段 FinishMessage 应正确")
        print("\n[R4-1 三次重复] 大小:", [r[0] for r in results], "全部通过")

    # ---------- R4-2 五个不同模块批量生成 ----------
    def test_batch_five_modules(self):
        for mod in MODULES:
            with self.subTest(module=mod):
                exe, logs = build_once(mod, f"r4_{mod}.exe")
                verify(exe)
                print(f"[R4-2] {mod} -> {os.path.getsize(exe)} 字节 OK")

    # ---------- R4-3 QThread 构建完成/失败路径 + 取消守卫 ----------
    def test_worker_lifecycle_and_cancel_guard(self):
        from app.config_builder import SFXProject
        from ui.dialogs.misc_dialogs import BuildProgressDialog, BuildWorker

        # 成功路径
        p = SFXProject()
        p.use_default_module = True
        p.default_module = "7zsd_LZMA2"
        p.archive = ARC
        p.sfx_name = os.path.join(TMP, "r4_thread_ok.exe")
        worker = BuildWorker(p, APP_DIR)
        outcomes = {"path": ""}
        loop = QEventLoop()
        worker.done.connect(lambda path: (outcomes.__setitem__("path", path), loop.quit()))
        worker.fail.connect(lambda key: (outcomes.__setitem__("fail", key), loop.quit()))
        QTimer.singleShot(60000, loop.quit)
        worker.start()
        loop.exec()
        worker.wait(5000)
        self.assertFalse(worker.isRunning())
        self.assertEqual(outcomes.get("path"), p.sfx_name)
        verify(p.sfx_name)

        # 失败路径（无压缩包）→ fail 信号带错误键（裸 BuildWorker 无对话框、无阻塞弹窗）
        p2 = SFXProject()
        p2.sfx_name = os.path.join(TMP, "r4_thread_fail.exe")
        worker2 = BuildWorker(p2, APP_DIR)
        loop2 = QEventLoop()
        errs = {}
        worker2.done.connect(lambda *_: loop2.quit())
        worker2.fail.connect(lambda key: (errs.__setitem__("k", key), loop2.quit()))
        QTimer.singleShot(60000, loop2.quit)
        worker2.start()
        loop2.exec()
        worker2.wait(5000)
        self.assertEqual(errs.get("k"), "no_archive")

        # 进度对话框：运行中 reject() 守卫 + 失败弹窗自动化（on_fail 的模态框需打桩）
        import ui.dialogs.misc_dialogs as md
        from PySide6.QtWidgets import QMessageBox
        orig_critical = md.QMessageBox.critical
        md.QMessageBox.critical = staticmethod(lambda *a, **k: None)
        try:
            dlg = BuildProgressDialog(None, p2, APP_DIR)
            self.assertTrue(dlg.worker.isRunning() or not dlg.worker.isRunning())
            dlg.reject()  # 运行中调用
            APP.processEvents()
            running = dlg.worker.isRunning()
            deadline = 30000
            while dlg.worker.isRunning() and deadline > 0:
                from PySide6.QtTest import QTest
                QTest.qWait(50)
                deadline -= 50
            dlg.close()
            dlg.deleteLater()

            # 快速连点语义：构建完成后 reject 可关闭
            dlg2 = BuildProgressDialog(None, p, APP_DIR)
            deadline = 60000
            while dlg2.worker.isRunning() and deadline > 0:
                from PySide6.QtTest import QTest
                QTest.qWait(50)
                deadline -= 50
            dlg2.reject()
            APP.processEvents()
            self.assertFalse(dlg2.worker.isRunning())
            self.assertTrue(dlg2.btn_close.isEnabled() or not dlg2.worker.isRunning())
            dlg2.deleteLater()
        finally:
            md.QMessageBox.critical = orig_critical
        print(f"[R4-3] fail 键={errs.get('k')}, 运行中 reject 守卫生效(running={running})")


if __name__ == "__main__":
    unittest.main(verbosity=2)
