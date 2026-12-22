"""自解压文件选项对话框（对应原版截图 5/6/7/8）。

三个分组（按「解压模块 → 7-Zip → UPX」顺序排列）：
1. 使用下列自解压模块：扫描 3rdParty\\Modules\\*.sfx 供选择，
   选中结果保存到配置.ini（DefaultSFXMod）；信息按钮查看模块详情。
2. 7-Zip：路径默认 3rdParty\\7z.exe（界面按相对主程序目录简洁展示），
   可修改；「7-Zip 配置」对话框按最新 26.06 版本提供压缩等级 / 算法 /
   字典 / 固实块。
3. 用 UPX 压缩自解压模块：UPX 路径（默认 3rdParty\\upx.exe，可浏览
   修改）+ 参数下拉；按当前选定的 UPX 路径自动检测版本，提示
   --all-methods / --ultra-brute 等参数是否受支持（--all-methods 需 UPX >= 4.0）。
"""
from __future__ import annotations

import os
import re
import subprocess

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
)

from app.language import TR
from app.paths import display_path, resolve_path
from ui.icons import ICON_INK, get_icon

LEVELS = ["Store", "Fastest", "Fast", "Normal", "Maximum", "Ultra"]
# 26.06 模块支持 LZMA/LZMA2/PPMd/BZip2/Deflate/Deflate64 打包方法
METHODS = ["LZMA", "LZMA2", "PPMd", "BZip2", "Deflate", "Deflate64"]
DICTS = ["1 MB", "2 MB", "4 MB", "8 MB", "16 MB", "32 MB", "64 MB",
         "128 MB", "256 MB", "512 MB", "1536 MB"]
BLOCKS = ["Solid", "Non-solid", "1 MB", "2 MB", "4 MB", "8 MB", "16 MB",
          "32 MB", "64 MB"]
UPX_PRESETS = [
    "--best --all-methods", "--brute", "--ultra-brute",
    "-1", "-2", "-3", "-4", "-5", "-6", "-7", "-8", "-9", "--best",
]
# --all-methods / --ultra-brute 需要的最低 UPX 版本
_UPX_MIN_VER = {"--all-methods": (4, 0), "--ultra-brute": (3, 96)}


def _upx_version(upx_exe: str) -> tuple | None:
    """读取随包 UPX 版本，如 (5, 0, 2)；不可用返回 None。"""
    if not os.path.isfile(upx_exe):
        return None
    try:
        r = subprocess.run([upx_exe, "--version"], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)
        m = re.search(r"upx ([\d.]+)",
                      (r.stdout or b"").decode("utf-8", "replace"), re.I)
        if not m:
            return None
        return tuple(int(x) for x in m.group(1).split(".") if x.isdigit())
    except Exception:
        return None


class ZipConfigDialog(QDialog):
    """7-Zip 压缩配置（按 26.06 版本提供选项）。"""

    def __init__(self, parent=None, level="Ultra", method="LZMA2",
                 dict_size="64 MB", block="Solid"):
        super().__init__(parent)
        self.setWindowTitle(TR("sfxopt_title"))
        self.setMinimumWidth(360)
        lay = QVBoxLayout(self)
        form = QFormLayout()

        def _combo(items, current):
            cmb = QComboBox()
            cmb.addItems(items)
            cmb.setCurrentText(current if current in items else items[-1])
            cmb.setEditable(True)
            return cmb

        self.cmb_level = _combo(LEVELS, level)
        self.cmb_method = _combo(METHODS, method)
        self.cmb_dict = _combo(DICTS, dict_size)
        self.cmb_block = _combo(BLOCKS, block)
        form.addRow(TR("sfxopt_level"), self.cmb_level)
        form.addRow(TR("sfxopt_method"), self.cmb_method)
        form.addRow(TR("sfxopt_dict"), self.cmb_dict)
        form.addRow(TR("sfxopt_block"), self.cmb_block)
        lay.addLayout(form)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
        self.options: dict | None = None

    def accept(self):
        self.options = {
            "level": self.cmb_level.currentText().strip(),
            "method": self.cmb_method.currentText().strip(),
            "dict": self.cmb_dict.currentText().strip(),
            "block": self.cmb_block.currentText().strip(),
        }
        super().accept()

    @staticmethod
    def get_options(parent, level, method, dict_size, block):
        dlg = ZipConfigDialog(parent, level, method, dict_size, block)
        dlg.exec()
        return dlg if dlg.result() == QDialog.Accepted else None


