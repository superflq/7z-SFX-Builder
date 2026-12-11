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

# 枚举回调类型：必须显式声明 restype 与全部参数类型，
# 否则 x64 下回调返回值可能被截断/解释为垃圾值，导致枚举提前终止。
_ENUM_NAMES_FUNC = ctypes.WINFUNCTYPE(
    ctypes.c_int, wintypes.HMODULE, wintypes.LPVOID, wintypes.LPVOID, _LONG_PTR)
_ENUM_LANGS_FUNC = ctypes.WINFUNCTYPE(
    ctypes.c_int, wintypes.HMODULE, wintypes.LPVOID, wintypes.LPVOID,
    wintypes.WORD, _LONG_PTR)

_ENUM_RES_NAMES = kernel32.EnumResourceNamesW
_ENUM_RES_NAMES.argtypes = [wintypes.HMODULE, wintypes.LPVOID,
                            _ENUM_NAMES_FUNC, _LONG_PTR]
_ENUM_RES_NAMES.restype = wintypes.BOOL

_ENUM_RES_LANGS = kernel32.EnumResourceLanguagesW
_ENUM_RES_LANGS.argtypes = [wintypes.HMODULE, wintypes.LPVOID, wintypes.LPVOID,
                            _ENUM_LANGS_FUNC, _LONG_PTR]
_ENUM_RES_LANGS.restype = wintypes.BOOL


def _int_res(value) -> bool:
    """判断是否为整型资源 ID（IS_INTRESOURCE）。"""
    return isinstance(value, int) or (isinstance(value, int) and value < 65536)


def _res_name_to_py(ptr) -> "int | str":
    """把 EnumResourceNames 回调里的 name 指针转成 Python 值（int ID 或 str）。"""
    v = int(ptr)
    if v >> 16 == 0:  # IS_INTRESOURCE
        return v
    return ctypes.c_wchar_p(v).value or ""


def _enum_names(hmod, res_type: int) -> list:
    """枚举指定类型下的全部资源名（不含语言维度）。"""
    names = []

    def on_name(hmod_, type_ptr, name_ptr, lparam):
        names.append(_res_name_to_py(name_ptr))
        return 1  # 继续枚举

    cb = _ENUM_NAMES_FUNC(on_name)
    _ENUM_RES_NAMES(hmod, res_type, cb, 0)
    return names


def _enum_langs(hmod, res_type: int, name) -> list:
    """枚举指定资源的全部语言 ID。"""
    langs = []

    def on_lang(hmod_, type_ptr, name_ptr, lang_word, lparam):
        langs.append(int(lang_word))
        return 1  # 继续枚举

    cb = _ENUM_LANGS_FUNC(on_lang)
    name_arg = ctypes.c_wchar_p(name) if isinstance(name, str) \
        else ctypes.c_void_p(name)
    _ENUM_RES_LANGS(hmod, res_type, name_arg, cb, 0)
    return langs


def enum_resource_names(exe_path: str, res_type: int) -> list:
    """枚举 exe 中指定类型的全部资源，返回 [(name, lang)] 列表。

    同名资源可能存在多个语言层，此处返回全部 (name, lang) 组合，
    供删除/替换时逐一处理（避免残留旧语言层）。
    """
    out = []
    hmod = kernel32.LoadLibraryExW(exe_path, None, 2)  # LOAD_LIBRARY_AS_DATAFILE
    if not hmod:
        return out
    try:
        for name in _enum_names(hmod, res_type):
            langs = _enum_langs(hmod, res_type, name)
            if langs:
                out.extend((name, lg) for lg in langs)
            else:
                out.append((name, 0))
    finally:
        kernel32.FreeLibrary(hmod)
    return out


def load_resource_data(exe_path: str, res_type: int, name, lang: int = 0) -> bytes | None:
    """读取 exe 中指定资源的二进制数据（LoadLibraryExW 数据文件模式）。"""
    name_arg = name if isinstance(name, int) else ctypes.c_wchar_p(name)
    hmod = kernel32.LoadLibraryExW(exe_path, None, 2)  # LOAD_LIBRARY_AS_DATAFILE
    if not hmod:
        return None
    try:
        hres = kernel32.FindResourceExW(hmod, res_type, name_arg, lang)
        if not hres:
            return None
        hglob = kernel32.LoadResource(hmod, hres)
        if not hglob:
            return None
        ptr = kernel32.LockResource(hglob)
        size = kernel32.SizeofResource(hmod, hres)
        if not ptr or not size:
            return None
        return ctypes.string_at(ptr, size)
    finally:
        kernel32.FreeLibrary(hmod)


