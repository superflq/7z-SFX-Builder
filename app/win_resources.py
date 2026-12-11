"""Windows 可执行资源更新（对应原版 _ResUpdateIcon / _ResUpdateVersion）。

通过 ctypes 调用 BeginUpdateResourceW / UpdateResourceW / EndUpdateResourceW：
- 图标：解析 .ico 文件，替换目标 exe 的 RT_ICON 图像并重建 RT_GROUP_ICON。
- 版本信息：构建 VS_VERSIONINFO 二进制结构并替换 RT_VERSION 资源。
仅支持 Windows。
"""
from __future__ import annotations

import ctypes
import struct
from ctypes import wintypes

kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)

# 资源类型常量
RT_ICON = 3
RT_GROUP_ICON = 14
RT_VERSION = 16

# ---- 函数原型 ----
kernel32.BeginUpdateResourceW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL]
kernel32.BeginUpdateResourceW.restype = wintypes.HANDLE
kernel32.LoadLibraryExW.argtypes = [wintypes.LPCWSTR, wintypes.HANDLE, wintypes.DWORD]
kernel32.LoadLibraryExW.restype = wintypes.HMODULE
kernel32.FreeLibrary.argtypes = [wintypes.HMODULE]
kernel32.FreeLibrary.restype = wintypes.BOOL
kernel32.FindResourceW.argtypes = [wintypes.HMODULE, wintypes.LPVOID, wintypes.LPVOID]
kernel32.FindResourceW.restype = wintypes.HANDLE
kernel32.FindResourceExW.argtypes = [wintypes.HMODULE, wintypes.LPVOID,
                                     wintypes.LPVOID, wintypes.WORD]
kernel32.FindResourceExW.restype = wintypes.HANDLE
kernel32.LoadResource.argtypes = [wintypes.HMODULE, wintypes.HANDLE]
kernel32.LoadResource.restype = wintypes.HANDLE
kernel32.LockResource.argtypes = [wintypes.HANDLE]
kernel32.LockResource.restype = wintypes.LPVOID
kernel32.SizeofResource.argtypes = [wintypes.HMODULE, wintypes.HANDLE]
kernel32.SizeofResource.restype = wintypes.DWORD
kernel32.EndUpdateResourceW.argtypes = [wintypes.HANDLE, wintypes.BOOL]
kernel32.EndUpdateResourceW.restype = wintypes.BOOL

_UPDATE_RESOURCE = kernel32.UpdateResourceW
_UPDATE_RESOURCE.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.LPVOID,
                             wintypes.WORD, wintypes.LPVOID, wintypes.DWORD]
_UPDATE_RESOURCE.restype = wintypes.BOOL

_LONG_PTR = ctypes.c_ssize_t  # Python 3.12 的 ctypes.wintypes 无 LONG_PTR

_ENUM_RES_NAMES = kernel32.EnumResourceNamesW
_ENUM_RES_NAMES.argtypes = [wintypes.HMODULE, wintypes.LPVOID, wintypes.LPVOID, _LONG_PTR]
_ENUM_RES_NAMES.restype = wintypes.BOOL


def _int_res(value) -> bool:
    """判断是否为整型资源 ID（IS_INTRESOURCE）。"""
    return isinstance(value, int) or (isinstance(value, int) and value < 65536)


def _res_name_to_py(ptr: int):
    """把 EnumResourceNames 回调里的 name 指针转成 Python 值（int ID 或 str）。"""
    v = int(ptr)
    if v >> 16 == 0:  # IS_INTRESOURCE
        return v
    return ctypes.c_wchar_p(v).value or ""


