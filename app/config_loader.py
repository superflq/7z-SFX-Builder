"""配置文件解析引擎（对应原版 _CFG_Load）。

将 `;!@Install@!UTF-8! ... ;!@InstallEnd@!` 配置及 7zSFXBuilder_* 附加行
解析回 SFXProject 对象，实现配置文件往返（保存/打开）。
"""
from __future__ import annotations

import re

from .config_builder import (
    CFG_FOOTER, CFG_HEADER, DeleteEntry, EnvEntry, RunEntry, ShortcutEntry,
    SFXProject, VersionInfo, detect_cfg_valid, format_path_data,
)

RUN_PREFIXES = ("forcenowait", "hidcon", "nowait", "waitall", "runas", "x64", "x86")


def _strip_quotes(value: str) -> str:
    """去除首尾成对引号。"""
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        return value[1:-1]
    return value


def _parse_key_line(line: str):
    """解析 Key="value" 行，处理转义引号与多行值起点。返回 (key, raw_value) 或 None。"""
    m = re.match(r'^([A-Za-z0-9_]+)=', line)
    if not m:
        return None
    key = m.group(1)
    rest = line[m.end():]
    return key, rest


def _is_line_complete(value: str) -> bool:
    """值行是否结束：未转义的 " 收尾，或以成对的转义引号 \\" 收尾。

    原版Delete/RunProgram 常量值形如 Delete=\\"path\\"，若只按
    "未转义引号" 判断会把下一行误吞进多行字符串。
    """
    if value.endswith('\\"'):
        return value.count('\\"') >= 2
    return value.endswith('"') and not value.endswith('\\"')


def _collect_multiline(lines, i, rest):
    """收集可能跨行的字符串值。返回 (value_lines, next_i)。"""
    if _is_line_complete(rest):
        return [rest], i + 1
    collected = [rest]
    j = i + 1
    while j < len(lines):
        collected.append(lines[j])
        if _is_line_complete(lines[j]):
            return collected, j + 1
        j += 1
    return collected, j


def _join_value(parts):
    text = "\n".join(parts)
    return _strip_quotes(text)


def parse_run_prefix(value: str):
    """解析 RunProgram 值的前缀部分。返回 (prefix, remainder)。"""
    prefix = ""
    remainder = value
    if ":" in value:
        head, _, tail = value.rpartition(":")
        parts = head.split(":")
        valid = []
        ok = True
        for p in parts:
            if p.startswith("fm") and p[2:].isdigit():
                valid.append("fm999:" if len(p) > 5 else p + ":")
            elif p.startswith("del") and p[3:].isdigit():
                valid.append("del0:" if len(p) > 4 else p + ":")
            elif p.startswith("shc") and p[3:].isdigit():
                valid.append("shc0:" if len(p) > 4 else p + ":")
            elif p in RUN_PREFIXES:
                valid.append(p + ":")
            else:
                ok = False
                break
        if ok and tail:
            prefix = "".join(valid)
            remainder = tail
    return prefix, remainder


def parse_run_value(value: str):
    """解析 RunProgram 值 -> RunEntry。"""
    prefix, rest = parse_run_prefix(value)
    e = RunEntry(prefix=prefix)
    if rest.startswith('\\"'):
        # \"file\" command
        if rest.count('\\"') >= 2 and '\\" ' in rest[2:]:
            end = rest.index('\\" ', 2)
            e.file = rest[2:end]
            e.command = rest[end + 3:]
            e.quote = True
        else:
            e.file = rest.strip('\\"')
            e.quote = True
    else:
        if " " in rest:
            e.file, e.command = rest.split(" ", 1)
        else:
            e.file = rest
        e.quote = False
    e.file = e.file.replace("\\\\", "\\")
    e.command = e.command.replace("\\\\", "\\")
    return e


def parse_delete_line(line: str):
    """解析 Delete 行 -> DeleteEntry。"""
    m = re.match(r'^(Delete[0-9]*)=(.*)$', line)
    if not m:
        return None
    e = DeleteEntry(param=m.group(1))
    val = m.group(2)
    if val.startswith('\\"') and val.endswith('\\"') and len(val) > 4:
        e.quote = True
        e.path = val[2:-2]
    elif val.startswith('"') and val.endswith('"') and len(val) >= 2:
        e.quote = False
        e.path = val[1:-1]
    else:
        e.quote = False
        e.path = val
    e.path = e.path.replace("\\\\", "\\")
    return e


