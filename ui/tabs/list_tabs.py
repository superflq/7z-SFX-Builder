"""四个列表页：运行 / 删除 / 快捷方式 / 环境设置（共用 ListTabBase）。"""
from __future__ import annotations

from app.config_builder import DeleteEntry, EnvEntry, RunEntry, ShortcutEntry
from ui.tabs.base import ListTabBase, _quote_item


class TabRun(ListTabBase):
    columns = [("col_param", None), ("col_prefix", None), ("col_file", None),
               ("col_command", None), ("col_quote", None)]
    entry_title_add = "run_title"
    entry_title_edit = "run_title_edit"

    def entries(self):
        return self._project.run_entries if self._project else []

    def make_item(self, e: RunEntry):
        return [e.param, e.prefix, e.file, e.command,
                _quote_item(e.quote)]

    def create_dialog(self, entry):
        from ui.dialogs.entry_dialogs import RunDialog
        return RunDialog.get_entry(self, entry)


class TabDelete(ListTabBase):
    columns = [("col_param", None), ("col_path", None), ("col_quote", None)]
    entry_title_add = "del_title"
    entry_title_edit = "del_title_edit"

    def entries(self):
        return self._project.delete_entries if self._project else []

    def make_item(self, e: DeleteEntry):
        return [e.param, e.path, _quote_item(e.quote)]

    def create_dialog(self, entry):
        from ui.dialogs.entry_dialogs import DeleteDialog
        return DeleteDialog.get_entry(self, entry)


class TabShortcuts(ListTabBase):
    columns = [("col_param", None), ("col_position", None), ("col_source", None),
               ("col_command", None), ("col_target", None), ("col_desc", None),
               ("col_name", None), ("col_workdir", None), ("col_iconfile", None),
               ("col_iconindex", None)]
    entry_title_add = "shc_title"
    entry_title_edit = "shc_title_edit"

    def entries(self):
        return self._project.shortcut_entries if self._project else []

    def make_item(self, e: ShortcutEntry):
        return [e.param, e.position, e.source, e.command, e.target, e.desc,
                e.name, e.workdir, e.iconfile, e.iconindex]

    def create_dialog(self, entry):
        from ui.dialogs.entry_dialogs import ShortcutDialog
        return ShortcutDialog.get_entry(self, entry)


class TabEnv(ListTabBase):
    columns = [("col_name", None), ("col_value", None)]
    entry_title_add = "env_title"
    entry_title_edit = "env_title_edit"

    def entries(self):
        return self._project.env_entries if self._project else []

    def make_item(self, e: EnvEntry):
        return [e.name, e.value]

    def create_dialog(self, entry):
        from ui.dialogs.entry_dialogs import EnvDialog
        return EnvDialog.get_entry(self, entry)