def enum_resource_names(exe_path: str, res_type: int):
    """枚举 exe 中指定类型的资源名。返回 [(name, lang)] 列表。"""
    results = []

    def on_name(hmod, type_ptr, name_ptr, lparam):
        results.append([_res_name_to_py(name_ptr), None])
        return True

    CMPFUNC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMODULE, wintypes.LPVOID,
                                 wintypes.LPVOID, _LONG_PTR)
    cb = CMPFUNC(on_name)
    hmod = kernel32.LoadLibraryExW(exe_path, None, 2)  # LOAD_LIBRARY_AS_DATAFILE
    if not hmod:
        return results
    try:
        _ENUM_RES_NAMES(hmod, res_type, cb, 0)
    finally:
        kernel32.FreeLibrary(hmod)
    # 枚举语言
    langs = []

    def on_lang(hmod, type_ptr, name_ptr, lang_word, lparam):
        langs.append(lang_word)
        return True

    CMPFUNC2 = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMODULE, wintypes.LPVOID,
                                  wintypes.LPVOID, wintypes.WORD, _LONG_PTR)
    cb2 = CMPFUNC2(on_lang)
    hmod = kernel32.LoadLibraryExW(exe_path, None, 2)
    if hmod:
        try:
            _ENUM_RES_LANGUAGES = kernel32.EnumResourceLanguagesW
            _ENUM_RES_LANGUAGES.argtypes = [wintypes.HMODULE, wintypes.LPVOID, wintypes.LPVOID,
                                            CMPFUNC2, _LONG_PTR]
            _ENUM_RES_LANGUAGES.restype = wintypes.BOOL
            for name, _ in list(results):
                name_arg = ctypes.cast(ctypes.c_wchar_p(name), ctypes.c_void_p) if isinstance(name, str) else name
                _ENUM_RES_LANGUAGES(hmod, res_type, name_arg, cb2, 0)
        finally:
            kernel32.FreeLibrary(hmod)
    out = []
    for idx, (name, _) in enumerate(results):
        lang = langs[idx] if idx < len(langs) else 0
        out.append((name, lang))
    return out


def _update_resource(hupdate, res_type, res_name, lang, data: bytes | None):
    """更新/删除（data=None）一个资源。"""
    type_arg = res_type
    name_arg = res_name if isinstance(res_name, int) else ctypes.c_wchar_p(res_name)
    data_buf = None
    data_len = 0
    if data is not None:
        data_buf = ctypes.create_string_buffer(data, len(data))
        data_len = len(data)
    if not _UPDATE_RESOURCE(hupdate, type_arg, name_arg, lang, data_buf, data_len):
        raise OSError(ctypes.get_last_error() or "UpdateResourceW failed")


# ------------------------------------------------------------------
# 图标解析与替换
# ------------------------------------------------------------------

def _parse_ico(ico_path: str):
    """解析 .ico 文件。返回 (group_data_builder 输入, [图像 bytes])。"""
    with open(ico_path, "rb") as f:
        data = f.read()
    if len(data) < 6:
        raise ValueError("不是有效的 .ico 文件")
    # ICO 文件头：reserved=0, type=1, count>=1（即前 4 字节 00 00 01 00）
    (reserved, ico_type, count) = struct.unpack("<HHH", data[:6])
    if reserved != 0 or ico_type != 1 or count == 0:
        raise ValueError("不是有效的 .ico 文件")
    images = []
    entries = []
    offset = 6
    for i in range(count):
        entry = data[offset + i * 16: offset + (i + 1) * 16]
        width, height, colors, _, planes, bitcount, size, img_off = struct.unpack("<BBBBHHII", entry)
        images.append(data[img_off: img_off + size])
        entries.append((width, height, colors, planes, bitcount, size))
    return entries, images


