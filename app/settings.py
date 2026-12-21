"""Settings.ini 管理（兼容原版格式）：程序设置、历史文件、预置、GUIFlags 配置档案。"""
from __future__ import annotations

import configparser
import dataclasses
import os
import sys

from .config_builder import SFXProject, VersionInfo

PRESET_FIELDS = ["Name", "Title", "ExtractPathTitle", "ExtractTitle", "ExtractCancelText",
                 "BeginPrompt", "ExtractPathText", "ExtractDialogText", "CancelPrompt",
                 "FinishMessage"]

# 预置版本信息的字段（与 VersionInfo 数据类保持同构，存于 [VersionPreset] 节）
VERSION_PRESET_FIELDS = [f.name for f in dataclasses.fields(VersionInfo)]

# 预置版本信息默认值：本软件自身信息（用户在预置编辑器中保存后以其为准）。
# 只预置与具体产物无关的身份字段；FileVersion/OriginalFileName 等按
# 目标 exe 自动补全，避免预置值覆盖每个成品应有的独立信息。
DEFAULT_VERSION_PRESET = {
    "file_description": "7z SFX Builder",
    "product_name": "7z SFX Builder",
    "company_name": "by ICE.Q",
    "legal_copyright": "Copyright © 2026 by ICE.Q",
}


