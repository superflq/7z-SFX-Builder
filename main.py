"""7z SFX Builder（Python 版）程序入口。

app_dir 约定：main.py 位于 <7z SFX Builder>/7zSFXBuilderPy/ 下，
其上级目录即含 3rdParty 与 Settings.ini 的程序目录。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication

from app.language import TR
from app.settings import Settings
from ui.main_window import MainWindow
from ui.theme import QSS


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    settings = Settings(os.path.join(APP_DIR, "Settings.ini"))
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