def parse_shortcut_line(line: str):
    """解析 Shortcut 行 -> ShortcutEntry（支持值内嵌套 {} 宏，如 {{%Desktop}}）。"""
    m = re.match(r'^(Shortcut[0-9]*)="(.*)"$', line)
    if not m:
        return None
    body = m.group(2)
    first_brace = body.find("{")
    if first_brace < 0:
        return None
    e = ShortcutEntry(param=m.group(1))
    e.position = body[:first_brace].rstrip(",")
    # 按大括号深度切分 8 个字段，而非简单 count('{')（值内可能含 {%Desktop} 等宏）
    groups: list[str] = []
    depth = 0
    start = 0
    for i in range(first_brace, len(body)):
        ch = body[i]
        if ch == "{":
            if depth == 0:
                start = i + 1
            depth += 1
        elif ch == "}":
            if depth == 0:
                return None
            depth -= 1
            if depth == 0:
                groups.append(body[start:i])
    if len(groups) != 8:
        return None
    (e.source, e.command, e.target, e.desc, e.name, e.workdir, e.iconfile, e.iconindex) = \
        [g.replace("\\\\", "\\") for g in groups]
    return e


def parse_env_value(line: str):
    """解析 SetEnvironment="name=value"。"""
    m = re.match(r'^SetEnvironment="(.*)"$', line)
    if not m:
        return None
    body = m.group(1)
    # 变量名中可能含 '='，用最后一个独立的 '=' 分割（原版取第二个 '='）
    idx = body.find("=")
    idx2 = body.find("=", idx + 1)
    if idx2 != -1 and body[idx2 + 1: idx2 + 3] == '\\"':
        # 值为 \"...\" 形式
        name = body[:idx2]
        value = body[idx2 + 3:-2]
    else:
        name = body[:idx]
        value = body[idx + 1:]
    return EnvEntry(name=name, value=value.replace("\\\\", "\\"))