def extract_icon_ico(exe_path: str, out_path: str) -> bool:
    """把 exe 第一个图标组导出为标准 .ico 文件。

    读取 RT_GROUP_ICON 头（GRPICONDIR/GRPICONENTRY）并逐项加载 RT_ICON
    图像数据，重组成 ICO 容器写出。成功返回 True。
    """
    groups = enum_resource_names(exe_path, RT_GROUP_ICON)
    if not groups:
        return False
    group_name, group_lang = groups[0]
    group = load_resource_data(exe_path, RT_GROUP_ICON, group_name, group_lang)
    if not group or len(group) < 6:
        return False
    _reserved, _type, count = struct.unpack("<HHH", group[:6])
    if count == 0:
        return False
    images: list[bytes] = []
    entries: list[tuple] = []
    offset = 6
    for i in range(count):
        (width, height, colors, _r, planes, bitcount,
         size, nid) = struct.unpack("<BBBBHHIH", group[offset:offset + 14])
        img = load_resource_data(exe_path, RT_ICON, nid, group_lang)
        if not img:
            img = load_resource_data(exe_path, RT_ICON, nid)
        if not img:
            return False
        entries.append((width, height, colors, planes, bitcount, len(img)))
        images.append(img)
        offset += 14
    # 重组 ICO 容器：6 字节头 + count*16 目录项 + 图像数据
    ico = struct.pack("<HHH", 0, 1, count)
    data_offset = 6 + 16 * count
    running = data_offset
    for (width, height, colors, planes, bitcount, size) in entries:
        ico += struct.pack("<BBBBHHII", width, height, colors, 0,
                           planes, bitcount, size, running)
        running += size
    for img in images:
        ico += img
    with open(out_path, "wb") as f:
        f.write(ico)
    return True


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
    """替换 exe 的第一个图标组。

    确定性策略（不依赖枚举结果的差异）：删除全部旧 RT_ICON（含所有语言层），
    再以统一语言从 ID=1 起连续写入全部新图像，最后重建 RT_GROUP_ICON。
    无论旧 exe 是否枚举得到 RT_ICON，最终资源布局都一致。
    """
    entries, images = _parse_ico(ico_path)
    existing_groups = enum_resource_names(exe_path, RT_GROUP_ICON)
    if existing_groups:
        group_name, group_lang = existing_groups[0]
    else:
        group_name, group_lang = 1, 0
    icon_lang = group_lang or 1049

    old_icons = enum_resource_names(exe_path, RT_ICON)

    hupdate = kernel32.BeginUpdateResourceW(exe_path, False)
    if not hupdate:
        raise OSError("BeginUpdateResourceW failed")
    try:
        # 1. 删除所有旧 RT_ICON（含全部语言层）
        for name, lang in old_icons:
            _update_resource(hupdate, RT_ICON, name, lang, None)
        # 2. 以统一 lang 从 1 开始连续写入全部新图像
        new_ids = list(range(1, len(images) + 1))
        for nid, img in zip(new_ids, images):
            _update_resource(hupdate, RT_ICON, nid, icon_lang, img)
        # 3. 重建 RT_GROUP_ICON，指向新图像 ID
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


def _key_field(text: str) -> bytes:
    """szKey 字段：UTF-16LE + 终止符 + 对齐填充。

    对齐规则（MS PE 规范）：块头固定 6 字节，其后是 szKey；szKey 之后的
    Value/子块必须落在 32 位边界。因此按「块头 6B + szKey」整体对 4 取齐补零，
    而不是对 szKey 自身补齐（后者会让后续元素落在非对齐地址）。
    """
    key = text.encode("utf-16-le") + b"\x00\x00"
    pad = (4 - ((6 + len(key)) % 4)) % 4
    return key + b"\x00" * pad