# 兼容旧引用（tests / 其他模块可能用旧名）
SfxOptionsDialog = ZipConfigDialog


class SfxFileOptionsDialog(QDialog):
    """自解压文件选项（UPX / 自解压模块 / 7-Zip 三组）。"""

    def __init__(self, parent, app_dir: str, project):
        super().__init__(parent)
        self.app_dir = app_dir
        self.setWindowTitle(TR("btn_sfx_options"))
        self.setMinimumWidth(480)
        lay = QVBoxLayout(self)

        # ---- 自解压模块（第 1 组）----
        grp_mod = QGroupBox(TR("sfxopt_mod_group"))
        mod_lay = QVBoxLayout(grp_mod)
        self.chk_default_mod = QCheckBox(TR("sfxopt_use_default_mod"))
        self.chk_default_mod.setChecked(project.use_default_module)
        mod_lay.addWidget(self.chk_default_mod)
        mod_row = QHBoxLayout()
        self.cmb_mod = QComboBox()
        self.modules_dir = os.path.join(app_dir, "3rdParty", "Modules")

        def natural_key(name: str):
            # 按 "_" 分段排序：LZMA 系列整体排在 LZMA2 系列前，同系列内
            # Dialogs < x64，符合「按文件名看过去的顺序」。整段比较可避免
            # 字典序把 7zsd_LZMA2 插进 7zsd_LZMA_Dialogs 之间。
            return [seg.lower() for seg in name.split("_")]

        names = sorted((os.path.splitext(f)[0] for f in os.listdir(self.modules_dir)
                        if f.lower().endswith(".sfx")), key=natural_key) \
            if os.path.isdir(self.modules_dir) else []
        self.cmb_mod.addItems(names)
        if project.default_module in names:
            self.cmb_mod.setCurrentText(project.default_module)
        elif names:
            self.cmb_mod.setCurrentText(project.default_module or names[0])
        mod_row.addWidget(self.cmb_mod, 1)
        btn_info = QPushButton()
        btn_info.setObjectName("iconBtn")
        btn_info.setIcon(get_icon("info", 16, ICON_INK))
        btn_info.setToolTip(TR("sfxinfo_title"))
        btn_info.clicked.connect(self._on_module_info)
        mod_row.addWidget(btn_info)
        mod_lay.addLayout(mod_row)
        note = QLabel(TR("sfxopt_mod_note"))
        note.setWordWrap(True)
        note.setStyleSheet("color: #6b7280; font-size: 12px;")
        mod_lay.addWidget(note)
        lay.addWidget(grp_mod)

        # ---- 7-Zip（第 2 组）----
        grp_7z = QGroupBox("7-Zip")
        z7_lay = QVBoxLayout(grp_7z)
        p_row = QHBoxLayout()
        p_row.addWidget(QLabel(TR("sfxopt_7z_path")))
        self.inp_7z = QLineEdit(display_path(
            os.path.join(app_dir, "3rdParty", "7z.exe"), app_dir))
        p_row.addWidget(self.inp_7z, 1)
        btn_browse = QPushButton()
        btn_browse.setObjectName("iconBtn")
        btn_browse.setIcon(get_icon("folder", 16, ICON_INK))
        btn_browse.setToolTip(TR("browse"))
        btn_browse.clicked.connect(self._browse_7z)
        p_row.addWidget(btn_browse)
        btn_info_7z = QPushButton()
        btn_info_7z.setObjectName("iconBtn")
        btn_info_7z.setIcon(get_icon("info", 16, ICON_INK))
        btn_info_7z.setToolTip(TR("sfxinfo_title"))
        btn_info_7z.clicked.connect(lambda: self._show_tool_info(self.inp_7z))
        p_row.addWidget(btn_info_7z)
        z7_lay.addLayout(p_row)
        cfg_row = QHBoxLayout()
        btn_cfg = QPushButton(TR("sfxopt_7z_cfg"))
        btn_cfg.setIcon(get_icon("compress", 16, ICON_INK))
        btn_cfg.clicked.connect(self._on_zip_config)
        cfg_row.addWidget(btn_cfg)
        cfg_row.addStretch(1)
        z7_lay.addLayout(cfg_row)
        self.sz_opts = {"level": project.sz_level, "method": project.sz_method,
                        "dict": project.sz_dict, "block": project.sz_block}
        self.lbl_7z_cfg = QLabel(self._sz_summary())
        self.lbl_7z_cfg.setStyleSheet("color: #6b7280; font-size: 12px;")
        z7_lay.addWidget(self.lbl_7z_cfg)
        lay.addWidget(grp_7z)

        # ---- UPX（第 3 组：路径 + 压缩开关 + 参数）----
        grp_upx = QGroupBox(TR("sfxopt_upx_group"))
        upx_lay = QVBoxLayout(grp_upx)
        upx_row = QHBoxLayout()
        upx_row.addWidget(QLabel(TR("sfxopt_upx_path")))
        self.inp_upx_path = QLineEdit(display_path(
            os.path.join(app_dir, "3rdParty", "upx.exe"), app_dir))
        upx_row.addWidget(self.inp_upx_path, 1)
        btn_browse_upx = QPushButton()
        btn_browse_upx.setObjectName("iconBtn")
        btn_browse_upx.setIcon(get_icon("folder", 16, ICON_INK))
        btn_browse_upx.setToolTip(TR("browse"))
        btn_browse_upx.clicked.connect(self._browse_upx)
        upx_row.addWidget(btn_browse_upx)
        btn_info_upx = QPushButton()
        btn_info_upx.setObjectName("iconBtn")
        btn_info_upx.setIcon(get_icon("info", 16, ICON_INK))
        btn_info_upx.setToolTip(TR("sfxinfo_title"))
        btn_info_upx.clicked.connect(lambda: self._show_tool_info(self.inp_upx_path))
        upx_row.addWidget(btn_info_upx)
        upx_lay.addLayout(upx_row)
        self.inp_upx_path.editingFinished.connect(self._redetect_upx)
        self.chk_upx = QCheckBox(TR("sfxopt_use_upx"))
        self.chk_upx.setChecked(project.use_upx)
        upx_lay.addWidget(self.chk_upx)
        self.cmb_upx = QComboBox()
        self.cmb_upx.setEditable(True)
        self.cmb_upx.addItems(UPX_PRESETS)
        self.cmb_upx.setCurrentText(
            project.upx_commands if project.upx_commands in UPX_PRESETS
            or project.upx_commands else UPX_PRESETS[0])
        upx_lay.addWidget(self.cmb_upx)
        self.lbl_upx_note = QLabel()
        self.lbl_upx_note.setWordWrap(True)
        self.lbl_upx_note.setStyleSheet("color: #6b7280; font-size: 12px;")
        self._upx_ver = _upx_version(self._current_upx_exe())
        self._update_upx_note()
        self.cmb_upx.currentTextChanged.connect(lambda _t: self._update_upx_note())
        upx_lay.addWidget(self.lbl_upx_note)
        lay.addWidget(grp_upx)

        box = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    # ---- UPX ----
    def _current_upx_exe(self) -> str:
        """当前生效的 upx.exe：自定义路径存在则用之，否则回退随包路径。"""
        custom = resolve_path(self.inp_upx_path.text(), self.app_dir)
        if custom and os.path.isfile(custom):
            return custom
        return os.path.join(self.app_dir, "3rdParty", "upx.exe")

    def _redetect_upx(self):
        """UPX 路径变更后重新检测版本并刷新提示。"""
        self._upx_ver = _upx_version(self._current_upx_exe())
        self._update_upx_note()

    def _update_upx_note(self):
        ver = self._upx_ver
        cmds = self.cmb_upx.currentText()
        warnings = []
        if ver is None:
            warnings.append(TR("sfxopt_upx_missing"))
        else:
            ver_str = ".".join(map(str, ver))
            for opt, minv in _UPX_MIN_VER.items():
                if opt in cmds and ver < minv:
                    warnings.append(TR("sfxopt_upx_unsupported", opt, ver_str))
        if warnings:
            self.lbl_upx_note.setText("⚠ " + "；".join(warnings))
            self.lbl_upx_note.setStyleSheet("color: #d97706; font-size: 12px;")
        else:
            note = TR("sfxopt_upx_ok", ".".join(map(str, ver))) if ver \
                else TR("sfxopt_upx_missing")
            self.lbl_upx_note.setText(note)
            self.lbl_upx_note.setStyleSheet("color: #6b7280; font-size: 12px;")

    # ---- 模块 ----
    def _on_module_info(self):
        from ui.dialogs.sfx_info_dialog import SfxInfoDialog
        path = os.path.join(self.modules_dir,
                            self.cmb_mod.currentText() + ".sfx")
        if os.path.isfile(path):
            SfxInfoDialog(self, path).exec()

    def _show_tool_info(self, line_edit):
        """7-Zip / UPX 信息按钮：按当前输入框路径展示 PE 版本资源。"""
        from ui.dialogs.sfx_info_dialog import SfxInfoDialog
        path = resolve_path(line_edit.text(), self.app_dir)
        if os.path.isfile(path):
            SfxInfoDialog(self, path).exec()

    # ---- 7-Zip ----
    def _browse_7z(self):
        # 起点用当前展示值还原的绝对路径（.\3rdParty\7z.exe 直接传给
        # 文件对话框会相对进程 cwd 解析而落错目录）；选完回填简洁形式。
        start = resolve_path(self.inp_7z.text(), self.app_dir) or self.app_dir
        path, _ = QFileDialog.getOpenFileName(self, TR("browse"),
                                              start, TR("filter_exe"))
        if path:
            self.inp_7z.setText(display_path(path, self.app_dir))

    def _browse_upx(self):
        start = resolve_path(self.inp_upx_path.text(), self.app_dir) or self.app_dir
        path, _ = QFileDialog.getOpenFileName(self, TR("browse"),
                                              start, TR("filter_exe"))
        if path:
            self.inp_upx_path.setText(display_path(path, self.app_dir))
            self._redetect_upx()

    def _on_zip_config(self):
        dlg = ZipConfigDialog(self, self.sz_opts["level"], self.sz_opts["method"],
                              self.sz_opts["dict"], self.sz_opts["block"])
        if dlg.exec() == QDialog.Accepted and dlg.options:
            self.sz_opts = dlg.options
            self.lbl_7z_cfg.setText(self._sz_summary())

    def _sz_summary(self) -> str:
        o = self.sz_opts
        return TR("sfxopt_7z_summary", o["level"], o["method"], o["dict"], o["block"])

    def accept(self):
        self.options = {
            "use_upx": self.chk_upx.isChecked(),
            "upx_commands": self.cmb_upx.currentText().strip(),
            "use_default_mod": self.chk_default_mod.isChecked(),
            "default_module": self.cmb_mod.currentText().strip(),
            "7z_path": resolve_path(self.inp_7z.text(), self.app_dir),
            "upx_path": resolve_path(self.inp_upx_path.text(), self.app_dir),
            **self.sz_opts,
        }
        super().accept()
