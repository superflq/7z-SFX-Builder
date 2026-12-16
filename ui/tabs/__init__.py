"""九个标签页（按页拆分）：
- base.py          BaseTab 抽象 + ListTabBase 列表页基类
- main_tab.py      主菜单
- titletext_tab.py 标题\\文本
- dialogs_tab.py   对话框（含 DIALOG_FIELDS）
- list_tabs.py     运行 / 删除 / 快捷方式 / 环境设置
- output_tab.py    配置脚本输出
- sfx_tab.py       自解压文件总览

对外保持 `from ui.tabs import TabXxx` 的旧导入路径兼容。
"""
from ui.tabs.base import BaseTab, ListTabBase
from ui.tabs.dialogs_tab import DIALOG_FIELDS, TabDialogs
from ui.tabs.list_tabs import TabDelete, TabEnv, TabRun, TabShortcuts
from ui.tabs.main_tab import TabMain
from ui.tabs.output_tab import TabOutput
from ui.tabs.sfx_tab import TabSfxFile
from ui.tabs.titletext_tab import TabTitleText

__all__ = [
    "BaseTab", "ListTabBase", "DIALOG_FIELDS",
    "TabMain", "TabTitleText", "TabDialogs", "TabRun", "TabDelete",
    "TabShortcuts", "TabEnv", "TabOutput", "TabSfxFile",
]
