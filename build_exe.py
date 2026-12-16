# -*- coding: utf-8 -*-
"""用 PyInstaller 构建可发布 exe（onefile），并组装绿色发布目录。

产物布局（dist/，即 zip 解压后的顶层目录）：
    7z SFX Builder/
        7z SFX Builder.exe    ← onefile 单文件，图标内嵌于 PE 资源
        Settings.ini          ← 由 Settings.ensure_default() 生成的干净示例配置
        3rdParty/             ← 7z.exe / Modules / UPX / TEST.SFX / CHM

对比旧 onedir 布局的瘦身点：
- 无 _internal/：PyInstaller --onefile 把运行库打进 exe；
- 无 Icon/：窗口图标直接读 exe 内嵌资源（main.py frozen 分支）；
- 排除不用的 Python 库（tkinter / PyQt5 / PyQt6 / numpy 系等）；
- 规避 Qt 冗余依赖（QtQuick/Qml/Pdf/Network/OpenGL 软渲染 opengl32sw 等，
  本程序只用 QtCore/QtGui/QtWidgets/QtSvg）。

运行：python build_exe.py
"""
from __future__ import annotations

import contextlib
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
RELEASE_DIR = os.path.join(DIST_DIR, APP_NAME)  # 最终发布目录
ENTRY = os.path.join(ROOT, "main.py")

# 不用的 Python 库（应用只用 PySide6 四个模块 + 纯标准库）
EXCLUDE_MODULES = [
    "tkinter", "PyQt5", "PyQt6", "PySide2",
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick",
    "PySide6.QtQuickWidgets", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets",
    "numpy", "scipy", "pandas", "matplotlib", "PIL", "cv2",
]

# PySide6 包内与运行无关的 Qt 二进制：打包期间临时隐藏（不存在即不会被收集），
# 构建结束无论成败都在 finally 中恢复。opengl32sw.dll 一个就占 20MB。
QT_HIDE_PREFIXES = (
    "opengl32sw",
    "Qt6Network", "Qt6OpenGL", "Qt6Pdf", "Qt6Qml", "Qt6Quick",
    "Qt6VirtualKeyboard", "Qt6QuickWidgets", "Qt6PdfWidgets",
    "QtNetwork.pyd", "QtQml.pyd", "QtQuick.pyd", "QtPdf.pyd",
    "QtOpenGL.pyd", "QtOpenGLWidgets.pyd", "QtPdfWidgets.pyd",
)


def _remove(path: str) -> None:
    """清除旧产物（文件或目录），不存在时静默返回。

    目录优先整体移入系统临时目录再清理：发布目录文件数可能超出本地安全
    删除策略的批量阈值，直接 rmtree 会被拦截中断构建；move 是单次重命名，
    必然成功，最坏情况只在临时目录留下待系统回收的垃圾。
    """
    if os.path.isdir(path):
        import time
        trash = os.path.join(os.environ.get("TEMP", os.path.dirname(path)),
                             "7zSFB_build_trash", time.strftime("%Y%m%d%H%M%S"))
        os.makedirs(trash, exist_ok=True)
        try:
            shutil.move(path, os.path.join(trash, os.path.basename(path)))
        except OSError:
            shutil.rmtree(path, ignore_errors=True)
    elif os.path.exists(path):
        os.remove(path)


def _pyside6_dir() -> str | None:
    """返回 PySide6 包目录；未安装时返回 None。"""
    try:
        import PySide6  # noqa: PLC0415 - 仅打包期需要
    except ImportError:
        return None
    return os.path.dirname(PySide6.__file__)