def parse_config(text: str, project: SFXProject | None = None) -> SFXProject:
    """解析配置文本到 SFXProject（不破坏未涉及的默认值）。"""
    p = project if project is not None else SFXProject()
    p.run_entries = []
    p.delete_entries = []
    p.shortcut_entries = []
    p.env_entries = []
    p.files_to_archive = []
    p.include_version = False
    p.version_info = VersionInfo()

    lines = text.replace("\r\n", "\n").split("\n")
    in_sfx_block = True  # 简化：整份文件逐行扫描（原版同样处理）
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if line.startswith(";") or not line.strip():
            i += 1
            continue
        parsed = _parse_key_line(line)
        if not parsed:
            i += 1
            continue
        key, rest = parsed
        # ---------- 多行字符串 ----------
        if key in ("BeginPrompt", "ExtractPathText", "ExtractDialogText", "CancelPrompt",
                   "FinishMessage", "HelpText", "Title"):
            parts, i = _collect_multiline(lines, i, rest)
            value = _join_value(parts)
            setattr(p, {
                "BeginPrompt": "begin_prompt", "ExtractPathText": "extract_path_text",
                "ExtractDialogText": "extract_dialog_text", "CancelPrompt": "cancel_prompt",
                "FinishMessage": "finish_message", "HelpText": "help_text",
                "Title": "win_title",
            }[key], value)
            continue
        # ---------- 单行 Key ----------
        # 7zSFXBuilder_* 附加行恒为单行（原版写入不带引号），
        # 不参与多行字符串收集，否则会吞掉后续所有行
        if _is_line_complete(rest) or key.startswith("7zSFXBuilder_"):
            value = _strip_quotes(rest)
        else:
            value = None
        if value is None:
            parts, i = _collect_multiline(lines, i, rest)
            value = _join_value(parts)
        else:
            i += 1
        if key == "InstallPath":
            p.install_path = value.replace("\\\\", "\\")
            p.temp_mode = False
        elif key == "GUIFlags":
            p.gui_flags = value
        elif key == "MiscFlags":
            p.misc_flags = value
        elif key == "GUIMode":
            try:
                p.install_mode = int(value)
            except ValueError:
                p.install_mode = 0
        elif key == "OverwriteMode":
            if "8" in value:
                p.skip_locked = True
            if value.startswith("2"):
                p.overwrite_mode = 2
            elif value.startswith("1"):
                p.overwrite_mode = 1
            else:
                p.overwrite_mode = 0
        elif key == "SelfDelete":
            p.self_delete = "1" in value
        elif key == "BeginPromptTimeout":
            if value.isdigit():
                p.bpt_enabled = True
                p.bpt = int(value)
        elif key == "ExtractDialogWidth":
            if value.isdigit():
                p.xdw_enabled = True
                p.xdw = int(value)
        elif key == "ExtractPathWidth":
            if value.isdigit():
                p.xpw_enabled = True
                p.xpw = int(value)
        elif key == "VolumeNameStyle":
            if value in ("0", "1"):
                p.vns_enabled = True
                p.vns = int(value)
        elif key in ("ExtractPathTitle", "ExtractTitle", "ErrorTitle", "WarningTitle",
                     "PasswordTitle", "PasswordText", "ExtractCancelText"):
            setattr(p, {
                "ExtractPathTitle": "xpath_title", "ExtractTitle": "extract_title",
                "ErrorTitle": "error_title", "WarningTitle": "warn_title",
                "PasswordTitle": "pwd_title", "PasswordText": "pwd_text",
                "ExtractCancelText": "extract_cancel_text",
            }[key], value)
        elif key == "ExecuteFile":
            p._pending_execfile = value  # type: ignore[attr-defined]
        elif key == "ExecuteParameters":
            p._pending_execparams = value  # type: ignore[attr-defined]
        elif key.startswith("RunProgram") or key.startswith("AutoInstall"):
            e = parse_run_value(value)
            e.param = key
            p.run_entries.append(e)
        elif key.startswith("ExecuteOnLoad"):
            # ExecuteOnLoad：SFX 启动即执行（26.06）
            e = parse_run_value(value)
            e.param = key
            p.exec_onload_entries.append(e)
        elif key.startswith("PreExtract"):
            # PreExtract / PreExtractX：BeginPrompt 之后、解压之前执行（26.06）
            e = parse_run_value(value)
            e.param = key
            p.preextract_entries.append(e)
        elif key == "ExtractMaskInclude":
            p.mask_include.append(value)
        elif key == "ExtractMaskExclude":
            p.mask_exclude.append(value)
        elif key == "Directory":
            p.directory = value
        elif key == "Progress":
            p.progress = value.strip().lower()
        elif key.startswith("Delete"):
            e = parse_delete_line(line)
            if e:
                p.delete_entries.append(e)
        elif key.startswith("Shortcut"):
            e = parse_shortcut_line(line)
            if e:
                p.shortcut_entries.append(e)
        elif key == "SetEnvironment":
            e = parse_env_value(line)
            if e:
                p.env_entries.append(e)
        # ---------- 7zSFXBuilder_* 附加行 ----------
        elif key == "7zSFXBuilder_7zArchive":
            p.archive = value
            p.archive_checked = True
        elif key == "7zSFXBuilder_SFXModule":
            p.sfx_module = value
            p.module_checked = True
            p.use_default_module = False
        elif key == "7zSFXBuilder_SFXName":
            p.sfx_name = value
            p.name_checked = True
        elif key == "7zSFXBuilder_SFXIcon":
            p.sfx_icon = value
            p.icon_checked = True
        elif key == "7zSFXBuilder_UseDefMod":
            p.use_default_module = True
            p.default_module = value
        elif key == "7zSFXBuilder_UPXCommands":
            p.use_upx = True
            p.upx_commands = value
        elif key == "7zSFXBuilder_7Zip_Level":
            p.sz_level = value
        elif key == "7zSFXBuilder_7Zip_Method":
            p.sz_method = value
        elif key == "7zSFXBuilder_7Zip_Dictionary":
            p.sz_dict = value
        elif key == "7zSFXBuilder_7Zip_BlockSize":
            p.sz_block = value
        elif key.startswith("7zSFXBuilder_SFXFile_"):
            p.files_to_archive.append(value.replace("\\\\", "\\"))
        elif key.startswith("7zSFXBuilder_Res_"):
            p.include_version = True
            vmap = {
                "7zSFXBuilder_Res_FileVersion": "file_version",
                "7zSFXBuilder_Res_CompanyName": "company_name",
                "7zSFXBuilder_Res_Comments": "comments",
                "7zSFXBuilder_Res_FileDescription": "file_description",
                "7zSFXBuilder_Res_ProductVersion": "product_version",
                "7zSFXBuilder_Res_ProductName": "product_name",
                "7zSFXBuilder_Res_LegalCopyright": "legal_copyright",
                "7zSFXBuilder_Res_LegalTrademarks": "legal_trademarks",
                "7zSFXBuilder_Res_InternalName": "internal_name",
                "7zSFXBuilder_Res_OriginalFileName": "original_file_name",
                "7zSFXBuilder_Res_SpecialBuild": "special_build",
                "7zSFXBuilder_Res_PrivateBuild": "private_build",
            }
            setattr(p.version_info, vmap[key], value)
        # end key dispatch
    # ExecuteFile 组合
    execfile = getattr(p, "_pending_execfile", "")  # type: ignore[attr-defined]
    if execfile:
        e = RunEntry(param="ExecuteFile", file=execfile,
                     command=getattr(p, "_pending_execparams", ""))  # type: ignore[attr-defined]
        p.run_entries.insert(0, e)
    if hasattr(p, "_pending_execfile"):
        del p._pending_execfile  # type: ignore[attr-defined]
    if hasattr(p, "_pending_execparams"):
        del p._pending_execparams  # type: ignore[attr-defined]
    if not p.version_info.is_empty():
        p.include_version = True
    return p


def load_config_file(path: str, project: SFXProject | None = None):
    """读取并解析配置文件。返回 (project, error|None)。兼容 UTF-8 与 ANSI/GBK。"""
    text = None
    err = None
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            text = f.read()
    except UnicodeDecodeError:
        try:
            with open(path, "r", encoding="gb18030") as f:
                text = f.read()
        except (OSError, UnicodeDecodeError) as exc:
            err = str(exc)
    except OSError as exc:
        err = str(exc)
    if err is not None or text is None:
        return None, err
    if project is None:
        project = SFXProject()
    if not detect_cfg_valid(text):
        return project, "invalid"
    parse_config(text, project)
    return project, None
