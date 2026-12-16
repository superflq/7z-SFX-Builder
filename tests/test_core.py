# -*- coding: utf-8 -*-
"""核心模块单元测试：config_builder / config_loader / settings / win_resources。

运行：python tests/test_core.py
"""
import ctypes
import os
import shutil
import struct
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 7zSFXBuilderPy
APP_DIR = ROOT  # 仓库根（3rdParty / Icon / Settings.ini 均在仓库内）  # 7z SFX Builder 根目录（含 3rdParty / Settings.ini / Icon）
sys.path.insert(0, ROOT)

from app.config_builder import (  # noqa: E402
    CFG_FOOTER, CFG_HEADER, DeleteEntry, EnvEntry, RunEntry, ShortcutEntry,
    SFXProject, VersionInfo, build_config, detect_cfg_valid,
)
from app.config_loader import parse_config  # noqa: E402
from app.settings import Settings  # noqa: E402
from app import win_resources  # noqa: E402

# 「真实原版配置」基准：fixtures 内的 GBK 原版样式 ini（入库、跨环境一致）
REAL_INI = os.path.join(ROOT, "tests", "fixtures", "Settings.ini")
MODULE = os.path.join(APP_DIR, "3rdParty", "Modules", "7zsd_LZMA2.sfx")
ICON = os.path.join(APP_DIR, "Icon", "icon.ico")
# 24px 小图标（原仓库资源，约 3.6KB）：资源替换测试用它，
# 避免大图标（icon.ico 约 136KB）天然超出「文件不应异常膨胀」的体积容差断言。
ICON_SMALL = os.path.join(APP_DIR, "Icon", "icon_24x24.ico")


class VS_FIXEDFILEINFO(ctypes.Structure):
    """version.dll 返回的根值结构（"\\\\" 查询结果），字段顺序按 MS PE 规范。"""
    _fields_ = [
        ("dwSignature", ctypes.c_uint32),
        ("dwStrucVersion", ctypes.c_uint32),
        ("dwFileVersionMS", ctypes.c_uint32),
        ("dwFileVersionLS", ctypes.c_uint32),
        ("dwProductVersionMS", ctypes.c_uint32),
        ("dwProductVersionLS", ctypes.c_uint32),
        ("dwFileFlagsMask", ctypes.c_uint32),
        ("dwFileFlags", ctypes.c_uint32),
        ("dwOS", ctypes.c_uint32),
        ("dwFileType", ctypes.c_uint32),
        ("dwFileSubtype", ctypes.c_uint32),
        ("dwFileDateMS", ctypes.c_uint32),
        ("dwFileDateLS", ctypes.c_uint32),
    ]


def keys_of(text):
    """提取配置文本中每行的 Key（不含 7zSFXBuilder_ 附加行之外的全部键）。"""
    out = []
    for line in text.replace("\r\n", "\n").split("\n"):
        if line.startswith(";") or not line.strip():
            continue
        out.append(line.split("=", 1)[0])
    return out