def update_icon(exe_path: str, ico_path: str) -> None:
    """替换 exe 的第一个图标组。"""
    entries, images = _parse_ico(ico_path)
    existing = enum_resource_names(exe_path, RT_GROUP_ICON)
    if existing:
        group_name, group_lang = existing[0]
    else:
        group_name, group_lang = 1, 0
    icon_lang = group_lang or 1049

    hupdate = kernel32.BeginUpdateResourceW(exe_path, False)
    if not hupdate:
        raise OSError("BeginUpdateResourceW failed")
    try:
        # 1. 删除旧的 RT_ICON（保留将被复用的名字）
        for name, lang in enum_resource_names(exe_path, RT_ICON):
            if isinstance(name, str) or name >= len(images):
                pass  # 先全部删除再重建
        old_icons = enum_resource_names(exe_path, RT_ICON)
        # 找出可用于新图像的名字
        free_ids = []
        for name, lang in old_icons:
            if isinstance(name, int):
                free_ids.append(name)
        used = set()
        new_ids = []
        for i in range(len(images)):
            if i < len(free_ids):
                nid = free_ids[i]
            else:
                nid = (max(free_ids) + 1 + i - len(free_ids)) if free_ids else i + 1
                while nid in used or any(nid == n for n, _ in old_icons):
                    nid += 1
            used.add(nid)
            new_ids.append(nid)
        # 删除所有旧 RT_ICON
        for name, lang in old_icons:
            if name not in used:
                _update_resource(hupdate, RT_ICON, name, lang, None)
        # 写入新图像
        for nid, img in zip(new_ids, images):
            _update_resource(hupdate, RT_ICON, nid, icon_lang, img)
        # 2. 重建 RT_GROUP_ICON
        group = struct.pack("<HHH", 0, 1, len(entries))
        for (width, height, colors, planes, bitcount, size), nid in zip(entries, new_ids):
            group += struct.pack("<BBBBHHIH", width % 256, height % 256, colors, 0,
                                 planes, bitcount, size, nid)
        _update_resource(hupdate, RT_GROUP_ICON, group_name, group_lang, group)
    except Exception:
        kernel32.EndUpdateResourceW(hupdate, True)  # 回滚
        raise
    if not kernel32.EndUpdateResourceW(hupdate, False):
        raise OSError("EndUpdateResourceW failed")


# ------------------------------------------------------------------
# VS_VERSIONINFO 构建
# ------------------------------------------------------------------

def _align32(data: bytes) -> bytes:
    pad = (4 - (len(data) % 4)) % 4
    return data + b"\x00" * pad


def _str_pair(key: str, value: str, lang_id: int = 0, codepage: int = 1200) -> bytes:
    """String/StringVal 对。"""
    key_b = key.encode("utf-16-le") + b"\x00\x00"
    val_b = value.encode("utf-16-le") + b"\x00\x00" if value else b"\x00\x00"
    key_b = _align32(key_b)
    val_b = _align32(val_b)
    header = struct.pack("<HHI", 6, 0, 1) + key_b
    return struct.pack("<HHI", 6 + len(key_b) + len(val_b), len(val_b), 0) + key_b + val_b


def _string_block(fields: dict, lang_id: int, codepage: int = 1200) -> bytes:
    """StringFileInfo 块。"""
    strings = b""
    for k, v in fields.items():
        strings += _str_pair(k, v, lang_id, codepage)
    key = "StringFileInfo".encode("utf-16-le") + b"\x00\x00"
    key = _align32(key)
    sub_key = f"{codepage:08x}{lang_id:04x}".encode("ascii") + b"\x00\x00"
    sub_key = _align32(sub_key)
    sub_hdr = struct.pack("<HHI", 6 + len(sub_key), 0, 0) + sub_key
    block = key + struct.pack("<HHI", 6 + len(sub_key) + len(strings), 0, 0) + sub_key + strings
    # 修正子块长度
    sub_len = 6 + len(sub_key) + len(strings)
    block = key + struct.pack("<HHI", sub_len, 0, 0) + sub_key + strings
    total_len = 6 + len(key) + sub_len
    return struct.pack("<HHI", total_len, 0, 0) + key + struct.pack("<HHI", sub_len, 0, 0) + sub_key + strings


def _var_block(lang_id: int, codepage: int = 1200) -> bytes:
    key = "VarFileInfo".encode("utf-16-le") + b"\x00\x00"
    key = _align32(key)
    sub_key = "Translation".encode("utf-16-le") + b"\x00\x00"
    sub_key = _align32(sub_key)
    val = struct.pack("<HH", lang_id, codepage)
    sub_len = 6 + len(sub_key) + len(val)
    total_len = 6 + len(key) + sub_len
    return struct.pack("<HHI", total_len, 0, 0) + key + struct.pack("<HHI", sub_len, 0, 0) + sub_key + val


