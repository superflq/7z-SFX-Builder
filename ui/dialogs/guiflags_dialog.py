"""GUIFlags / MiscFlags 编辑对话框（15 + 4 项复选 + 档案管理，对应截图 12）。

约定：GuiFlagsDialog.get_flags(parent, gui_flags, misc_flags, settings=None)
-> 对话框实例或 None；Accepted 时读取 dlg.gui_flags / dlg.misc_flags。
档案字符串格式与原版一致：G1+2+4M1+2（存于 Settings.ini [GuiFlags] 节）。
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGroupBox, QHBoxLayout,
    QGridLayout, QLabel, QMessageBox, QPushButton, QScrollArea, QVBoxLayout,
    QWidget,
)

from app.language import TR

GM_BITS = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384]
MF_BITS = [1, 2, 4, 8]


def parse_gm(value: str) -> tuple[int, int]:
    """解析 GUIFlags/MiscFlags 文本 -> (gm_bits, mf_bits) 数值。

    兼容三种形式：纯数字 "22"、"1+2+4"、"G1+2M4"。
    """
    if not value:
        return 0, 0
    text = value.strip()
    g_part, m_part = text, ""
    if "G" in text or "M" in text:
        g_part = ""
        m_part = ""
        if "G" in text:
            after_g = text.split("G", 1)[1]
            g_part = after_g.split("M", 1)[0]
        if "M" in text:
            m_part = text.split("M", 1)[1]
            m_part = m_part.split("G", 1)[0]
    gm = mf = 0
    for token in g_part.split("+"):
        token = token.strip()
        if token.isdigit():
            gm |= int(token)
    for token in m_part.split("+"):
        token = token.strip()
        if token.isdigit():
            mf |= int(token)
    return gm, mf


def encode_gm(gm: int, mf: int) -> tuple[str, str]:
    """数值 -> "+"连接文本（与原版 _FlagsConfig 输出一致）。"""
    g = "+".join(str(b) for b in GM_BITS if gm & b)
    m = "+".join(str(b) for b in MF_BITS if mf & b)
    return g, m


class GuiFlagsDialog(QDialog):
    def __init__(self, parent=None, gui_flags: str = "", misc_flags: str = "",
                 settings=None):
        super().__init__(parent)
        self.setWindowTitle(TR("gm_title"))
        self.settings = settings
        gm, _ = parse_gm(gui_flags)   # GUIFlags 数值位
        mf = parse_gm("M" + misc_flags.strip().lstrip("M"))[1]   # MiscFlags 数值位
        self.gui_flags: str | None = None
        self.misc_flags: str | None = None

        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(4, 4, 4, 4)

        # 15 项 GUIFlags（两列网格，降低窗口高度）
        grp_gf = QGroupBox("GUIFlags")
        gf_grid = QGridLayout(grp_gf)
        gf_grid.setHorizontalSpacing(24)
        gf_grid.setVerticalSpacing(6)
        self.gm_checks = []
        labels = TR("gm_flags")
        for i, bit in enumerate(GM_BITS):
            chk = QCheckBox(labels[i] if i < len(labels) else str(bit))
            chk.setChecked(bool(gm & bit))
            gf_grid.addWidget(chk, i % 2, i // 2)
            self.gm_checks.append((bit, chk))
        lay.addWidget(grp_gf)

        # 4 项 MiscFlags（两列网格）
        grp_mf = QGroupBox("MiscFlags")
        mf_grid = QGridLayout(grp_mf)
        mf_grid.setHorizontalSpacing(24)
        mf_grid.setVerticalSpacing(6)
        self.mf_checks = []
        labels_m = TR("mf_flags")
        for i, bit in enumerate(MF_BITS):
            chk = QCheckBox(labels_m[i] if i < len(labels_m) else str(bit))
            chk.setChecked(bool(mf & bit))
            mf_grid.addWidget(chk, i % 2, i // 2)
            self.mf_checks.append((bit, chk))
        lay.addWidget(grp_mf)
        lay.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        # 档案管理
        if self.settings is not None:
            arch_row = QHBoxLayout()
            arch_row.addWidget(QLabel(TR("gm_archive")))
            self.cmb_arch = QComboBox()
            self._reload_archives()
            arch_row.addWidget(self.cmb_arch, 1)
            btn_new = QPushButton(TR("gm_new"))
            btn_new.clicked.connect(self.on_arch_save)
            btn_load = QPushButton(TR("gm_load"))
            btn_load.clicked.connect(self.on_arch_load)
            btn_del = QPushButton(TR("gm_delete"))
            btn_del.clicked.connect(self.on_arch_delete)
            arch_row.addWidget(btn_new)
            arch_row.addWidget(btn_load)
            arch_row.addWidget(btn_del)
            outer.addLayout(arch_row)

        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        outer.addWidget(box)

    # ---- 档案 ----
    def _reload_archives(self):
        self.cmb_arch.clear()
        items = self.settings.load_gmflags()
        for item in items:
            self.cmb_arch.addItem(item)

    def _encode_current(self) -> str:
        gm = sum(bit for bit, chk in self.gm_checks if chk.isChecked())
        mf = sum(bit for bit, chk in self.mf_checks if chk.isChecked())
        g, m = encode_gm(gm, mf)
        return "G" + g + "M" + m

    def on_arch_save(self):
        data = self._encode_current()
        items = self.settings.load_gmflags()
        if data not in items:
            items.append(data)
        self.settings.save_gmflags(items)
        self._reload_archives()
        self.cmb_arch.setCurrentText(data)

    def on_arch_load(self):
        data = self.cmb_arch.currentText()
        if not data:
            return
        gm, mf = parse_gm(data)
        for bit, chk in self.gm_checks:
            chk.setChecked(bool(gm & bit))
        for bit, chk in self.mf_checks:
            chk.setChecked(bool(mf & bit))

    def on_arch_delete(self):
        data = self.cmb_arch.currentText()
        if not data:
            return
        items = [i for i in self.settings.load_gmflags() if i != data]
        self.settings.save_gmflags(items)
        self._reload_archives()

    def accept(self):
        gm = sum(bit for bit, chk in self.gm_checks if chk.isChecked())
        mf = sum(bit for bit, chk in self.mf_checks if chk.isChecked())
        self.gui_flags, self.misc_flags = encode_gm(gm, mf)
        super().accept()

    @staticmethod
    def get_flags(parent, gui_flags: str, misc_flags: str, settings=None):
        dlg = GuiFlagsDialog(parent, gui_flags, misc_flags, settings)
        dlg.exec()
        return dlg if dlg.result() == QDialog.Accepted else None

