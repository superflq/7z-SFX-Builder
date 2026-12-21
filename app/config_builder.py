"""SFX 配置生成引擎（对应原版 _Update）。

生成 Oleg Scherbakov 修改版 7z SFX 模块所需的
`;!@Install@!UTF-8! ... ;!@InstallEnd@!` 配置文本，
以及 7zSFXBuilder_* 附加行（用于本工具保存工程信息）。
"""
from __future__ import annotations

from dataclasses import dataclass, field

CFG_HEADER = ";!@Install@!UTF-8!"
CFG_FOOTER = ";!@InstallEnd@!"


@dataclass
class RunEntry:
    """运行条目：RunProgram / AutoInstall / ExecuteFile。"""
    param: str = "RunProgram"      # RunProgram | RunProgramN | AutoInstall | AutoInstallN | ExecuteFile
    prefix: str = ""               # 如 fm20: / hidcon: / nowait: 组合
    file: str = ""
    command: str = ""
    quote: bool = True             # True -> \"file\"


@dataclass
class DeleteEntry:
    param: str = "Delete"          # Delete | DeleteN
    path: str = ""
    quote: bool = True


@dataclass
class ShortcutEntry:
    """快捷方式条目（10 列）。"""
    param: str = "Shortcut"        # Shortcut | ShortcutN
    position: str = "Du"           # D/S/P/Q + u/a（创建位置+目标用户）
    source: str = ""
    command: str = ""
    target: str = ""
    desc: str = ""
    name: str = ""
    workdir: str = ""
    iconfile: str = ""
    iconindex: str = ""


@dataclass
class EnvEntry:
    name: str = ""
    value: str = ""


@dataclass
class VersionInfo:
    file_version: str = ""
    company_name: str = ""
    comments: str = ""
    file_description: str = ""
    product_version: str = ""
    product_name: str = ""
    legal_copyright: str = ""
    legal_trademarks: str = ""
    internal_name: str = ""
    original_file_name: str = ""
    special_build: str = ""
    private_build: str = ""

    def is_empty(self) -> bool:
        return not any(
            [self.file_version, self.company_name, self.comments, self.file_description,
             self.product_version, self.product_name, self.legal_copyright,
             self.legal_trademarks, self.internal_name, self.original_file_name,
             self.special_build, self.private_build]
        )

    def keys(self):
        return {
            "7zSFXBuilder_Res_FileVersion": self.file_version,
            "7zSFXBuilder_Res_CompanyName": self.company_name,
            "7zSFXBuilder_Res_Comments": self.comments,
            "7zSFXBuilder_Res_FileDescription": self.file_description,
            "7zSFXBuilder_Res_ProductVersion": self.product_version,
            "7zSFXBuilder_Res_ProductName": self.product_name,
            "7zSFXBuilder_Res_LegalCopyright": self.legal_copyright,
            "7zSFXBuilder_Res_LegalTrademarks": self.legal_trademarks,
            "7zSFXBuilder_Res_InternalName": self.internal_name,
            "7zSFXBuilder_Res_OriginalFileName": self.original_file_name,
            "7zSFXBuilder_Res_SpecialBuild": self.special_build,
            "7zSFXBuilder_Res_PrivateBuild": self.private_build,
        }

    def res_keys(self):
        """写入 RT_VERSION 资源用的标准 StringFileInfo 键名。

        keys() 的 7zSFXBuilder_Res_* 前缀键名仅用于配置附加行（原版格式兼容）；
        版本资源必须使用标准键名（FileVersion/CompanyName/...），
        version.dll 与资源管理器只按标准键名检索，前缀键名会导致详细信息页为空。
        """
        return {
            "FileVersion": self.file_version,
            "CompanyName": self.company_name,
            "Comments": self.comments,
            "FileDescription": self.file_description,
            "ProductVersion": self.product_version,
            "ProductName": self.product_name,
            "LegalCopyright": self.legal_copyright,
            "LegalTrademarks": self.legal_trademarks,
            "InternalName": self.internal_name,
            "OriginalFileName": self.original_file_name,
            "SpecialBuild": self.special_build,
            "PrivateBuild": self.private_build,
        }