class TestRoundtrip(unittest.TestCase):
    """build_config ↔ parse_config 全字段往返。"""

    def _full_project(self):
        p = SFXProject()
        p.overwrite_mode = 1
        p.skip_locked = True
        p.install_mode = 1
        p.install_path = "C:\\Program Files\\QA Test"
        p.temp_mode = False
        p.gui_flags = "128+1024"
        p.misc_flags = "4+8"
        p.self_delete = True
        p.bpt_enabled, p.bpt = True, 30
        p.xdw_enabled, p.xdw = True, 500
        p.xpw_enabled, p.xpw = True, 320
        p.vns_enabled, p.vns = True, 1
        p.win_title = "QA 安装程序"
        p.xpath_title = "选择路径"
        p.extract_title = "正在解压"
        p.error_title = "错误"
        p.warn_title = "警告"
        p.pwd_title = "密码"
        p.pwd_text = "请输入密码"
        p.extract_cancel_text = "取消"
        p.begin_prompt = "是否开始安装？\n第二行提示"
        p.extract_path_text = "解压到："
        p.extract_dialog_text = "解压对话框说明"
        p.cancel_prompt = "确定要取消吗？"
        p.finish_message = "安装完成！"
        p.help_text = "帮助文本"
        p.env_entries = [EnvEntry("QA_VAR", "hello"), EnvEntry("QA_VAR2", "world")]
        p.run_entries = [
            RunEntry(param="RunProgram", prefix="fm20:hidcon:",
                     file="setup.exe", command="/S", quote=True),
            RunEntry(param="RunProgram2", prefix="",
                     file="C:\\Program Files\\App\\run.exe", command="/u admin", quote=True),
            RunEntry(param="RunProgram3", prefix="nowait:",
                     file="run.bat", command="", quote=False),
            RunEntry(param="ExecuteFile", prefix="", file="inst.exe",
                     command="-q", quote=True),
        ]
        p.delete_entries = [
            DeleteEntry(path="C:\\Temp\\垃圾临时文件.txt", quote=True),
            DeleteEntry(param="Delete2", path="temp.log", quote=False),
        ]
        p.shortcut_entries = [
            ShortcutEntry(position="Du", source="{%T}\\app.exe", command="",
                          target="{%Desktop}", desc="QA 快捷方式", name="QA 工具",
                          workdir="{%T}", iconfile="{%T}\\app.exe", iconindex="0"),
        ]
        p.files_to_archive = ["C:\\数据\\测试文档.txt", "C:\\data\\file_a.bin"]
        p.sz_level, p.sz_method, p.sz_dict, p.sz_block = "Ultra", "LZMA2", "64 MB", "Solid"
        p.include_version = True
        p.version_info = VersionInfo(
            file_version="1.2.3.4", company_name="QA 公司", comments="注释",
            file_description="QA 测试", product_version="1.2.3.4",
            product_name="QA Product", legal_copyright="© QA",
            legal_trademarks="TM", internal_name="qa_internal",
            original_file_name="qa.exe", special_build="SB", private_build="PB")
        return p

    def test_roundtrip_full(self):
        p = self._full_project()
        basic, full = build_config(p, include_extra=True)
        self.assertTrue(detect_cfg_valid(basic))
        self.assertTrue(detect_cfg_valid(full))
        self.assertIn(CFG_HEADER, full.splitlines()[0])

        q = parse_config(full, SFXProject())
        # 主菜单页
        self.assertEqual(q.overwrite_mode, 1)
        self.assertTrue(q.skip_locked)
        self.assertEqual(q.install_mode, 1)
        self.assertEqual(q.install_path, "C:\\Program Files\\QA Test")
        self.assertFalse(q.temp_mode)
        self.assertEqual(q.gui_flags, "128+1024")
        self.assertEqual(q.misc_flags, "4+8")
        self.assertTrue(q.self_delete)
        self.assertEqual((q.bpt_enabled, q.bpt), (True, 30))
        self.assertEqual((q.xdw_enabled, q.xdw), (True, 500))
        self.assertEqual((q.xpw_enabled, q.xpw), (True, 320))
        self.assertEqual((q.vns_enabled, q.vns), (True, 1))
        # 标题\文本页
        for attr in ("win_title", "xpath_title", "extract_title", "error_title",
                     "warn_title", "pwd_title", "pwd_text", "extract_cancel_text"):
            self.assertEqual(getattr(q, attr), getattr(p, attr), attr)
        # 对话框页（含多行 BeginPrompt）
        for attr in ("begin_prompt", "extract_path_text", "extract_dialog_text",
                     "cancel_prompt", "finish_message", "help_text"):
            self.assertEqual(getattr(q, attr), getattr(p, attr), attr)
        # 环境变量
        self.assertEqual([(e.name, e.value) for e in q.env_entries],
                         [("QA_VAR", "hello"), ("QA_VAR2", "world")])
        # 运行条目（含 fm20:/hidcon: 前缀、引号、ExecuteFile）
        # 注：parse_config 会把 ExecuteFile 置于列表首位（对应原版 $uEXC 先于 $uRUN）
        by_param = {e.param: e for e in q.run_entries}
        self.assertEqual(len(q.run_entries), 4)
        self.assertEqual(set(by_param),
                         {"RunProgram", "RunProgram2", "RunProgram3", "ExecuteFile"})
        e0 = by_param["RunProgram"]
        self.assertEqual((e0.param, e0.prefix, e0.file, e0.command, e0.quote),
                         ("RunProgram", "fm20:hidcon:", "setup.exe", "/S", True))
        e1 = by_param["RunProgram2"]
        self.assertEqual((e1.file, e1.command, e1.quote),
                         ("C:\\Program Files\\App\\run.exe", "/u admin", True))
        e2 = by_param["RunProgram3"]
        self.assertEqual((e2.prefix, e2.file, e2.quote), ("nowait:", "run.bat", False))
        e3 = by_param["ExecuteFile"]
        self.assertEqual((e3.param, e3.file, e3.command), ("ExecuteFile", "inst.exe", "-q"))
        # 删除条目（引号 / 不带引号 / 中文路径）
        self.assertEqual(len(q.delete_entries), 2)
        d0 = q.delete_entries[0]
        self.assertEqual((d0.path, d0.quote), ("C:\\Temp\\垃圾临时文件.txt", True))
        d1 = q.delete_entries[1]
        self.assertEqual((d1.param, d1.path, d1.quote), ("Delete2", "temp.log", False))
        # 快捷方式 10 列
        self.assertEqual(len(q.shortcut_entries), 1)
        s = q.shortcut_entries[0]
        self.assertEqual((s.position, s.source, s.desc, s.name, s.workdir,
                          s.iconfile, s.iconindex),
                         ("Du", "{%T}\\app.exe", "QA 快捷方式", "QA 工具",
                          "{%T}", "{%T}\\app.exe", "0"))
        # 附加行
        self.assertEqual(q.files_to_archive, p.files_to_archive)
        self.assertEqual((q.sz_level, q.sz_method, q.sz_dict, q.sz_block),
                         ("Ultra", "LZMA2", "64 MB", "Solid"))
        self.assertTrue(q.include_version)
        self.assertEqual(q.version_info, p.version_info)
        # 二次往返（稳定性）
        _, full2 = build_config(q, include_extra=True)
        q2 = parse_config(full2, SFXProject())
        self.assertEqual(q2.run_entries, q.run_entries)
        self.assertEqual(q2.delete_entries, q.delete_entries)
        self.assertEqual(q2.shortcut_entries, q.shortcut_entries)
        self.assertEqual(q2.version_info, q.version_info)

    def test_roundtrip_placeholder_64(self):
        """GUIFlags 含 64 时，空 BeginPrompt/ExtractPathText 以空格占位（原版行为）。"""
        p = SFXProject()
        p.gui_flags = "64+2048"
        p.temp_mode = False
        p.install_path = "C:\\X"
        basic, _ = build_config(p, include_extra=False)
        self.assertIn('BeginPrompt=" "', basic)
        self.assertIn('ExtractPathText=" "', basic)
        q = parse_config(basic, SFXProject())
        self.assertEqual(q.begin_prompt, " ")
        self.assertEqual(q.extract_path_text, " ")
        # 无 64 且无 128 时占位空格应被清空（对应 au3:1492-1498 else 分支）
        p2 = SFXProject()
        p2.gui_flags = "2+4"
        p2.begin_prompt = " "
        p2.extract_path_text = " "
        basic2, _ = build_config(p2, include_extra=False)
        self.assertNotIn("BeginPrompt=", basic2)
        self.assertNotIn("ExtractPathText=", basic2)
        # 含 128 但无 64：BeginPrompt 清空、ExtractPathText 占位保留（au3:1494-1495）
        p3 = SFXProject()
        p3.gui_flags = "128+1024"
        p3.begin_prompt = " "
        p3.extract_path_text = " "
        basic3, _ = build_config(p3, include_extra=False)
        self.assertNotIn("BeginPrompt=", basic3)
        self.assertIn('ExtractPathText=" "', basic3)


