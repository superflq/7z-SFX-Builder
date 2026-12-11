"""7z SFX Builder（Python 版）程序入口。

app_dir 约定：
- 源码模式：main.py 位于 <程序目录>/7zSFXBuilderPy/ 下，资源传统上位于其上级目录；
  若为裸仓库检出（上级无 3rdParty），回退到仓库根——3rdParty/ 与 Icon/ 已随仓库入库。
- PyInstaller frozen 模式：资源与 exe 同级，取 sys.executable 所在目录。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def resolve_app_dir() -> str:
    """返回程序资源目录（含 3rdParty/ 与 Settings.ini）。

    frozen 模式使用 exe 所在目录，使发布包中 3rdParty/ 与 Icon/ 与 exe 同级即可工作；
    源码模式优先沿用上级目录的历史布局，缺少资源时回退到仓库根（CI / 裸克隆场景）。
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    source_root = os.path.dirname(os.path.abspath(__file__))
    parent_dir = os.path.dirname(source_root)
    if os.path.isdir(os.path.join(parent_dir, "3rdParty")):
        return parent_dir
    return source_root


APP_DIR = resolve_app_dir()

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.language import TR
from app.settings import Settings
from ui.main_window import MainWindow
from ui.theme import QSS


def main() -> None:
    app = QApplication(sys.argv)
    # 窗口图标内置化：frozen 模式直接从 exe 自身读取（--icon 已嵌入 PE 资源），
    # 发布包无需携带 Icon/ 目录；源码模式回退到仓库 Icon/icon.ico。
    if getattr(sys, "frozen", False):
        app.setWindowIcon(QIcon(sys.executable))
    else:
        app.setWindowIcon(QIcon(os.path.join(APP_DIR, "Icon", "icon.ico")))
    app.setStyle("Fusion")
    settings = Settings(os.path.join(APP_DIR, "Settings.ini"))
    # 便携化：仅 frozen 模式在 exe 同级生成默认 ini；源码模式绝不创建上级目录配置
    if getattr(sys, "frozen", False):
        settings.ensure_default()
    lang = settings.load_main()["lang"]
    TR.set_lang("zh" if lang != "English" else "en")
    app.setStyleSheet(QSS)
    win = MainWindow(app_dir=APP_DIR, settings=settings)
    x, y = settings.load_main()["win_pos"]
    win.move(x, y)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
