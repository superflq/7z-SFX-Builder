"""SFX 自解压文件拆解（纯 Python 实现，替代 SFXSPLIT.EXE）。

SFX exe 的文件布局：[SFX 模块 PE][配置文本][7z 压缩包]（本工具与
原版构建器一致）。拆解产物与原版 SFXSPLIT 相同：
- sfx.sfx —— SFX 模块（PE 文件）
- sfx.7z  —— 内嵌压缩包
- sfx.txt —— 内嵌配置文本（;!@Install@!UTF-8! 段 + 7zSFXBuilder_* 附加行）
- sfx.ico —— 模块当前图标（从 PE 资源导出）

工作目录：%TEMP%\\7zSFXBuilder_<N>\\sfx_files\\（多实例互不覆盖，
N 为当前最小未占用索引，进程生命周期内复用同一目录）。
"""
from __future__ import annotations

import os
import tempfile

from .config_builder import CFG_FOOTER, CFG_HEADER
from .win_resources import extract_icon_ico

_7Z_SIGNATURE = b"7z\xBC\xAF\x27\x1C"

_WORK_DIR: str = ""  # 进程级缓存


def get_work_dir() -> str:
    """返回本实例的拆解工作目录（不存在则创建）。

    多实例：依次探测 7zSFXBuilder_0 / _1 / _2 ...，取第一个不存在的
    索引目录并创建，之后整个进程复用（对应原版多开行为）。
    """
    global _WORK_DIR
    if _WORK_DIR:
        return _WORK_DIR
    base = tempfile.gettempdir()
    for i in range(1000):
        cand = os.path.join(base, f"7zSFXBuilder_{i}", "sfx_files")
        if not os.path.exists(cand):
            os.makedirs(cand, exist_ok=True)
            _WORK_DIR = cand
            return cand
    # 理论上不可达；兜底用进程号
    cand = os.path.join(base, f"7zSFXBuilder_pid{os.getpid()}", "sfx_files")
    os.makedirs(cand, exist_ok=True)
    _WORK_DIR = cand
    return cand


def extract_config_text(data: bytes) -> str | None:
    """从 exe 原始字节中提取内嵌配置文本（含 7zSFXBuilder_* 附加行）。"""
    for enc_header in (CFG_HEADER.encode("utf-8"),
                       b"\xef\xbb\xbf" + CFG_HEADER.encode("utf-8")):
        idx = data.find(enc_header)
        if idx != -1:
            break
    else:
        return None
    chunk = data[idx:].decode("utf-8", errors="replace")
    out: list[str] = []
    footer_seen = False
    for line in chunk.splitlines():
        s = line.rstrip("\r")
        if not footer_seen:
            # footer 之后紧跟着 7z 压缩包二进制（无换行分隔），decode 后
            # 会以替换符形式粘在 footer 行尾；截断到标记本身
            out.append(CFG_FOOTER if s.startswith(CFG_FOOTER) else s)
            if s.startswith(CFG_FOOTER):
                footer_seen = True
        elif s.startswith("7zSFXBuilder_"):
            out.append(s)
        elif not s.strip():
            continue
        else:
            break
    return "\n".join(out)


def split_sfx(exe_path: str, work_dir: str | None = None) -> dict | None:
    """拆解 SFX exe，返回 {"module","archive","icon","config"} 路径字典。

    无内嵌配置（不是合法 SFX）返回 None。产物文件名为与原版 SFXSPLIT
    一致的 sfx.sfx / sfx.7z / sfx.txt / sfx.ico。
    """
    with open(exe_path, "rb") as f:
        data = f.read()
    cfg_text = extract_config_text(data)
    if cfg_text is None:
        return None
    work = work_dir or get_work_dir()
    # 调用方传入自定义工作目录时可能尚不存在（默认目录由 get_work_dir 创建），
    # 统一确保目录存在，避免 FileNotFoundError。
    os.makedirs(work, exist_ok=True)

    # 配置区起点（供模块切分使用）
    hdr_idx = data.find(CFG_HEADER.encode("utf-8"))
    bom_idx = data.find(b"\xef\xbb\xbf" + CFG_HEADER.encode("utf-8"))
    if bom_idx != -1 and (hdr_idx == -1 or bom_idx < hdr_idx):
        hdr_idx = bom_idx
    arc_idx = data.find(_7Z_SIGNATURE)
    if arc_idx == -1:
        arc_idx = len(data)  # 无压缩包（纯模块）——归档留空

    module_end = arc_idx
    if hdr_idx != -1 and hdr_idx < arc_idx:
        module_end = hdr_idx
    module = data[:module_end] if module_end > 0 else b""

    paths: dict = {}
    # sfx.sfx —— SFX 模块
    module_path = os.path.join(work, "sfx.sfx")
    if module:
        with open(module_path, "wb") as f:
            f.write(module)
        paths["module"] = module_path
    # sfx.7z —— 内嵌压缩包
    if arc_idx < len(data):
        archive_path = os.path.join(work, "sfx.7z")
        with open(archive_path, "wb") as f:
            f.write(data[arc_idx:])
        paths["archive"] = archive_path
    # sfx.txt —— 内嵌配置
    config_path = os.path.join(work, "sfx.txt")
    with open(config_path, "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(cfg_text)
    paths["config"] = config_path
    # sfx.ico —— 模块图标
    if module:
        icon_path = os.path.join(work, "sfx.ico")
        try:
            if extract_icon_ico(module_path, icon_path):
                paths["icon"] = icon_path
        except Exception:
            pass  # 图标导出失败不阻塞拆解
    return paths


def read_config_text(path: str) -> str | None:
    """读取 .txt/.ini 或 exe 内嵌配置文本（供主窗口与拆解器共用）。"""
    with open(path, "rb") as f:
        return extract_config_text(f.read())