class TestOriginalOrder(unittest.TestCase):
    """与原版 .au3 _Update 的行顺序对照抽查。

    原版拼接顺序（7z SFX Builder.au3:1614）：
      $uMain = $uENV & $uInstPath & $uTT[1](Title) & $uDLG[0](对话框+BPT/XDW/XPW)
               & $uGM & $uGF & $uMF & $uOM & $uSelfDel
               & $uTT[0](其余标题) & $uEXC & $uRUN & $uDEL & $uSHC & $uVNS
    """

    EXPECTED = [
        "SetEnvironment", "InstallPath", "Title",
        "BeginPrompt", "ExtractPathText", "ExtractDialogText", "CancelPrompt",
        "FinishMessage", "HelpText", "BeginPromptTimeout", "ExtractDialogWidth",
        "ExtractPathWidth",
        "GUIMode", "GUIFlags", "MiscFlags", "OverwriteMode", "SelfDelete",
        "ExtractPathTitle", "ExtractTitle", "ErrorTitle", "WarningTitle",
        "PasswordTitle", "PasswordText", "ExtractCancelText",
        "ExecuteFile", "ExecuteParameters", "RunProgram", "Delete", "Shortcut",
        "VolumeNameStyle",
    ]

    def _project(self):
        p = SFXProject()
        p.env_entries = [EnvEntry("V", "1")]
        p.install_path = "C:\\Test App"
        p.temp_mode = False
        p.win_title = "标题"
        p.begin_prompt = "开始？"
        p.extract_path_text = "路径："
        p.extract_dialog_text = "解压"
        p.cancel_prompt = "取消？"
        p.finish_message = "完成"
        p.help_text = "帮助"
        p.bpt_enabled, p.bpt = True, 15
        p.xdw_enabled, p.xdw = True, 480
        p.xpw_enabled, p.xpw = True, 300
        p.install_mode = 1
        p.gui_flags = "128+1024"
        p.misc_flags = "4"
        p.overwrite_mode, p.skip_locked = 1, True
        p.self_delete = True
        p.xpath_title = "路径标题"
        p.extract_title = "解压标题"
        p.error_title = "错误标题"
        p.warn_title = "警告标题"
        p.pwd_title = "密码标题"
        p.pwd_text = "密码文本"
        p.extract_cancel_text = "取消文本"
        p.run_entries = [RunEntry(param="ExecuteFile", file="a.exe", command="", quote=True),
                         RunEntry(param="RunProgram", file="b.exe", command="/S", quote=True)]
        p.delete_entries = [DeleteEntry(path="tmp.log", quote=False)]
        p.shortcut_entries = [ShortcutEntry(position="Du", source="{%T}\\a.exe",
                                            command="", target="{%Desktop}", desc="d",
                                            name="n", workdir="", iconfile="", iconindex="")]
        p.vns_enabled, p.vns = True, 1
        return p

    def test_line_order_matches_original(self):
        p = self._project()
        basic, _ = build_config(p, include_extra=False)
        actual = keys_of(basic)
        print("\n[原版期望顺序]", self.EXPECTED)
        print("[Py 版实际顺序]", actual)
        self.assertEqual(
            actual, self.EXPECTED,
            "Py 版生成配置的行顺序与原版 _Update (au3:1614) 不一致")

    def test_overwrite_mode_text(self):
        """原版 au3:1448-1450 生成 OverwriteMode="1+8"（Bug#2 修复后 Py 版一致）。"""
        p = SFXProject()
        p.overwrite_mode, p.skip_locked = 1, True
        basic, _ = build_config(p, include_extra=False)
        self.assertIn('OverwriteMode="1+8"', basic)
        p2 = SFXProject()
        p2.overwrite_mode, p2.skip_locked = 2, True
        basic2, _ = build_config(p2, include_extra=False)
        self.assertIn('OverwriteMode="2+8"', basic2)
        p3 = SFXProject()
        p3.overwrite_mode, p3.skip_locked = 0, True
        basic3, _ = build_config(p3, include_extra=False)
        self.assertIn('OverwriteMode="8"', basic3)
        # Py 自身解析往返（含 "+8" 形式）
        for txt in (basic, basic2, basic3):
            q = parse_config(txt, SFXProject())
        q = parse_config(basic, SFXProject())
        self.assertEqual((q.overwrite_mode, q.skip_locked), (1, True))
        q3 = parse_config(basic3, SFXProject())
        self.assertEqual((q3.overwrite_mode, q3.skip_locked), (0, True))


