"""程序目录解析与路径展示/还原（main.py / cli.py / 界面层共用）。

app_dir 约定：
- frozen 模式：资源与 exe 同级，取 sys.executable 所在目录。
- 源码模式：优先沿用上级目录的历史布局（main.py 位于 7zSFXBuilderPy/ 下，
  3rdParty/ 与 Icon/ 在上级）；若为裸仓库检出（上级无 3rdParty），回退仓库根。
"""
from __future__ import annotations

import os
import sys
import tempfile

# 程序专属临时工作目录前缀（拆解/构建的 sfx_files 均在其下）
_WORKDIR_PREFIX = "7zSFXBuilder_"


def resolve_app_dir() -> str:
    """返回程序资源目录（含 3rdParty/ 与 Settings.ini）。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    source_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parent_dir = os.path.dirname(source_root)
    if os.path.isdir(os.path.join(parent_dir, "3rdParty")):
        return parent_dir
    return source_root


def display_path(path: str, app_dir: str = "") -> str:
    """把路径转成简洁展示形式（仅显示层；实际操作前须 resolve_path 还原）。

    规则（按优先级）：
    1. 程序自带资源（app_dir 之下）→ '.\\相对路径'，与主程序所在盘符/目录无关；
    2. 程序临时工作目录（%TEMP%\\7zSFXBuilder_* 之下）→ '%TEMP%\\...'，
       隐藏冗长的用户名临时目录；其它 %TEMP% 下的普通路径不压缩，避免歧义；
    3. 其余路径 → 统一为反斜杠分隔的规范绝对路径。
    """
    raw = (path or "").strip()
    if not raw:
        return ""
    p = os.path.normpath(os.path.expandvars(raw))
    if not os.path.isabs(p):
        return p            # 相对路径（用户手输）原样保留，不做简洁化
    if app_dir:
        try:
            rel = os.path.relpath(p, app_dir)
        except ValueError:          # 跨盘符无法相对化
            rel = None
        if rel is not None and rel != ".." \
                and not rel.startswith(".." + os.sep):
            return os.path.join(".", rel)
    try:
        rest = os.path.relpath(p, tempfile.gettempdir())
    except ValueError:
        rest = None
    if rest is not None and rest != ".." \
            and not rest.startswith(".." + os.sep) \
            and rest.split(os.sep)[0].startswith(_WORKDIR_PREFIX):
        return "%TEMP%" + os.sep + rest
    return p


def resolve_path(text: str, app_dir: str = "") -> str:
    """display_path 的逆操作：把展示形式还原为可操作的绝对路径。

    '%TEMP%' 用与 display_path 相同的临时目录基准（tempfile.gettempdir()，
    跟随 TMPDIR/TEMP/TMP）还原，保证展示↔还原闭环一致；'.\\' 相对程序目录；
    其余按原样规整（统一反斜杠、消除 '..' 段）。app_dir 缺省时 '.\\' 相对当前目录。
    """
    t = (text or "").strip()
    if not t:
        return ""
    if t.upper().startswith("%TEMP%"):
        rest = t[len("%TEMP%"):].lstrip("\\/")   # 去掉前导分隔符，避免 join 视为绝对路径
        t = os.path.join(tempfile.gettempdir(), rest) if rest else tempfile.gettempdir()
    else:
        t = os.path.expandvars(t)
    if t[:2] in (".\\", "./"):
        t = os.path.join(app_dir, t[2:]) if app_dir else os.path.abspath(t)
    elif t in (".", ".."):
        if app_dir:
            t = app_dir if t == "." else os.path.dirname(app_dir)
        else:
            t = os.path.abspath(t)
    return os.path.normpath(t)
