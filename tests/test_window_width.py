# -*- coding: utf-8 -*-
"""窗口最小宽度回归：9 个页签必须在标签栏一行内全部可见。

根因：构造期 QTabBar.sizeHint() 未按最终字体结算（实测 701px），
show 后实际需要 764px，差 63px 会把末页签「配置脚本」挤进滚动箭头。
修复：字体度量兜底 + 事件循环首帧精确重算。
"""
import os
import shutil
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = ROOT  # 仓库根（3rdParty / Icon / Settings.ini 均在仓库内）
sys.path.insert(0, ROOT)

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.settings import Settings  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402

APP = QApplication.instance() or QApplication(sys.argv)
FIX_INI = os.path.join(ROOT, "tests", "fixtures", "Settings.ini")


def test_all_nine_tabs_visible_after_show(tmp_path):
    ini = tmp_path / "Settings.ini"
    shutil.copyfile(FIX_INI, ini)
    win = MainWindow(APP_DIR, Settings(str(ini)))
    try:
        win.show()
        APP.processEvents()  # 触发首帧延迟重算（字体结算后）
        bar = win.tabwidget.tabBar()
        assert bar.count() == 9
        assert win.minimumWidth() >= bar.sizeHint().width(), (
            "最小宽 %d < 标签栏所需 %d"
            % (win.minimumWidth(), bar.sizeHint().width())
        )
        last_right = bar.tabRect(bar.count() - 1).right()
        assert last_right <= bar.width(), (
            "末页签 right=%d > 标签栏宽 %d（被滚动箭头隐藏）"
            % (last_right, bar.width())
        )
    finally:
        win.close()
        win.deleteLater()