class TestGuiFlags(unittest.TestCase):
    """GUIFlags 三格式解析 + 档案往返。"""

    def test_guiflags_string_roundtrip(self):
        for gf in ("G2+4+16M8", "4029", "128+1024+64", ""):
            p = SFXProject()
            p.gui_flags = gf
            basic, _ = build_config(p, include_extra=False)
            q = parse_config(basic, SFXProject())
            self.assertEqual(q.gui_flags, gf, gf)

    def test_flags_profile_roundtrip(self):
        tmp = os.path.join(tempfile.mkdtemp(prefix="qa_flags_"), "settings.ini")
        st = Settings(tmp)
        st.save_gmflags(["G2+4+16M8", "4029"])
        self.assertEqual(st.load_gmflags(), ["G2+4+16M8", "4029"])


class TestSettingsCompat(unittest.TestCase):
    """读取真实原版 Settings.ini（GBK 编码），回写后原版可读。"""

    def test_read_real_ini(self):
        st = Settings(REAL_INI)
        self.assertEqual(st.encoding, "gb18030",
                         "真实 Settings.ini 应按 GBK/gb18030 读取")
        mru = st.load_mru()
        self.assertEqual(len(mru), 5, "MRUList 应有 5 条历史记录")
        print("\n[MRU]", mru)
        self.assertTrue(any('\u4e00' <= ch <= '\u9fff' for ch in mru[0]),
                        "中文/特殊字符不应乱码")
        presets = st.load_presets()
        self.assertEqual(len(presets), 2, "应读到 2 个预置")
        self.assertEqual(presets[0]["Name"], "Name123")
        self.assertEqual(presets[1]["Name"], "Name333")
        opts = st.load_main()
        self.assertEqual(opts["default_module"], "7zsd_LZMA2")
        self.assertEqual(opts["lang"], "Chinese")

    def test_gmflags_profiles_from_real_ini(self):
        """原版 [GuiFlags] 节存 2 个档案（key 1 和 2），Py 版应全部读出。"""
        st = Settings(REAL_INI)
        flags = st.load_gmflags()
        print("\n[GuiFlags 档案]", flags)
        self.assertEqual(len(flags), 2,
                         "原版 [GuiFlags] 有 2 个档案，load_gmflags 应全部返回")
        self.assertIn("G2+4+16+1024+4096M", flags)

    def test_write_back_readable(self):
        """回写副本后数据保持、编码保持 GBK 可读。"""
        tmp = os.path.join(tempfile.mkdtemp(prefix="qa_ini_"), "Settings_copy.ini")
        shutil.copy2(REAL_INI, tmp)
        st = Settings(tmp)
        st.save_mru(["D:\\新路径\\测试.exe"] + st.load_mru()[:4])
        st2 = Settings(tmp)
        mru = st2.load_mru()
        self.assertEqual(mru[0], "D:\\新路径\\测试.exe")
        self.assertEqual(len(mru), 5)
        self.assertTrue(any('\u4e00' <= ch <= '\u9fff' for ch in mru[1]),
                        "回写后原有中文不应乱码")
        self.assertEqual(st2.load_presets()[0]["Name"], "Name123")
        self.assertEqual(st2.load_main()["default_module"], "7zsd_LZMA2")
        # 编码保持：内容必须能按 gb18030 解码
        with open(tmp, "rb") as f:
            raw = f.read()
        raw.decode("gb18030")
        self.assertNotIn(b"\xef\xbb\xbf", raw, "不应引入 UTF-8 BOM")