class Settings:
    def __init__(self, ini_path: str):
        self.path = ini_path
        self.encoding = "utf-8"  # 原版 ini 可能为 ANSI/GBK，读取失败时回退
        self.cp = configparser.ConfigParser(interpolation=None)
        self.cp.optionxform = str  # 保留键大小写
        if os.path.isfile(ini_path):
            try:
                self.cp.read(ini_path, encoding="utf-8-sig")
            except UnicodeDecodeError:
                self.encoding = "gb18030"
                try:
                    self.cp.read(ini_path, encoding=self.encoding)
                except (configparser.Error, UnicodeDecodeError):
                    pass
            except configparser.Error:
                pass
        if not self.cp.has_section("Main"):
            self.cp.add_section("Main")
        if not self.cp.has_section("7-Zip"):
            self.cp.add_section("7-Zip")

    # ---------- 基础 ----------
    def get(self, section, key, fallback=""):
        try:
            return self.cp.get(section, key, fallback=fallback)
        except configparser.Error:
            return fallback

    def set(self, section, key, value):
        if not self.cp.has_section(section):
            self.cp.add_section(section)
        self.cp.set(section, key, str(value))

    def save(self):
        with open(self.path, "w", encoding=self.encoding) as f:
            self.cp.write(f, space_around_delimiters=False)

    def ensure_default(self) -> bool:
        """ini 不存在时生成一份 Py 版默认配置；已存在则绝不覆盖。

        返回 True 表示本次新建，False 表示文件已存在（未改动）。
        默认配置不含任何绝对路径：7z.exe 由 SFXBuilder 按 app_dir/3rdParty 解析；
        MRU / 预置 / GuiFlags 均留空。编码沿用 self.encoding（新建时为 UTF-8 无 BOM），
        gb18030 回退读取逻辑保持不变，用户手动放入的原版 ini 仍可正常读取。
        """
        if os.path.isfile(self.path):
            return False
        parent = os.path.dirname(os.path.abspath(self.path))
        if parent and not os.path.isdir(parent):
            os.makedirs(parent, exist_ok=True)
        self.set("Main", "XPos", 100)
        self.set("Main", "YPos", 100)
        self.set("Main", "UseUPX", 0)
        self.set("Main", "UPXCommands", "--best --all-methods")
        self.set("Main", "UseDefaultSFXMod", 1)
        self.set("Main", "DefaultSFXMod", "7zsd_LZMA2")
        self.set("Main", "AutoSelectModule", 0)
        self.set("Main", "IgnoreEmptyVersData", 1)
        self.set("Main", "AutoDetermineSFXPath", 1)
        self.set("Main", "OverwriteSFX", 1)
        self.set("Main", "Lang", "Chinese")
        self.set("7-Zip", "Path", "")
        self.set("7-Zip", "UPXPath", "")
        self.set("7-Zip", "Level", "Ultra")
        self.set("7-Zip", "Method", "LZMA2")
        self.set("7-Zip", "Dictionary", "64 MB")
        self.set("7-Zip", "BlockSize", "Solid")
        self.save()
        return True

    # ---------- 程序设置 ----------
    def load_main(self):
        m = self.cp["Main"] if self.cp.has_section("Main") else {}
        win_pos = (int(self.get("Main", "XPos", "100") or 100),
                   int(self.get("Main", "YPos", "100") or 100))
        return {
            "win_pos": win_pos,
            "use_upx": self.get("Main", "UseUPX", "0") == "1",
            "upx_commands": self.get("Main", "UPXCommands", "--best --all-methods"),
            "use_default_mod": self.get("Main", "UseDefaultSFXMod", "1") == "1",
            "default_module": self.get("Main", "DefaultSFXMod", "7zsd_LZMA2"),
            "auto_select_module": self.get("Main", "AutoSelectModule", "0") == "1",
            "ignore_empty_vers": self.get("Main", "IgnoreEmptyVersData", "1") == "1",
            "auto_sfx_path": self.get("Main", "AutoDetermineSFXPath", "1") == "1",
            "overwrite_sfx": self.get("Main", "OverwriteSFX", "0") == "1",
            "lang": self.get("Main", "Lang", "Chinese"),
            "7z_path": self.get("7-Zip", "Path", ""),
            "upx_path": self.get("7-Zip", "UPXPath", ""),
            "sz_level": self.get("7-Zip", "Level", "Ultra"),
            "sz_method": self.get("7-Zip", "Method", "LZMA2"),
            "sz_dict": self.get("7-Zip", "Dictionary", "64 MB"),
            "sz_block": self.get("7-Zip", "BlockSize", "Solid"),
        }

    def save_main(self, opts: dict):
        self.set("Main", "XPos", opts.get("x", 100))
        self.set("Main", "YPos", opts.get("y", 100))
        self.set("Main", "UseUPX", 1 if opts.get("use_upx") else 0)
        self.set("Main", "UPXCommands", opts.get("upx_commands", ""))
        self.set("Main", "UseDefaultSFXMod", 1 if opts.get("use_default_mod") else 0)
        self.set("Main", "DefaultSFXMod", opts.get("default_module", ""))
        self.set("Main", "AutoSelectModule", 1 if opts.get("auto_select_module") else 0)
        self.set("Main", "IgnoreEmptyVersData", 1 if opts.get("ignore_empty_vers") else 0)
        self.set("Main", "AutoDetermineSFXPath", 1 if opts.get("auto_sfx_path") else 0)
        self.set("Main", "OverwriteSFX", 1 if opts.get("overwrite_sfx") else 0)
        self.set("Main", "Lang", opts.get("lang", "Chinese"))
        self.set("7-Zip", "Path", opts.get("7z_path", ""))
        self.set("7-Zip", "UPXPath", opts.get("upx_path", ""))
        self.set("7-Zip", "Level", opts.get("sz_level", "Ultra"))
        self.set("7-Zip", "Method", opts.get("sz_method", "LZMA2"))
        self.set("7-Zip", "Dictionary", opts.get("sz_dict", "64 MB"))
        self.set("7-Zip", "BlockSize", opts.get("sz_block", "Solid"))
        self.save()

    # ---------- 历史文件 ----------
    def load_mru(self):
        items = []
        for i in range(1, 6):
            v = self.get("MRUList", str(i), "")
            if v:
                items.append(v)
        return items

    def save_mru(self, items):
        if not self.cp.has_section("MRUList"):
            self.cp.add_section("MRUList")
        self.cp.remove_section("MRUList")
        self.cp.add_section("MRUList")
        for i, v in enumerate(items[:5], start=1):
            self.cp.set("MRUList", str(i), v)
        self.save()

    # ---------- 预置 ----------
    def load_presets(self):
        presets = []
        for section in self.cp.sections():
            if section.startswith("Preset_"):
                d = {k: self.get(section, k, "") for k in PRESET_FIELDS}
                d["_section"] = section
                presets.append(d)
        presets.sort(key=lambda d: d["_section"])
        return presets

    def save_presets(self, presets):
        for section in [s for s in self.cp.sections() if s.startswith("Preset_")]:
            self.cp.remove_section(section)
        for i, d in enumerate(presets, start=1):
            sec = f"Preset_{i}"
            self.cp.add_section(sec)
            for k in PRESET_FIELDS:
                self.cp.set(sec, k, d.get(k, ""))
        self.save()

    # ---------- 预置版本信息（Py 版扩展，存于 [VersionPreset] 节） ----------
    def load_version_preset(self) -> VersionInfo:
        """读取预置版本信息；[VersionPreset] 节不存在时返回本软件默认预置。

        节不存在 = 用户从未配置过，注入软件默认预置；节一旦存在（含全部
        清空的情况），完全按保存值返回——这样用户清空默认预置后不会被
        再次注入。
        """
        vi = VersionInfo()
        if self.cp.has_section("VersionPreset"):
            values = {name: self.get("VersionPreset", name, "")
                      for name in VERSION_PRESET_FIELDS}
        else:
            values = {**{n: "" for n in VERSION_PRESET_FIELDS},
                      **DEFAULT_VERSION_PRESET}
        for name in VERSION_PRESET_FIELDS:
            setattr(vi, name, values[name])
        return vi

    def save_version_preset(self, vi: VersionInfo) -> None:
        """保存预置版本信息（空字段同样写出，表示"该项不预置"）。"""
        for name in VERSION_PRESET_FIELDS:
            self.set("VersionPreset", name, getattr(vi, name))
        self.save()

    # ---------- GUIFlags 档案 ----------
    def load_gmflags(self):
        """读取原版 [GuiFlags] 节的全部数字键（1=..., 2=...），按数字排序。"""
        pairs = []
        if self.cp.has_section("GuiFlags"):
            for key, value in self.cp.items("GuiFlags"):
                if key.isdigit() and value:
                    pairs.append((int(key), value))
        # 兼容 Py 版旧格式 [GuiFlags_2] Data=... （迁移读取，不再写出）
        for section in self.cp.sections():
            if section.startswith("GuiFlags_") and section[9:].isdigit():
                value = self.get(section, "Data", "")
                if value:
                    pairs.append((1000 + int(section[9:]), value))
        pairs.sort(key=lambda item: item[0])
        return [value for _, value in pairs]

    def save_gmflags(self, items):
        """按原版格式写回单节 [GuiFlags] 的 1=..., 2=... 键。"""
        for section in [s for s in self.cp.sections() if s.startswith("GuiFlags")]:
            self.cp.remove_section(section)
        self.cp.add_section("GuiFlags")
        for i, value in enumerate(items, start=1):
            if value:
                self.cp.set("GuiFlags", str(i), value)
        self.save()

    def apply_7zip_options(self, project: SFXProject, opts: dict):
        project.sz_level = opts.get("sz_level", "Ultra")
        project.sz_method = opts.get("sz_method", "LZMA2")
        project.sz_dict = opts.get("sz_dict", "64 MB")
        project.sz_block = opts.get("sz_block", "Solid")
