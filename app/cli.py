"""命令行无界面构建入口（复用 core 层，零 Qt 依赖）。

用法：
    7zSFXBuilder.exe --cli 配置.ini [-o 输出.exe] [--check] [--quiet]
    python main.py --cli 配置.ini [-o 输出.exe]

退出码：0 成功 / 1 校验阻断 / 2 构建失败 / 3 配置文件无效 / 4 参数错误。

frozen 的 --noconsole exe 里 stdout 为 None：先尝试 AttachConsole 接回
父控制台；接不上则输出静默丢弃（不影响退出码）。
"""
from __future__ import annotations

import argparse
import os
import sys

from .config_builder import SFXProject, build_config
from .config_loader import detect_cfg_valid, parse_config
from .language import TR
from .sfx_maker import MakeSFXError, SFXBuilder
from .sfx_splitter import read_config_text
from .config_validator import format_issues, validate_project

EXIT_OK, EXIT_VALIDATION, EXIT_BUILD, EXIT_BAD_CFG, EXIT_ARGS = 0, 1, 2, 3, 4


def _out(msg: str) -> None:
    """容错输出：无控制台（AttachConsole 失败）时静默丢弃，不抛异常。"""
    try:
        print(msg, flush=True)
    except Exception:
        pass


def _attach_parent_console() -> None:
    """frozen windowed exe：接回启动它的控制台，使命令行输出可见。"""
    if sys.stdout is not None or os.name != "nt":
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        if not k32.AttachConsole(-1):   # ATTACH_PARENT_PROCESS
            return
        for stream_name, device in (("stdout", "CONOUT$"), ("stderr", "CONOUT$"),
                                    ("stdin", "CONIN$")):
            try:
                fd = os.open(device, os.O_RDWR if device == "CONOUT$" else os.O_RDONLY)
                stream = os.fdopen(fd, "w" if device == "CONOUT$" else "r",
                                   encoding="utf-8", errors="replace", buffering=1)
                setattr(sys, stream_name, stream)
            except OSError:
                pass
    except Exception:
        pass


def _load_project(config_path: str) -> SFXProject | None:
    """读取 .txt/.ini 或 exe 内嵌配置并解析；无效返回 None。"""
    text = read_config_text(config_path)
    if text is None or not detect_cfg_valid(text):
        return None
    p = SFXProject()
    parse_config(text, p)
    return p


def main(argv: list[str] | None = None, app_dir: str | None = None) -> int:
    _attach_parent_console()
    parser = argparse.ArgumentParser(
        prog="7zSFXBuilder",
        description="7z SFX Builder 命令行模式：无界面构建自解压文件。")
    parser.add_argument("config", help="配置文件（.txt/.ini 或自解压 exe）")
    parser.add_argument("-o", "--out", default="", help="输出 exe 路径（缺省用配置内设置）")
    parser.add_argument("--app-dir", default="", help="程序资源目录（含 3rdParty/，默认自动定位）")
    parser.add_argument("--check", action="store_true", help="只做配置校验，不构建")
    parser.add_argument("--quiet", action="store_true", help="只输出错误与最终结果")
    args = parser.parse_args(argv)

    if app_dir is None:
        from .paths import resolve_app_dir
        app_dir = args.app_dir or resolve_app_dir()
    else:
        app_dir = args.app_dir or app_dir

    if not os.path.isfile(args.config):
        _out(f"[错误] 配置文件不存在：{args.config}")
        return EXIT_ARGS

    project = _load_project(args.config)
    if project is None:
        _out("[错误] " + TR("msg_invalid_cfg", args.config))
        return EXIT_BAD_CFG
    if args.out:
        project.sfx_name = args.out

    issues = validate_project(project, app_dir)
    errors = [m for lv, m in issues if lv == "error"]
    if errors:
        _out("[错误] 配置存在以下问题，无法构建：")
        for m in errors:
            _out("  " + m)
        return EXIT_VALIDATION
    if issues and not args.quiet:
        _out("[警告] " + format_issues(issues))
    if args.check:
        _out("[OK] 配置校验通过。" if not issues else "[OK] 配置存在警告，但可以构建。")
        return EXIT_OK

    def _report(key: str, kind: int = 0, extra=None):
        if args.quiet:
            return
        text = TR(key, extra) if extra else TR(key)
        _out(f"[{kind}] {text}" if kind else f"-> {text}")

    try:
        path = SFXBuilder(project, app_dir, report=_report).build()
    except MakeSFXError as exc:
        tr_key = exc.message
        _out("[错误] " + TR(tr_key, project.sfx_name)
             if "{}" in TR(tr_key) else "[错误] " + TR(tr_key))
        return EXIT_BUILD
    except OSError as exc:
        _out(f"[错误] {exc}")
        return EXIT_BUILD
    _out(f"[OK] {TR('msfx_done', path)}")
    return EXIT_OK
