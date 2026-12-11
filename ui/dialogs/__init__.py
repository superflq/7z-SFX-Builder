"""二级对话框包：统一导出全部对话框类。"""
from ui.dialogs.entry_dialogs import DeleteDialog, EnvDialog, PrefixDialog, RunDialog, ShortcutDialog
from ui.dialogs.version_dialog import VersionInfoDialog
from ui.dialogs.sfx_options_dialog import SfxOptionsDialog
from ui.dialogs.guiflags_dialog import GuiFlagsDialog
from ui.dialogs.preset_dialog import PresetManagerDialog
from ui.dialogs.options_dialog import OptionsDialog
from ui.dialogs.misc_dialogs import AboutDialog, BuildProgressDialog, BuildWorker

__all__ = [
    "RunDialog", "DeleteDialog", "ShortcutDialog", "EnvDialog", "PrefixDialog",
    "VersionInfoDialog", "SfxOptionsDialog", "GuiFlagsDialog",
    "PresetManagerDialog", "OptionsDialog", "AboutDialog",
    "BuildProgressDialog", "BuildWorker",
]