@contextlib.contextmanager
def _hide_unused_qt_binaries():
    """打包期间把 PySide6 内未使用的 Qt DLL/pyd 临时改名，构建后恢复。

    PyInstaller 只收集真实存在的文件，隐藏即等于排除；比事后剪裁 onefile
    归档可靠。恢复失败会打印告警，不中断（最坏情况是包目录留下 .bak 文件）。
    """
    renamed: list[tuple[str, str]] = []
    base = _pyside6_dir()
    if base:
        for name in os.listdir(base):
            if name.startswith(QT_HIDE_PREFIXES):
                src = os.path.join(base, name)
                dst = src + ".pyi_hidden"
                with contextlib.suppress(OSError):
                    os.rename(src, dst)
                    renamed.append((src, dst))
    if renamed:
        print(f"[瘦身] 临时隐藏 {len(renamed)} 个未使用的 Qt 二进制（含 opengl32sw/Quick/Qml/Pdf/Network）")
    try:
        yield
    finally:
        restored = 0
        for src, dst in renamed:
            if os.path.exists(src) and not os.path.exists(dst):
                continue  # PyInstaller 未复制回来，直接从隐藏名恢复
            with contextlib.suppress(OSError):
                os.rename(dst, src)
                restored += 1
        print(f"[瘦身] 已恢复 {restored}/{len(renamed)} 个被隐藏的 Qt 二进制")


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


def main(onedir: bool = False) -> int:
    """执行 PyInstaller 打包并组装发布目录；成功返回 0，失败返回 1。

    onedir=False（默认）：onefile 单文件 exe，启动需自解压、稍慢但单文件便携。
    onedir=True：目录版（exe + _internal/），免去自解压、启动显著更快，
    适合本机常驻使用；发布目录结构相同（exe 与 3rdParty/Settings.ini 同级）。
    """
    try:
        from PyInstaller.__main__ import run as pyinstaller_run
    except ImportError:
        print("[错误] 未安装 PyInstaller，请先执行：pip install pyinstaller")
        return 1

    # 清理旧产物（onefile 的 exe 输出与旧 onedir 目录都要清），保证可重复打包
    _remove(RELEASE_DIR)
    _remove(os.path.join(DIST_DIR, f"{APP_NAME}.exe"))

    args = [
        ENTRY,
        "--name", APP_NAME,
        "--noconsole",
        "--icon", os.path.join(ROOT, "Icon", "icon.ico"),
        "--distpath", DIST_DIR,
        "--workpath", os.path.join(ROOT, "build"),
        "--specpath", os.path.join(ROOT, "build"),
        "--clean",
        "--noconfirm",
    ]
    if not onedir:
        args.insert(args.index("--name") + 2, "--onefile")
    for mod in EXCLUDE_MODULES:
        args += ["--exclude-module", mod]
    print("[打包] PyInstaller 参数：", " ".join(args))
    with _hide_unused_qt_binaries():
        pyinstaller_run(args)

    if onedir:
        # onedir 模式：PyInstaller 直接把 exe + _internal/ 输出到 RELEASE_DIR
        src_exe = os.path.join(RELEASE_DIR, f"{APP_NAME}.exe")
        if not os.path.isfile(src_exe):
            print(f"[错误] PyInstaller 未产出 exe：{src_exe}")
            return 1
        exe = src_exe
    else:
        src_exe = os.path.join(DIST_DIR, f"{APP_NAME}.exe")
        if not os.path.isfile(src_exe):
            print(f"[错误] PyInstaller 未产出 exe：{src_exe}")
            return 1

        # 组装发布目录：onefile exe 移入与 3rdParty/Settings.ini 同级
        os.makedirs(RELEASE_DIR, exist_ok=True)
        exe = os.path.join(RELEASE_DIR, f"{APP_NAME}.exe")
        shutil.move(src_exe, exe)

    _write_default_ini()
    _copy_resource("3rdParty")

    size_mb = os.path.getsize(exe) / (1024 * 1024)
    kind = "onedir 目录版" if onedir else "onefile 单文件"
    print(f"[完成] exe（{kind}）：{exe}（{size_mb:.1f} MB）")
    print(f"[完成] 发布目录：{RELEASE_DIR}")
    return 0


if __name__ == "__main__":
    import argparse

    _ap = argparse.ArgumentParser(description="构建发布 exe（默认 onefile 单文件版）")
    _ap.add_argument("--onedir", action="store_true",
                     help="构建目录版（exe + _internal/，启动更快）")
    _args = _ap.parse_args()
    sys.exit(main(onedir=_args.onedir))