@dataclass
class SFXProject:
    """完整的 SFX 工程状态（UI <-> 引擎 的数据桥梁）。"""
    # ---- 主菜单页 ----
    overwrite_mode: int = 0          # 0=全部 1=跳过已有 2=仅替换旧
    skip_locked: bool = False        # OverwriteMode +8
    install_mode: int = 0            # GUIMode 0/1/2
    install_path: str = ""
    temp_mode: bool = True           # 临时模式（InstallPath 为空）
    gui_flags: str = ""
    misc_flags: str = ""
    self_delete: bool = False
    bpt_enabled: bool = False
    bpt: int = 0
    xdw_enabled: bool = False
    xdw: int = 0
    xpw_enabled: bool = False
    xpw: int = 0
    vns_enabled: bool = False
    vns: int = 0
    # ---- 标题\文本页 ----
    win_title: str = ""
    xpath_title: str = ""
    extract_title: str = ""
    error_title: str = ""
    warn_title: str = ""
    pwd_title: str = ""
    pwd_text: str = ""
    extract_cancel_text: str = ""
    # ---- 对话框页 ----
    begin_prompt: str = ""
    extract_path_text: str = ""
    extract_dialog_text: str = ""
    cancel_prompt: str = ""
    finish_message: str = ""
    help_text: str = ""
    # ---- 列表 ----
    run_entries: list = field(default_factory=list)       # RunEntry
    delete_entries: list = field(default_factory=list)    # DeleteEntry
    shortcut_entries: list = field(default_factory=list)  # ShortcutEntry
    env_entries: list = field(default_factory=list)       # EnvEntry
    # ---- 高级指令（26.06 对齐）----
    directory: str = ""              # Directory：RunProgram 的工作目录（仅第一条生效）
    progress: str = ""               # Progress："yes"/"no"（"no" 等同 GUIMode=2，被 GUIMode 覆盖）
    exec_onload_entries: list = field(default_factory=list)  # ExecuteOnLoad（SFX 启动即执行）
    preextract_entries: list = field(default_factory=list)   # PreExtract / PreExtractX（解压前执行）
    mask_include: list = field(default_factory=list)         # ExtractMaskInclude 掩码
    mask_exclude: list = field(default_factory=list)         # ExtractMaskExclude 掩码
    # ---- 自解压文件页 ----
    use_ext_cfg: bool = False
    ext_cfg_file: str = ""
    archive: str = ""
    archive_checked: bool = True
    sfx_module: str = ""
    module_checked: bool = True
    sfx_name: str = ""
    name_checked: bool = True
    sfx_icon: str = ""
    icon_checked: bool = True
    use_default_module: bool = True
    default_module: str = "7zsd_LZMA2"
    use_upx: bool = False
    upx_commands: str = "--best --all-methods"
    include_version: bool = False
    version_info: VersionInfo = field(default_factory=VersionInfo)
    files_to_archive: list = field(default_factory=list)  # 待打包文件
    # ---- 7-Zip 压缩选项 ----
    sz_level: str = "Ultra"        # Store/Fastest/Fast/Normal/Maximum/Ultra
    sz_method: str = "LZMA2"       # LZMA/LZMA2/PPMd/BZip2/Deflate64...
    sz_dict: str = "64 MB"
    sz_block: str = "Solid"
    # 自定义 7z.exe 路径（选项对话框可改）；空 = 使用随包 3rdParty/7z.exe
    custom_7z_path: str = ""
    # 自定义 upx.exe 路径（自解压文件选项/程序选项可改）；空 = 随包 3rdParty/UPX/upx.exe
    custom_upx_path: str = ""


def _esc(s: str) -> str:
    """转义配置值中的特殊字符（路径分隔与引号）。"""
    return s.replace("/", "\\\\") if s else s


def format_path_data(value: str) -> str:
    """对应原版 _FormatPathData：正斜杠转双反斜杠（保留转义序列）。"""
    if not value:
        return value
    out = value.replace("\\\\", "\x00").replace("\\", "\x01")
    out = out.replace("/", "\\\\").replace("\x01", "\\\\").replace("\x00", "\\\\")
    return out


def format_run_line(e: RunEntry) -> str:
    """生成 RunProgram/AutoInstall 行。"""
    if e.param == "ExecuteFile":
        return f'ExecuteFile="{format_path_data(e.file)}"\nExecuteParameters="{e.command}"'
    q0, q1 = ('\\"', '\\"') if e.quote else ("", "")
    if e.command:
        q1 = ('\\" ' if e.quote else " ")
    value = f"{e.prefix}{q0}{format_path_data(e.file)}{q1}{e.command}"
    return f'{e.param}="{value}"'