def build_versioninfo(fields: dict, file_version_ms: int = 0, file_version_ls: int = 0,
                      lang_id: int = 0x0409, codepage: int = 1200) -> bytes:
    """构建完整 VS_VERSIONINFO 资源二进制。fields: StringFileInfo 键值对。"""
    # VS_FIXEDFILEINFO
    signature = 0xFEEF04BD
    struct_version = 0x00010000
    flags_mask = 0x0000003F
    fixed = struct.pack("<IIIIIIIIIIIII", 0x00000040, signature, struct_version, 0,
                        flags_mask, 0, 0, file_version_ms, file_version_ls,
                        file_version_ms, file_version_ls, 0, 0)
    fixed = fixed[:52] if len(fixed) >= 52 else fixed.ljust(52, b"\x00")
    ffi = _align32("VS_VERSION_INFO".encode("utf-16-le") + b"\x00\x00")
    value_pad = _align32(fixed)
    body = _string_block(fields, lang_id, codepage) + _var_block(lang_id, codepage)
    total = 6 + len(ffi) + len(value_pad) + len(body)
    return struct.pack("<HHI", total, 0, 0) + ffi + value_pad + body


def _ver_to_dwords(version: str):
    """'1.2.3.4' -> (ms, ls)。"""
    parts = [int(x) if x.isdigit() else 0 for x in (version.split(".") + ["0", "0", "0", "0"])[:4]]
    ms = (parts[0] << 16) | (parts[1] & 0xFFFF)
    ls = (parts[2] << 16) | (parts[3] & 0xFFFF)
    return ms, ls


def update_versioninfo(exe_path: str, fields: dict, file_version: str = "") -> None:
    """替换 exe 的 RT_VERSION 资源。fields 为 StringFileInfo 字符串表。"""
    existing = enum_resource_names(exe_path, RT_VERSION)
    lang = existing[0][1] if existing else 0
    ms, ls = _ver_to_dwords(file_version) if file_version else (0, 0)
    data = build_versioninfo(fields, ms, ls, lang_id=lang if lang else 0x0409)

    hupdate = kernel32.BeginUpdateResourceW(exe_path, False)
    if not hupdate:
        raise OSError("BeginUpdateResourceW failed")
    try:
        for name, lg in existing:
            if name != 1 or lg != lang:
                _update_resource(hupdate, RT_VERSION, name, lg, None)
        _update_resource(hupdate, RT_VERSION, 1, lang, data)
    except Exception:
        kernel32.EndUpdateResourceW(hupdate, True)
        raise
    if not kernel32.EndUpdateResourceW(hupdate, False):
        raise OSError("EndUpdateResourceW failed")


def extract_icon(exe_path: str, ico_out_path: str) -> None:
    """从 exe 提取第一个图标组并保存为 .ico。"""
    groups = enum_resource_names(exe_path, RT_GROUP_ICON)
    if not groups:
        raise OSError("没有可提取的图标")
    # 使用 7z 提取资源方式复杂，这里用 LoadLibraryEx + FindResource 读取
    hmod = kernel32.LoadLibraryExW(exe_path, None, 2)
    if not hmod:
        raise OSError("LoadLibraryExW failed")
    try:
        gname, glang = groups[0]
        name_arg = ctypes.c_wchar_p(gname) if isinstance(gname, str) else gname
        hres = kernel32.FindResourceExW(hmod, RT_GROUP_ICON, name_arg, glang)
        if not hres:
            raise OSError("FindResourceExW failed")
        size = kernel32.SizeofResource(hmod, hres)
        hglobal = kernel32.LoadResource(hmod, hres)
        ptr = kernel32.LockResource(hglobal)
        group_data = ctypes.string_at(ptr, size)
        res_id = struct.unpack("<H", group_data[12:14])[0]  # 第一个 nID
        hres2 = kernel32.FindResourceW(hmod, res_id, RT_ICON)
        if not hres2:
            raise OSError("FindResourceW(RT_ICON) failed")
        size2 = kernel32.SizeofResource(hmod, hres2)
        hglobal2 = kernel32.LoadResource(hmod, hres2)
        ptr2 = kernel32.LockResource(hglobal2)
        img = ctypes.string_at(ptr2, size2)
        # 读取图像尺寸信息重建 ICO 头
        width = ctypes.string_at(ptr2, 4)[0] or 32
        height = ctypes.string_at(ptr2 + 1, 1)[0] or 32
        header = struct.pack("<HHH", 0, 1, 1)
        entry = struct.pack("<BBBBHHII", width % 256, height % 256, 0, 0, 1, 32, len(img), 22)
        with open(ico_out_path, "wb") as f:
            f.write(header + entry + img)
    finally:
        kernel32.FreeLibrary(hmod)
