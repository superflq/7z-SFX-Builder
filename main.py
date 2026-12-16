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
    """返回程序资源目录（含 3rdParty/ 与 Settings.ini）；实现移至 app.paths 共用。"""
    from app.paths import resolve_app_dir as _resolve
    return _resolve()


APP_DIR = resolve_app_dir()

# 命令行模式：--cli 走无界面构建（复用 core 层），不创建 QApplication。
# 必须在导入 Qt GUI 之前分流，frozen 窗口程序才能 AttachConsole 输出。
if "--cli" in sys.argv:
    from app.cli import main as _cli_main
    _cli_args = [a for a in sys.argv[1:] if a != "--cli"]
    sys.exit(_cli_main(_cli_args, app_dir=APP_DIR))

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.language import TR, install_qt_button_translator
from app.settings import Settings
from ui.main_window import MainWindow
from ui.theme import QSS


def resolve_app_icon() -> QIcon:
    """程序图标：优先从 exe 自身 PE 资源导出（onefile 发布包零依赖），
    失败时用系统 shell 图标，最后回退仓库 Icon/。"""
    import tempfile

    if getattr(sys, "frozen", False):
        try:
            from app import win_resources
            ico_path = os.path.join(tempfile.gettempdir(), "7zSFXBuilder_app.ico")
            if win_resources.extract_icon_ico(sys.executable, ico_path):
                icon = QIcon(ico_path)
                if not icon.isNull():
                    return icon
        except Exception:
            pass
        try:
            from PySide6.QtCore import QFileInfo
            from PySide6.QtGui import QFileIconProvider
            icon = QFileIconProvider().icon(QFileInfo(sys.executable))
            if not icon.isNull():
                return icon
        except Exception:
            pass
        return QIcon()
    for candidate in (
            os.path.join(os.path.dirname(APP_DIR), "Icon", "icon.ico"),
            os.path.join(APP_DIR, "Icon", "icon.ico"),
            os.path.join(APP_DIR, "Icon", "icon_256x256.ico")):
        if os.path.isfile(candidate):
            return QIcon(candidate)
    return QIcon()


def main() -> None:
    app = QApplication(sys.argv)
    # 窗口/任务栏图标：QIcon(exe 路径) 不会解析 PE 资源（只能读图像文件），
    # onefile 后曾因此全部失效——改为先导出 PE 图标再加载。
    app.setWindowIcon(resolve_app_icon())
    app.setStyle("Fusion")
    # 下拉框弹出列表主题化（QSS 对该视图不生效，用调色板方案）
    from ui.theme import install_combo_popup_theme
    install_combo_popup_theme(app)
    settings = Settings(os.path.join(APP_DIR, "Settings.ini"))
    # 便携化：仅 frozen 模式在 exe 同级生成默认 ini；源码模式绝不创建上级目录配置
    if getattr(sys, "frozen", False):
        settings.ensure_default()
    lang = settings.load_main()["lang"]
    TR.set_lang("zh" if lang != "English" else "en")
    # Qt 标准按钮（OK/Cancel/Save/Yes/No…）中文化：跟随界面语言
    install_qt_button_translator(app)
    app.setStyleSheet(QSS)
    win = MainWindow(app_dir=APP_DIR, settings=settings)
    x, y = settings.load_main()["win_pos"]
    win.move(x, y)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
