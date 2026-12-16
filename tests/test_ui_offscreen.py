# -*- coding: utf-8 -*-
"""离屏 UI 冒烟测试（QT_QPA_PLATFORM=offscreen）：
9 标签页装配、collect_all、输出页联动、真实 Settings.ini 预置往返、语言切换。

运行：python tests/test_ui_offscreen.py
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = ROOT  # 仓库根（3rdParty / Icon / Settings.ini 均在仓库内）
sys.path.insert(0, ROOT)

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.config_builder import SFXProject  # noqa: E402
from app.language import TR  # noqa: E402
from app.settings import Settings  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402

REAL_INI = os.path.join(APP_DIR, "Settings.ini")
FAILED = []


def check(name, cond, detail=""):
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {name}" + (f"  {detail}" if detail else ""))
    if not cond:
        FAILED.append(name)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    settings = Settings(REAL_INI)  # 只读使用，不回写真实 ini

    # 1. 主窗口装配
    win = MainWindow(app_dir=APP_DIR, settings=settings)
    win.show()
    check("MainWindow 创建", win.tabwidget.count() == 9,
          f"标签数={win.tabwidget.count()}")

    # 2. 逐个 tab 切换 + collect_all 不抛异常
    try:
        for i in range(win.tabwidget.count()):
            win.tabwidget.setCurrentIndex(i)
            win.collect_all()
        check("9 标签页 setCurrentIndex + collect_all", True)
    except Exception as exc:
        check("9 标签页 setCurrentIndex + collect_all", False, repr(exc))

    # 3. 修改 TabMain.install_path → 输出页联动更新
    win.tab_main.chk_temp.setChecked(False)
    win.tab_main.inp_path.setText("C:\\QA_Install_Path")
    text = win.tab_output.text.toPlainText()
    check("install_path 修改联动输出页",
          'InstallPath="C:\\\\QA_Install_Path"' in text,
          text.replace("\n", " | ")[:120])
    check("dirty 标记", win.dirty is True)

    # 4. 真实 Settings.ini 预置往返（load_presets → 写入 project → apply_all）
    presets = settings.load_presets()
    check("预置数量=2", len(presets) == 2, str([p.get("Name") for p in presets]))
    p1 = presets[0]
    win.project.begin_prompt = p1["BeginPrompt"]
    win.project.finish_message = p1["FinishMessage"]
    win.project.win_title = p1["Title"]
    win.apply_all()
    text2 = win.tab_output.text.toPlainText()
    check("预置写入 project 后输出页生效",
          f'Title="{p1["Title"]}"' in text2 and
          f'BeginPrompt="{p1["BeginPrompt"]}"' in text2 and
          f'FinishMessage="{p1["FinishMessage"]}"' in text2,
          text2.replace("\n", " | ")[:160])
    # MRU（只读）
    mru = settings.load_mru()
    check("MRU 5 条读取", len(mru) == 5 and
          any('\u4e00' <= ch <= '\u9fff' for ch in mru[0]))

    # 5. 语言切换
    TR.set_lang("en")
    check("TR.set_lang(en) 关键键英文",
          TR("tab_main") == "General" and TR("tb_makesfx") == "Create SFX"
          and TR("tab_output") == "Config Script",
          f'{TR("tab_main")}/{TR("tb_makesfx")}/{TR("tab_output")}')
    TR.set_lang("zh")
    check("TR.set_lang(zh) 回中文",
          TR("tab_main") == "基本设置" and TR("tb_makesfx") == "生成自解压文件")

    # 结束：不触发 closeEvent（避免写回真实 Settings.ini）
    print("\n结果：", "全部通过" if not FAILED else f"{len(FAILED)} 项失败: {FAILED}")
    sys.exit(0 if not FAILED else 1)


if __name__ == "__main__":
    main()
