# -*- coding: utf-8 -*-
"""用 PyInstaller 构建可发布 exe，并组装绿色发布目录。

产物布局（dist/7z SFX Builder/，即 zip 解压后的顶层目录）：
    7z SFX Builder/
        7z SFX Builder.exe
        Settings.ini          ← 由 Settings.ensure_default() 生成的干净示例配置
        3rdParty/             ← 7z.exe / Modules / UPX / TEST.SFX / CHM
        Icon/                 ← 程序图标
        _internal/            ← PyInstaller 运行库与 Qt 插件（必需，勿删）

运行：python build_exe.py
"""
from __future__ import annotations

import os
import re
import shutil
import sys

# CI/英文 Windows 的 stdout 可能是 cp1252 等编码，print 中文会抛 UnicodeEncodeError。
# 不可编码字符降级为替换符，保证打包脚本在任何控制台编码下都能完整执行。
if sys.stdout is not None and hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")
if sys.stderr is not None and hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(errors="replace")

ROOT = os.path.dirname(os.path.abspath(__file__))
APP_NAME = "7z SFX Builder"
DIST_DIR = os.path.join(ROOT, "dist")
RELEASE_DIR = os.path.join(DIST_DIR, APP_NAME)  # onedir 输出目录即最终发布目录
ENTRY = os.path.join(ROOT, "main.py")


def _remove(path: str) -> None:
    """删除旧产物（文件或目录），不存在时静默返回。"""
    if os.path.isdir(path):
        shutil.rmtree(path)
    elif os.path.exists(path):
        os.remove(path)


def _copy_resource(name: str) -> None:
    """把仓库根的资源目录复制到发布目录，确保与 exe 同级。"""
    src = os.path.join(ROOT, name)
    dst = os.path.join(RELEASE_DIR, name)
    if not os.path.isdir(src):
        raise FileNotFoundError(f"打包所需资源目录不存在：{src}")
    _remove(dst)
    shutil.copytree(src, dst)
    count = sum(len(files) for _, _, files in os.walk(dst))
    print(f"[资源] {name} -> {dst}（{count} 个文件）")


def _write_default_ini() -> None:
    """复用 Settings.ensure_default() 生成包内示例 ini，避免与运行时默认值两处硬编码。

    绝不复制 tests/fixtures/Settings.ini（那份含真实 GBK 配置与用户隐私路径）。
    """
    from app.settings import Settings  # noqa: PLC0415 - 打包时仓库根已在 sys.path

    ini = os.path.join(RELEASE_DIR, "Settings.ini")
    created = Settings(ini).ensure_default()
    if not os.path.isfile(ini):
        raise RuntimeError(f"未能生成包内示例配置：{ini}")
    # 发布前自检：干净示例配置不得含绝对盘符，默认语言必须为 Chinese
    with open(ini, "r", encoding="utf-8") as f:
        content = f.read()
    if re.search(r"[A-Za-z]:\\", content):
        raise RuntimeError("包内示例 Settings.ini 含绝对盘符路径，拒绝发布")
    if "Lang=Chinese" not in content:
        raise RuntimeError("包内示例 Settings.ini 默认语言不是 Chinese，拒绝发布")
    print(f"[配置] Settings.ini -> {ini}（{'新建' if created else '已存在'}，自检通过）")


def main() -> int:
    """执行 PyInstaller 打包并组装发布目录；成功返回 0，失败返回 1。"""
    try:
        from PyInstaller.__main__ import run as pyinstaller_run
    except ImportError:
        print("[错误] 未安装 PyInstaller，请先执行：pip install pyinstaller")
        return 1

    # 清理旧产物，保证可重复打包
    _remove(RELEASE_DIR)

    args = [
        ENTRY,
        "--name", APP_NAME,
        "--onedir",
        "--noconsole",
        "--icon", os.path.join(ROOT, "Icon", "icon.ico"),
        "--distpath", DIST_DIR,
        "--workpath", os.path.join(ROOT, "build"),
        "--specpath", os.path.join(ROOT, "build"),
        "--clean",
        "--noconfirm",
    ]
    print("[打包] PyInstaller 参数：", " ".join(args))
    pyinstaller_run(args)

    exe = os.path.join(RELEASE_DIR, f"{APP_NAME}.exe")
    if not os.path.isfile(exe):
        print(f"[错误] PyInstaller 未产出 exe：{exe}")
        return 1

    _write_default_ini()
    _copy_resource("3rdParty")
    _copy_resource("Icon")

    print(f"[完成] exe：{exe}")
    print(f"[完成] 发布目录：{RELEASE_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
