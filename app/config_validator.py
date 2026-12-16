"""SFX 配置静态校验器（构建前检查，对应中期规划）。

检查项（error 阻断构建，warn 提示可继续）：
- 引擎层合法性：模块存在性、压缩来源、输出路径、外部配置
- 指令冲突：ExecuteFile 覆盖 RunProgram、GUIMode 与 Progress 并存、
  Directory 仅对第一条 RunProgram 生效
- 模块与方法匹配：LZMA/LZMA2 专用模块 + Deflate/PPMd 压缩方法
- 前缀合法性：未知前缀告警（26.06 支持 forcenowait/hidcon/nowait/
  waitall/runas/x64/x86 + fmN/delN/shcN）
- PreExtractX 缺对应 AutoInstallX、版本号格式、图标后缀等
"""
from __future__ import annotations

import os
import re

RUN_PREFIXES = {"forcenowait", "hidcon", "nowait", "waitall", "runas", "x64", "x86"}
# 不内含 Deflate/PPMd 解码器的模块前缀（方法不匹配风险）
LZMA_ONLY_MODULES = ("7zsd_LZMA", "7zsd_LZMA2", "7zsd_LZMA_Dialogs", "7zsd_LZMA2_Dialogs")
RISKY_METHODS = ("Deflate", "Deflate64", "PPMd")


def _check_prefix(entry) -> str | None:
    """校验单个运行条目的前缀串，返回错误片段或 None。"""
    prefix = entry.prefix.strip().rstrip(":")
    if not prefix:
        return None
    for token in prefix.split(":"):
        t = token.strip().lower()
        if not t:
            return "空前缀段"
        if t.startswith("fm") and t[2:].isdigit():
            continue
        if (t.startswith("del") or t.startswith("shc")) and t[3:].isdigit():
            continue
        if t in RUN_PREFIXES:
            continue
        return f"未知前缀 {token.strip()}:"
    return None


def validate_project(p, app_dir: str | None = None) -> list[tuple[str, str]]:
    """返回 [(level, message)]；level 为 "error" / "warn"。"""
    return [(lv, msg) for lv, msg, _tab in validate_project_detailed(p, app_dir)]


