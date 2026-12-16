"""程序目录解析（main.py / cli.py 共用）。

app_dir 约定：
- frozen 模式：资源与 exe 同级，取 sys.executable 所在目录。
- 源码模式：优先沿用上级目录的历史布局（main.py 位于 7zSFXBuilderPy/ 下，
  3rdParty/ 与 Icon/ 在上级）；若为裸仓库检出（上级无 3rdParty），回退仓库根。
"""
from __future__ import annotations

import os
import sys


def resolve_app_dir() -> str:
    """返回程序资源目录（含 3rdParty/ 与 Settings.ini）。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    source_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parent_dir = os.path.dirname(source_root)
    if os.path.isdir(os.path.join(parent_dir, "3rdParty")):
        return parent_dir
    return source_root