class TestWinResources(unittest.TestCase):
    """在模块副本上替换图标与版本信息（不动真实模块）。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="qa_res_")
        self.sfx = os.path.join(self.tmp, "mod.sfx")
        shutil.copy2(MODULE, self.sfx)
        self.size0 = os.path.getsize(self.sfx)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_update_icon_and_versioninfo(self):
        self.assertTrue(os.path.isfile(ICON), "缺少 Icon/icon.ico")
        self.assertTrue(os.path.isfile(ICON_SMALL), "缺少 Icon/icon_24x24.ico")
        win_resources.update_icon(self.sfx, ICON_SMALL)
        fields = {
            "7zSFXBuilder_Res_FileVersion": "1.2.3.4",
            "7zSFXBuilder_Res_CompanyName": "QA 公司",
            "7zSFXBuilder_Res_Comments": "注释",
            "7zSFXBuilder_Res_FileDescription": "QA 测试模块",
            "7zSFXBuilder_Res_ProductVersion": "1.2.3.4",
            "7zSFXBuilder_Res_ProductName": "QA Product",
            "7zSFXBuilder_Res_LegalCopyright": "© QA",
            "7zSFXBuilder_Res_LegalTrademarks": "TM",
            "7zSFXBuilder_Res_InternalName": "qa_internal",
            "7zSFXBuilder_Res_OriginalFileName": "qa.exe",
            "7zSFXBuilder_Res_SpecialBuild": "SB",
            "7zSFXBuilder_Res_PrivateBuild": "PB",
        }
        win_resources.update_versioninfo(self.sfx, fields, "1.2.3.4")
        # PE 有效性
        with open(self.sfx, "rb") as f:
            head = f.read(2)
        self.assertEqual(head, b"MZ", "替换资源后应仍是有效 PE")
        size1 = os.path.getsize(self.sfx)
        print(f"\n[模块大小] {self.size0} -> {size1} 字节")
        self.assertLess(abs(size1 - self.size0), self.size0 * 0.5,
                        "资源替换后大小变化应在合理范围内")
        # LoadLibraryEx + EnumResourceNames 验证资源存在
        groups = win_resources.enum_resource_names(self.sfx, win_resources.RT_GROUP_ICON)
        versions = win_resources.enum_resource_names(self.sfx, win_resources.RT_VERSION)
        print("[RT_GROUP_ICON]", groups, "[RT_VERSION]", versions)
        self.assertTrue(groups, "替换后应存在 RT_GROUP_ICON")
        self.assertTrue(versions, "替换后应存在 RT_VERSION")
        # 版本字符串确实写入（用枚举到的 name/lang + FindResourceExW 精确读取）
        import ctypes
        k32 = ctypes.WinDLL("kernel32.dll")
        k32.LoadLibraryExW.restype = ctypes.c_void_p  # 64 位 HANDLE 不能按默认 c_int 截断
        k32.FindResourceExW.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                        ctypes.c_void_p, ctypes.c_void_p]
        k32.FindResourceExW.restype = ctypes.c_void_p
        k32.SizeofResource.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k32.SizeofResource.restype = ctypes.c_uint
        k32.LoadResource.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        k32.LoadResource.restype = ctypes.c_void_p
        k32.LockResource.argtypes = [ctypes.c_void_p]
        k32.LockResource.restype = ctypes.c_void_p
        k32.FreeLibrary.argtypes = [ctypes.c_void_p]
        hmod = k32.LoadLibraryExW(self.sfx, None, 2)
        self.assertTrue(hmod)
        try:
            name, lang = versions[0]
            name_arg = ctypes.c_wchar_p(name) if isinstance(name, str) else name
            hres = k32.FindResourceExW(hmod, win_resources.RT_VERSION,
                                       name_arg, lang if lang else 0x0409)
            if not hres:
                hres = k32.FindResourceExW(hmod, win_resources.RT_VERSION, name_arg, lang)
            self.assertTrue(hres, f"FindResourceExW 失败 name={name} lang={lang}")
            size = k32.SizeofResource(hmod, hres)
            hg = k32.LoadResource(hmod, hres)
            ptr = k32.LockResource(hg)
            data = ctypes.string_at(ptr, size)
            for value in ("QA 公司", "1.2.3.4", "QA Product"):
                self.assertIn(value.encode("utf-16-le"), data, f"版本字段 {value} 未写入")
        finally:
            k32.FreeLibrary(hmod)

    def test_versioninfo_parseable_by_version_dll(self):
        """version.dll 权威解析回归（P1）：块结构错误时 GetFileVersionInfoSizeW=0。

        断言链：GetFileVersionInfoSizeW>0 → GetFileVersionInfoW → VerQueryValueW
        取 \\（VS_FIXEDFILEINFO）、\\VarFileInfo\\Translation 与语表下的
        FileVersion/CompanyName，比对写入值。
        """
        from ctypes import wintypes as wt
        # 标准键名（VersionInfo.res_keys() 方案）：资源管理器/version.dll
        # 只按标准键名检索；7zSFXBuilder_Res_* 前缀键名仅用于配置附加行。
        fields = {
            "FileVersion": "2.3.4.5",
            "CompanyName": "QA 公司",
            "ProductName": "QA Product",
        }
        win_resources.update_versioninfo(self.sfx, fields, "2.3.4.5")

        version = ctypes.WinDLL("version.dll")
        version.GetFileVersionInfoSizeW.argtypes = [wt.LPCWSTR, ctypes.POINTER(wt.DWORD)]
        version.GetFileVersionInfoSizeW.restype = wt.DWORD
        version.GetFileVersionInfoW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID]
        version.GetFileVersionInfoW.restype = wt.BOOL
        version.VerQueryValueW.argtypes = [wt.LPCVOID, wt.LPCWSTR,
                                           ctypes.POINTER(ctypes.c_void_p),
                                           ctypes.POINTER(wt.UINT)]
        version.VerQueryValueW.restype = wt.BOOL

        # 1) 尺寸必须 >0（原缺陷：结构错误时返回 0，资源管理器版本页为空）
        size = version.GetFileVersionInfoSizeW(self.sfx, None)
        self.assertGreater(size, 0, "GetFileVersionInfoSizeW 应识别版本资源（>0）")
        buf = ctypes.create_string_buffer(size)
        self.assertTrue(version.GetFileVersionInfoW(self.sfx, 0, size, buf),
                        "GetFileVersionInfoW 读取应成功")

        lplen = wt.UINT(0)
        pval = ctypes.c_void_p()
        # 2) 根值 \：VS_FIXEDFILEINFO 签名与版本号
        self.assertTrue(version.VerQueryValueW(buf, "\\", ctypes.byref(pval),
                                               ctypes.byref(lplen)),
                        "查询 \\ 应返回 VS_FIXEDFILEINFO")
        self.assertEqual(lplen.value, 52, "根值长度应为 sizeof(VS_FIXEDFILEINFO)=52")
        ffi = VS_FIXEDFILEINFO.from_buffer_copy(ctypes.string_at(pval.value, 52))
        self.assertEqual(ffi.dwSignature, 0xFEEF04BD, "dwSignature 应为 0xFEEF04BD")
        ms, ls = win_resources._ver_to_dwords("2.3.4.5")
        self.assertEqual((ffi.dwFileVersionMS, ffi.dwFileVersionLS), (ms, ls))
        self.assertEqual((ffi.dwProductVersionMS, ffi.dwProductVersionLS), (ms, ls))

        # 3) 语表 Translation → 8 字符语表键 → 字符串字段
        self.assertTrue(version.VerQueryValueW(buf, "\\VarFileInfo\\Translation",
                                               ctypes.byref(pval), ctypes.byref(lplen)),
                        "查询 \\VarFileInfo\\Translation 应成功")
        words = ctypes.cast(pval.value, ctypes.POINTER(wt.WORD))
        lang, codepage = words[0], words[1]
        prefix = f"\\StringFileInfo\\{lang:04x}{codepage:04x}"
        for key, expect in (("FileVersion", "2.3.4.5"),
                            ("CompanyName", "QA 公司"),
                            ("ProductName", "QA Product")):
            self.assertTrue(version.VerQueryValueW(buf, f"{prefix}\\{key}",
                                                   ctypes.byref(pval), ctypes.byref(lplen)),
                            f"查询 {prefix}\\{key} 应成功")
            self.assertEqual(ctypes.wstring_at(pval.value), expect,
                             f"{key} 经 version.dll 读回应与写入值一致")


class TestExtractConfigText(unittest.TestCase):
    """内嵌配置提取（v3.2.0.1 回归：footer 行不得携带 7z 二进制尾巴）。"""

    def test_footer_truncated_to_marker(self):
        import unittest.mock as mock
        from app import sfx_splitter
        raw = (CFG_HEADER.encode("utf-8") + b"\n" + CFG_FOOTER.encode("utf-8")
               + b"7z\xbc\xaf\x27\x1c\x00\x04" + b"\x00" * 16)
        cfg = sfx_splitter.extract_config_text(raw)
        self.assertEqual(cfg.splitlines()[-1], CFG_FOOTER)

    def test_footer_with_bom_header(self):
        from app import sfx_splitter
        raw = (b"\xef\xbb\xbf" + CFG_HEADER.encode("utf-8")
               + b"\n" + CFG_FOOTER.encode("utf-8")
               + b"7z\xbc\xaf\x27\x1c")
        cfg = sfx_splitter.extract_config_text(raw)
        self.assertEqual(cfg.splitlines()[-1], CFG_FOOTER)

    def test_trailing_builder_lines_preserved(self):
        from app import sfx_splitter
        raw = (CFG_HEADER.encode("utf-8") + b"\n" + CFG_FOOTER.encode("utf-8")
               + b"7z\xbc\xaf\x27\x1c\n7zSFXBuilder_foo=1\n")
        cfg = sfx_splitter.extract_config_text(raw)
        self.assertIn("7zSFXBuilder_foo=1", cfg)

    def test_no_config_returns_none(self):
        from app import sfx_splitter
        self.assertIsNone(sfx_splitter.extract_config_text(b"MZ" + b"\x00" * 64))

    def test_split_sfx_creates_custom_work_dir(self):
        """split_sfx 传入不存在的自定义工作目录时应自动创建（健壮性回归）。"""
        import tempfile, shutil
        from app import sfx_splitter
        tmp = tempfile.mkdtemp(prefix="qa_split_dir_")
        try:
            exe = os.path.join(tmp, "fake.exe")
            raw = (b"MZ" + b"\x00" * 16 + CFG_HEADER.encode("utf-8")
                   + b"\nTitle=\"T\"\n" + CFG_FOOTER.encode("utf-8")
                   + b"7z\xbc\xaf\x27\x1c" + b"\x00" * 32)
            with open(exe, "wb") as f:
                f.write(raw)
            work = os.path.join(tmp, "not_exist_yet", "sfx_files")
            self.assertFalse(os.path.exists(work))
            parts = sfx_splitter.split_sfx(exe, work_dir=work)
            self.assertTrue(os.path.isdir(work))
            self.assertIsNotNone(parts)
            for k in ("module", "archive", "config"):
                self.assertTrue(os.path.isfile(parts[k]), k)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