def format_delete_line(e: DeleteEntry) -> str:
    if e.quote:
        return f'{e.param}=\\"{format_path_data(e.path)}\\"'
    return f'{e.param}="{format_path_data(e.path)}"'


def format_shortcut_line(e: ShortcutEntry) -> str:
    fields = [format_path_data(e.source), format_path_data(e.command), format_path_data(e.target),
              format_path_data(e.desc), format_path_data(e.name), format_path_data(e.workdir),
              format_path_data(e.iconfile), format_path_data(e.iconindex)]
    body = ",".join("{" + f + "}" for f in fields)
    return f'{e.param}="{e.position},{body}"'


def build_config(p: SFXProject, include_extra: bool = True):
    """生成配置文本。返回 (basic, full)：basic 为纯模块配置，full 含 7zSFXBuilder_* 行。"""
    main_lines: list[str] = []       # SetEnvironment / InstallPath / Title
    dlg_lines: list[str] = []
    flag_lines: list[str] = []       # GUIMode / GUIFlags / MiscFlags / OverwriteMode / SelfDelete
    title2_lines: list[str] = []
    exc_lines: list[str] = []
    run_lines: list[str] = []
    delete_lines: list[str] = []
    shortcut_lines: list[str] = []
    vns_lines: list[str] = []
    extra_lines: list[str] = []

    # ---------- 环境变量 ----------
    for e in p.env_entries:
        main_lines.append(f'SetEnvironment="{e.name}={e.value}"')

    # ---------- 解压路径 ----------
    if not p.temp_mode and p.install_path:
        main_lines.append(f'InstallPath="{format_path_data(p.install_path)}"')

    # ---------- Directory / Progress（26.06 对齐） ----------
    if p.directory:
        main_lines.append(f'Directory="{format_path_data(p.directory)}"')
    if p.progress:
        flag_lines.append(f'Progress="{p.progress}"')

    # ---------- Title ----------
    if p.win_title:
        main_lines.append(f'Title="{p.win_title}"')

    # ---------- 对话框文本 ----------
    gf = p.gui_flags
    bp, xpt = p.begin_prompt, p.extract_path_text
    # 对应原版：GUIFlags 含 64 时空文本用空格占位（模块行为需要）
    if "64" in gf:
        if bp == "":
            bp = " "
        if xpt == "":
            xpt = " "
    else:
        if bp == " ":
            bp = ""
        if "128" in gf:
            if xpt == "":
                xpt = " "
        elif xpt == " ":
            xpt = ""
    if bp:
        dlg_lines.append(f'BeginPrompt="{bp}"')
    if xpt:
        dlg_lines.append(f'ExtractPathText="{xpt}"')
    if p.extract_dialog_text:
        dlg_lines.append(f'ExtractDialogText="{p.extract_dialog_text}"')
    if p.cancel_prompt:
        dlg_lines.append(f'CancelPrompt="{p.cancel_prompt}"')
    if p.finish_message:
        dlg_lines.append(f'FinishMessage="{p.finish_message}"')
    if p.help_text:
        dlg_lines.append(f'HelpText="{p.help_text}"')
    if p.bpt_enabled and str(p.bpt).isdigit():
        dlg_lines.append(f'BeginPromptTimeout="{p.bpt}"')
    if p.xdw_enabled and str(p.xdw).isdigit():
        dlg_lines.append(f'ExtractDialogWidth="{p.xdw}"')
    if p.xpw_enabled and str(p.xpw).isdigit():
        dlg_lines.append(f'ExtractPathWidth="{p.xpw}"')

    # ---------- 模式 / 标志 ----------
    if p.install_mode != 0:
        flag_lines.append(f'GUIMode="{p.install_mode}"')
    if p.gui_flags:
        flag_lines.append(f'GUIFlags="{p.gui_flags}"')
    if p.misc_flags:
        flag_lines.append(f'MiscFlags="{p.misc_flags}"')
    # 原版 au3:1448-1450：带跳过锁定文件时以 "+8" 追加（1+8 / 2+8 / 8）
    if p.skip_locked:
        om = f"{p.overwrite_mode}+8" if p.overwrite_mode else "8"
    else:
        om = str(p.overwrite_mode)
    if om != "0":
        flag_lines.append(f'OverwriteMode="{om}"')
    if p.self_delete:
        flag_lines.append('SelfDelete="1"')

    # ---------- 标题（2~8） ----------
    if p.xpath_title:
        title2_lines.append(f'ExtractPathTitle="{p.xpath_title}"')
    if p.extract_title:
        title2_lines.append(f'ExtractTitle="{p.extract_title}"')
    if p.error_title:
        title2_lines.append(f'ErrorTitle="{p.error_title}"')
    if p.warn_title:
        title2_lines.append(f'WarningTitle="{p.warn_title}"')
    if p.pwd_title:
        title2_lines.append(f'PasswordTitle="{p.pwd_title}"')
    if p.pwd_text:
        title2_lines.append(f'PasswordText="{p.pwd_text}"')
    if p.extract_cancel_text:
        title2_lines.append(f'ExtractCancelText="{p.extract_cancel_text}"')

    # ---------- 运行 / 删除 / 快捷方式（ExecuteFile 独立提前，原版 $uEXC） ----------
    for e in p.exec_onload_entries:
        exc_lines.append(format_run_line(e))
    for e in p.preextract_entries:
        exc_lines.append(format_run_line(e))
    for m in p.mask_include:
        exc_lines.append(f'ExtractMaskInclude="{m}"')
    for m in p.mask_exclude:
        exc_lines.append(f'ExtractMaskExclude="{m}"')
    for e in p.run_entries:
        if e.param == "ExecuteFile":
            exc_lines.append(format_run_line(e))
        else:
            run_lines.append(format_run_line(e))
    for e in p.delete_entries:
        delete_lines.append(format_delete_line(e))
    for e in p.shortcut_entries:
        shortcut_lines.append(format_shortcut_line(e))

    # ---------- 分卷名称样式 ----------
    if p.vns_enabled and p.vns in (0, 1):
        vns_lines.append(f'VolumeNameStyle="{p.vns}"')

    # ---------- 附加行（工程信息） ----------
    if include_extra:
        if p.archive and p.archive_checked:
            extra_lines.append(f'7zSFXBuilder_7zArchive={p.archive}')
        if p.sfx_module and p.module_checked:
            extra_lines.append(f'7zSFXBuilder_SFXModule={p.sfx_module}')
        if p.sfx_name and p.name_checked:
            extra_lines.append(f'7zSFXBuilder_SFXName={p.sfx_name}')
        if p.sfx_icon and p.icon_checked:
            extra_lines.append(f'7zSFXBuilder_SFXIcon={p.sfx_icon}')
        if p.use_default_module:
            extra_lines.append(f'7zSFXBuilder_UseDefMod={p.default_module}')
        if p.use_upx:
            extra_lines.append(f'7zSFXBuilder_UPXCommands={p.upx_commands}')
        if p.include_version and p.version_info:
            for k, v in p.version_info.keys().items():
                extra_lines.append(f"{k}={v}")
        for i, f in enumerate(p.files_to_archive, start=1):
            extra_lines.append(f"7zSFXBuilder_SFXFile_{i}={f}")
        if p.files_to_archive:
            extra_lines.append(f"7zSFXBuilder_7Zip_Level={p.sz_level}")
            extra_lines.append(f"7zSFXBuilder_7Zip_Method={p.sz_method}")
            extra_lines.append(f"7zSFXBuilder_7Zip_Dictionary={p.sz_dict}")
            extra_lines.append(f"7zSFXBuilder_7Zip_BlockSize={p.sz_block}")

    # 严格按原版 _Update (au3:1614) 的拼接顺序：
    # $uENV & $uInstPath & $uTT[1] & $uDLG[0] & $uGM & $uGF & $uMF & $uOM
    # & $uSelfDel & $uTT[0] & $uEXC & $uRUN & $uDEL & $uSHC & $uVNS
    ordered_lines = (main_lines + dlg_lines + flag_lines + title2_lines +
                     exc_lines + run_lines + delete_lines + shortcut_lines + vns_lines)
    basic = CFG_HEADER
    for ln in ordered_lines:
        basic += "\n" + ln
    basic += "\n" + CFG_FOOTER
    full = basic + (("\n" + "\n".join(extra_lines)) if extra_lines else "")
    return basic, full


def detect_cfg_valid(text: str) -> bool:
    """对应原版 _CFG_Check：校验配置文件头尾标记。"""
    t = text.replace("\r\n", "\n")
    return CFG_HEADER in t and CFG_FOOTER in t