def _str_pair(key: str, value: str) -> bytes:
    """String 块：块头 + szKey + 字符串值（含终止符，32 位对齐）。

    规范要求：wValueLength 以「字数」计（UTF-16 字符数含终止符，不含填充），
    wType=1（文本）；wLength 为块实际总长（含 szKey/值的对齐填充）。
    """
    key_b = _key_field(key)
    val_raw = value.encode("utf-16-le") + b"\x00\x00"
    val_b = _align32(val_raw)
    wlen = 6 + len(key_b) + len(val_b)
    return struct.pack("<HHH", wlen, len(val_raw) // 2, 1) + key_b + val_b


def _string_block(fields: dict, lang_id: int, codepage: int = 1200) -> bytes:
    """StringFileInfo 块：块头(wValueLength=0,wType=1) + StringTable + 各 String。

    语表键按规范为 8 个十六进制字符 f"{lang_id:04x}{codepage:04x}"
    （如 "040904b0"）；version.dll 查询子键时正是按 Translation 值以
    %04x%04x 格式推导，键长或格式不符都会导致字段查询失败。
    """
    key_b = _key_field("StringFileInfo")
    table_key_b = _key_field(f"{lang_id:04x}{codepage:04x}")
    strings = b"".join(_str_pair(k, v) for k, v in fields.items())
    table = struct.pack("<HHH", 6 + len(table_key_b) + len(strings), 0, 1) \
        + table_key_b + strings
    return struct.pack("<HHH", 6 + len(key_b) + len(table), 0, 1) + key_b + table


def _var_block(lang_id: int, codepage: int = 1200) -> bytes:
    """VarFileInfo 块：块头(wValueLength=0,wType=0) + Var('Translation') 子块。

    Var 子块 wValueLength 以字数计（Translation 为 4 字节 = 2 字），wType=0（二进制）。
    """
    key_b = _key_field("VarFileInfo")
    sub_key_b = _key_field("Translation")
    val = struct.pack("<HH", lang_id, codepage)
    var = struct.pack("<HHH", 6 + len(sub_key_b) + len(val), len(val) // 2, 0) \
        + sub_key_b + val
    return struct.pack("<HHH", 6 + len(key_b) + len(var), 0, 0) + key_b + var


def build_versioninfo(fields: dict, file_version_ms: int = 0, file_version_ls: int = 0,
                      lang_id: int = 0x0409, codepage: int = 1200) -> bytes:
    """构建完整 VS_VERSIONINFO 资源二进制（version.dll 可权威解析）。

    结构（MS PE 规范）：
      VS_VERSIONINFO 块头(wValueLength=52, wType=0) + "VS_VERSION_INFO"
        + VS_FIXEDFILEINFO(52B, 首字段 dwSignature=0xFEEF04BD)
        + StringFileInfo(wType=1) + VarFileInfo(wType=0)
    各块 wLength 与实际写入字节数严格一致（含全部对齐填充）。
    """
    signature = 0xFEEF04BD
    struct_version = 0x00010000
    flags_mask = 0x0000003F
    fixed = struct.pack(
        "<13I",
        signature,          # dwSignature（必须位于偏移 0，version.dll 依此校验）
        struct_version,     # dwStrucVersion
        file_version_ms,    # dwFileVersionMS
        file_version_ls,    # dwFileVersionLS
        file_version_ms,    # dwProductVersionMS
        file_version_ls,    # dwProductVersionLS
        flags_mask,         # dwFileFlagsMask
        0,                  # dwFileFlags
        0x00040004,         # dwOS = VOS_NT_WINDOWS32
        0x00000001,         # dwFileType = VFT_APP
        0,                  # dwFileSubtype
        0, 0,               # dwFileDateMS/LS
    )
    ffi = _key_field("VS_VERSION_INFO")  # 6 + 32 字节键名整体对齐 → 值落在 32 位边界
    body = _string_block(fields, lang_id, codepage) + _var_block(lang_id, codepage)
    total = 6 + len(ffi) + len(fixed) + len(body)
    header = struct.pack("<HHH", total, len(fixed), 0)  # wValueLength=52, wType=0
    return header + ffi + fixed + body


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
    """从 exe 提取第一个图标组并保存为 .ico（多尺寸完整导出）。"""
    if not extract_icon_ico(exe_path, ico_out_path):
        raise OSError("没有可提取的图标")


def read_versioninfo_fields(exe_path: str) -> dict | None:
    """用 version.dll 读取 exe 的 StringFileInfo 键值（权威解析）。

    返回 {"FileVersion":..., "ProductName":..., ..., "_translation": "040904b0"}
    或 None（无版本资源 / 解析失败）。
    """
    version = ctypes.WinDLL("version.dll", use_last_error=True)
    size = version.GetFileVersionInfoSizeW(exe_path, None)
    if not size:
        return None
    buf = ctypes.create_string_buffer(size)
    if not version.GetFileVersionInfoW(exe_path, 0, size, buf):
        return None
    val = ctypes.c_void_p()
    vlen = ctypes.c_int()
    if not version.VerQueryValueW(buf, "\\VarFileInfo\\Translation",
                                 ctypes.byref(val), ctypes.byref(vlen)) or not vlen.value:
        return None
    lang, cp = ctypes.cast(val, ctypes.POINTER(ctypes.c_uint16 * 2)).contents
    translation = f"{lang:04x}{cp:04x}"
    out: dict = {}
    for key in ("FileVersion", "ProductVersion", "CompanyName", "FileDescription",
                "ProductName", "Comments", "LegalCopyright", "LegalTrademarks",
                "InternalName", "OriginalFileName", "SpecialBuild", "PrivateBuild"):
        sub = f"\\StringFileInfo\\{translation}\\{key}"
        if version.VerQueryValueW(buf, sub, ctypes.byref(val), ctypes.byref(vlen)) \
                and val.value:
            out[key] = ctypes.wstring_at(val.value)
    out["_translation"] = translation
    return out