def validate_project_detailed(
        p, app_dir: str | None = None) -> list[tuple[str, str, str]]:
    """返回 [(level, message, tab_attr)]，供页签实时校验徽标定位。

    tab_attr 为主窗口页签属性名（"tab_sfx" / "tab_main" / "tab_run"），
    空串表示无法定位到单一页签。
    """
    issues: list[tuple[str, str, str]] = []

    # ---- 压缩来源（总览页） ----
    has_arc = bool(p.archive) and os.path.isfile(p.archive)
    if bool(p.archive) and not os.path.isfile(p.archive):
        issues.append(("error", f"压缩包不存在：{p.archive}", "tab_sfx"))
    if not p.archive and not p.files_to_archive:
        issues.append(("error", "没有压缩包，也没有待打包文件。", "tab_sfx"))

    # ---- 模块（总览页） ----
    if not p.use_default_module and not p.sfx_module:
        issues.append(("error", "未选择自解压模块（也未启用默认模块）。", "tab_sfx"))
    module_path = ""
    if p.use_default_module:
        if app_dir:
            module_path = os.path.join(app_dir, "3rdParty", "Modules",
                                       p.default_module + ".sfx")
            if not os.path.isfile(module_path):
                issues.append(("error", f"默认模块不存在：{module_path}", "tab_sfx"))
    elif p.sfx_module:
        module_path = p.sfx_module
        if not os.path.isfile(module_path):
            issues.append(("error", f"自解压模块不存在：{p.sfx_module}", "tab_sfx"))

    # ---- 输出路径（总览页） ----
    if not p.sfx_name:
        if not has_arc:
            issues.append(("error", "未指定输出 exe 路径。", "tab_sfx"))
    else:
        out_dir = os.path.dirname(os.path.abspath(p.sfx_name))
        if not os.path.isdir(out_dir):
            issues.append(("error", f"输出目录不存在：{out_dir}", "tab_sfx"))

    # ---- 外部配置（总览页） ----
    if p.use_ext_cfg:
        if not p.ext_cfg_file or not os.path.isfile(p.ext_cfg_file):
            issues.append(("error", f"外部配置文件不存在：{p.ext_cfg_file}", "tab_sfx"))

    # ---- 图标 / 版本（总览页） ----
    if p.sfx_icon and not p.sfx_icon.lower().endswith(".ico"):
        issues.append(("warn", f"图标文件不是 .ico 后缀：{p.sfx_icon}", "tab_sfx"))
    if p.include_version and p.version_info.file_version:
        fv = p.version_info.file_version
        if not re.fullmatch(r"\d{1,5}(\.\d{1,5}){3}", fv):
            issues.append(("warn", f"文件版本号格式建议为 x.x.x.x：{fv}", "tab_sfx"))

    # ---- 指令冲突（运行页 / 主菜单页） ----
    has_execfile = any(e.param == "ExecuteFile" for e in p.run_entries)
    if has_execfile and len(p.run_entries) > 1:
        issues.append(("warn", "同时存在 ExecuteFile 与 RunProgram："
                               "ExecuteFile 会覆盖所有 RunProgram。", "tab_run"))
    if p.directory and sum(1 for e in p.run_entries if e.param.startswith("RunProgram")) != 1:
        issues.append(("warn", "Directory 仅对第一条 RunProgram 生效，当前 RunProgram 不止一条。",
                       "tab_run"))
    if p.progress and p.progress == "no" and p.install_mode == 2:
        issues.append(("warn", 'Progress="no" 与 GUIMode="2" 效果相同，GUIMode 优先生效。',
                       "tab_main"))

    # ---- 模块与方法匹配（总览页） ----
    if p.files_to_archive and module_path:
        mod_name = os.path.splitext(os.path.basename(module_path))[0]
        if mod_name.startswith(LZMA_ONLY_MODULES) and p.sz_method in RISKY_METHODS \
                and not mod_name.endswith("_All"):
            issues.append(("warn", f"模块 {mod_name} 不内含 {p.sz_method} 解码器，"
                                   f"压缩方法 -m0={p.sz_method} 生成的归档可能无法解压；"
                                   "建议改用 7zsd_All 或 LZMA/LZMA2。", "tab_sfx"))

    # ---- 前缀合法性（运行页） ----
    for e in p.run_entries + p.exec_onload_entries + p.preextract_entries:
        bad = _check_prefix(e)
        if bad:
            issues.append(("warn", f"{e.param}: {bad}（26.06 支持前缀："
                                   "forcenowait/hidcon/nowait/waitall/runas/x64/x86/fmN）",
                           "tab_run"))

    # ---- PreExtractX ↔ AutoInstallX（运行页） ----
    auto_ids = {e.param for e in p.run_entries if e.param.startswith("AutoInstall")}
    for e in p.preextract_entries:
        if e.param.startswith("PreExtract") and e.param != "PreExtract":
            scenario = e.param[len("PreExtract"):]
            if f"AutoInstall{scenario}" not in auto_ids and f"AutoInstall" not in auto_ids:
                issues.append(("warn", f"PreExtract{scenario} 没有对应的 AutoInstall{scenario}，"
                                       "运行时将报错。", "tab_run"))

    # ---- 临时模式与 InstallPath（主菜单页） ----
    if p.temp_mode and p.install_path:
        issues.append(("warn", "临时模式已勾选，解压路径 InstallPath 将被忽略。", "tab_main"))

    # ---- GUIMode 与 BeginPrompt 组合提示（主菜单页） ----
    if p.install_mode == 2 and (p.begin_prompt or p.finish_message):
        issues.append(("warn", 'GUIMode="2"（静默安装）下 BeginPrompt/FinishMessage 对话框不会显示。',
                       "tab_main"))

    return issues


def format_issues(issues: list[tuple[str, str]]) -> str:
    return "\n".join(("⛔ " if lv == "error" else "⚠ ") + msg for lv, msg in issues)
