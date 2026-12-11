"""SFX 构建引擎（对应原版 _Make_SFX / _Build_EXE / _Test）。

流程：校验路径 → 7z 打包（或用现成压缩包）→ 写临时配置 →
替换图标 / 版本信息 → UPX 压缩 → 模块+配置+压缩包 拼接为 exe。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile

from .config_builder import SFXProject, build_config, format_path_data

LEVEL_MAP = {
    "Store": "-mx=0", "Fastest": "-mx=1", "Fast": "-mx=3",
    "Normal": "-mx=5", "Maximum": "-mx=7", "Ultra": "-mx=9",
}
METHOD_MAP = {
    "LZMA": "-m0=LZMA", "LZMA2": "-m0=LZMA2", "PPMd": "-m0=PPMd",
    "BZip2": "-m0=BZip2", "Deflate": "-m0=Deflate", "Deflate64": "-m0=Deflate64",
}
DICT_MAP = {
    "1 MB": "-md=1m", "2 MB": "-md=2m", "4 MB": "-md=4m", "8 MB": "-md=8m",
    "16 MB": "-md=16m", "32 MB": "-md=32m", "64 MB": "-md=64m",
    "128 MB": "-md=128m", "256 MB": "-md=256m",
}


class MakeSFXError(Exception):
    """构建失败异常；message 为 UI 层用于 TR 映射的错误键。"""

    def __init__(self, message, *args):
        self.message = message
        super().__init__(message, *args)


def _7z_args(p: SFXProject) -> str:
    """对应原版 _ConvertArcValues：压缩参数映射。"""
    args = []
    args.append(LEVEL_MAP.get(p.sz_level, "-mx=9"))
    if p.sz_level != "Store":
        if p.sz_method in METHOD_MAP:
            args.append(METHOD_MAP[p.sz_method])
        if p.sz_dict in DICT_MAP:
            args.append(DICT_MAP[p.sz_dict])
        if p.sz_block == "Solid":
            args.append("-ms=on")
    return " ".join(args)


class SFXBuilder:
    """执行一次 SFX 构建。通过回调 report(text, kind) 输出日志。"""

    def __init__(self, project: SFXProject, app_dir: str, report=None):
        self.p = project
        self.app_dir = app_dir
        self.third_party = os.path.join(app_dir, "3rdParty")
        self.modules_dir = os.path.join(self.third_party, "Modules")
        self.upx_exe = os.path.join(self.third_party, "UPX", "upx.exe")
        self.report = report or (lambda *args, **kwargs: None)

    def _write_cfg(self, path: str, text: str) -> None:
        with open(path, "w", encoding="utf-8-sig", newline="\r\n") as f:
            f.write(text)

    def build(self) -> str:
        """执行构建，返回输出 exe 路径；失败抛 MakeSFXError。"""
        p = self.p
        archive = p.archive
        sfx_module = p.sfx_module
        exe_name = p.sfx_name
        exe_icon = p.sfx_icon
        ext_cfg = p.ext_cfg_file

        if p.use_ext_cfg and not os.path.isfile(ext_cfg):
            raise MakeSFXError("external_config_missing")
        # 自动确定输出路径
        if not exe_name and archive and os.path.isfile(archive):
            base = os.path.splitext(archive)[0]
            exe_name = base + ".exe"
        if not exe_name or os.path.dirname(exe_name) == "":
            raise MakeSFXError("sfx_name_bad")
        # 修正模块路径
        if p.use_default_module:
            sfx_module = os.path.join(self.modules_dir, p.default_module + ".sfx")
        if not sfx_module:
            raise MakeSFXError("sfxmod_missing")
        if not os.path.isfile(sfx_module) or not sfx_module.lower().endswith(".sfx"):
            raise MakeSFXError("sfxmod_bad")
        if not exe_name.lower().endswith(".exe"):
            exe_name += ".exe"
        # 压缩包来源
        has_files = len(p.files_to_archive) > 0
        has_arc = bool(archive) and os.path.isfile(archive)
        if not has_files and not has_arc:
            raise MakeSFXError("no_archive")
        if has_files and has_arc:
            # UI 层应提前询问；引擎默认用现成压缩包
            arc_type = 1
        elif has_arc:
            arc_type = 1
        else:
            arc_type = 2

        tmpdir = tempfile.mkdtemp(prefix="7zSFXBuilder_")
        try:
            self.report("prepare", 0)
            archive_path = archive if arc_type == 1 else os.path.join(tmpdir, "CustomArc.7z")
            if arc_type == 2:
                self.report("create_arc", 0)
                sevenzip = self._get_7zip()
                lst = os.path.join(tmpdir, "ArcFList.lst")
                lines = []
                for f in p.files_to_archive:
                    if os.path.exists(f):
                        lines.append(f'"{f}"')
                    else:
                        self.report("file_missing", 2, f)
                if not lines:
                    raise MakeSFXError("arc_fail")
                with open(lst, "w", encoding="utf-8") as f:
                    f.write("\r\n".join(lines))
                cmd = [sevenzip, "a", archive_path, "@" + lst] + _7z_args(p).split()
                r = subprocess.run(cmd, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
                # subprocess 列表传参下不可加字面引号：7z 收到的 @listfile 参数
                # 会带引号而被 CommandLineToArgvW 误解析（原版单字符串 RunWait 可用）
                if r.returncode != 0 or not os.path.isfile(archive_path):
                    self.report("arc_fail", 2)
                    raise MakeSFXError("arc_fail")
                self.report("arc_ok", 0)

            cfg_path = os.path.join(tmpdir, "config.txt")
            if p.use_ext_cfg:
                with open(ext_cfg, "r", encoding="utf-8-sig", errors="replace") as f:
                    ext_text = f.read()
                from .config_builder import CFG_FOOTER, CFG_HEADER
                if CFG_HEADER not in ext_text or CFG_FOOTER not in ext_text:
                    raise MakeSFXError("ext_cfg_invalid")
                self._write_cfg(cfg_path, ext_text)
            else:
                _, full = build_config(p, include_extra=False)
                self._write_cfg(cfg_path, full)

            self.report("icon", 0)
            if exe_icon and os.path.isfile(exe_icon):
                tmp_sfx = os.path.join(tmpdir, "module.sfx")
                shutil.copy2(sfx_module, tmp_sfx)
                from . import win_resources
                try:
                    win_resources.update_icon(tmp_sfx, exe_icon)
                    self.report("icon_ok", 1)
                except Exception:
                    self.report("icon_fail", 2)
                sfx_module = tmp_sfx
            else:
                tmp_sfx = os.path.join(tmpdir, "module.sfx")
                shutil.copy2(sfx_module, tmp_sfx)
                sfx_module = tmp_sfx

            if p.include_version and not p.version_info.is_empty():
                self.report("version", 0)
                from . import win_resources
                vi = p.version_info
                try:
                    win_resources.update_versioninfo(
                        sfx_module, vi.res_keys(), vi.file_version)
                    self.report("version_ok", 1)
                except Exception:
                    self.report("version_fail", 2)

            if p.use_upx:
                self.report("upx", 0)
                if os.path.isfile(self.upx_exe):
                    r = subprocess.run([self.upx_exe] + p.upx_commands.split() + [sfx_module],
                                       capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
                    if r.returncode != 0:
                        self.report("upx_fail", 2)
                        raise MakeSFXError("upx_fail")
                    self.report("upx_ok", 1)
                else:
                    self.report("upx_fail", 2)

            self.report("build", 0)
            os.makedirs(os.path.dirname(os.path.abspath(exe_name)), exist_ok=True)
            with open(exe_name, "wb") as out:
                for part in (sfx_module, cfg_path, archive_path):
                    if part and os.path.isfile(part):
                        with open(part, "rb") as f:
                            shutil.copyfileobj(f, out, 1024 * 1024)
            if not os.path.isfile(exe_name):
                raise MakeSFXError("build_fail")
            self.report("done", 1, exe_name)
            return exe_name
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def _get_7zip(self) -> str:
        path = os.path.join(self.third_party, "7z.exe")
        if not os.path.isfile(path):
            self.report("no_7z", 2)
            raise MakeSFXError("no_7z")
        return path


TEST_CMDS = {
    1: " -sfxtest:D:B -sfxconfig:\"",   # 开始说明
    2: " -sfxtest:D:P -sfxconfig:\"",   # 路径说明
    3: " -sfxtest:D:E:300 -sfxconfig:\"",  # 解压说明
    4: " -sfxtest:D:C -sfxconfig:\"",   # 取消说明
    5: " -sfxtest:D:F -sfxconfig:\"",   # 结束说明
    6: " -sfxtest:D:H -sfxconfig:\"",   # 帮助说明
}


def run_test(app_dir: str, config_text: str, d_index: int) -> int:
    """用 TEST.SFX 测试对话框文本（对应原版 _Test）。返回测试进程 PID。"""
    third_party = os.path.join(app_dir, "3rdParty")
    test_sfx = os.path.join(third_party, "TEST.SFX")
    if not os.path.isfile(test_sfx):
        raise MakeSFXError("sfxmod_missing")
    tmpdir = tempfile.mkdtemp(prefix="7zSFXBuilderTest_")
    cfg = os.path.join(tmpdir, "test.txt")
    with open(cfg, "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(config_text)
    cmd = [test_sfx, TEST_CMDS[d_index] + cfg + '"']
    proc = subprocess.Popen(cmd, cwd=tmpdir)
    return proc.pid
