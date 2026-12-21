# -*- coding: utf-8 -*-
"""配置脚本语法高亮（ui/cfg_highlighter.py）单元测试。

用 QTextDocument + CfgHighlighter 直接驱动 highlightBlock，
按字符位置断言各结构（指令/键/字符串/变量/注释）的着色，无需真实窗口。

运行：
  QT_QPA_PLATFORM=offscreen python -m pytest tests/test_cfg_highlighter.py -q
"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from PySide6.QtGui import (
    QColor, QTextBlock, QTextCharFormat, QTextDocument,
)
from PySide6.QtWidgets import QApplication  # noqa: E402

from ui.cfg_highlighter import CfgHighlighter  # noqa: E402

SAMPLE = "\n".join([
    ';!@Install@!UTF-8!',
    'Title="My Installer"',
    'RunProgram="\\"setup.exe\\" /S"',
    'SetEnvironment="APPHOME={app}"',
    'Delete="%T%"',
    ';!@InstallEnd@!',
])


def _fmt_at(block: QTextBlock, pos: int):
    """返回覆盖 block 内 pos 字符的字符格式拷贝（无覆盖时返回 None）。

    注意：PySide6 中 layout().formats() 返回的 FormatRange.format 指向
    临时 C++ 对象，列表释放后即失效，必须在遍历时立即 QTextCharFormat() 拷贝。
    """
    for r in block.layout().formats():
        if r.start <= pos < r.start + r.length:
            return QTextCharFormat(r.format)
    return None


def _color(fmt) -> str:
    return fmt.foreground().color().name() if fmt else ""


class TestCfgHighlighter:
    @classmethod
    def setup_class(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        cls.doc = QTextDocument()
        cls.hl = CfgHighlighter(cls.doc)
        cls.doc.setPlainText(SAMPLE)
        cls.hl.rehighlight()  # 同步染色，便于断言
        cls.blocks = list(cls.doc.firstBlock())

    def _block(self, i: int) -> QTextBlock:
        b = self.doc.firstBlock()
        for _ in range(i):
            b = b.next()
        return b

    # ---------- 段落指令行 ----------
    def test_header_directive_gold_bold(self):
        b = self._block(0)
        fmt = _fmt_at(b, 0)
        assert _color(fmt) == "#9a6700"
        assert fmt.fontWeight() >= 700

    def test_footer_directive_gold_bold(self):
        b = self._block(5)
        fmt = _fmt_at(b, 0)
        assert _color(fmt) == "#9a6700"
        assert fmt.fontWeight() >= 700

    def test_directive_colors_full_line(self):
        """指令行整行同色（含 @!UTF-8! 尾部）。"""
        b = self._block(0)
        for pos in (0, 5, len(SAMPLE.splitlines()[0]) - 1):
            assert _color(_fmt_at(b, pos)) == "#9a6700"

    # ---------- 参数键 ----------
    def test_key_blue_bold(self):
        b = self._block(1)  # Title="My Installer"
        fmt = _fmt_at(b, 0)  # 'T' of Title
        assert _color(fmt) == "#0b57d0"
        assert fmt.fontWeight() >= 700

    def test_equals_sign_not_colored_as_key(self):
        b = self._block(1)
        # 键只染 'Title'（0..4），等号位于下标 5
        assert _color(_fmt_at(b, 5)) != "#0b57d0"

    def test_extra_lines_key_blue(self):
        """7zSFXBuilder_* 附加行键名同样按参数键着色。"""
        doc = QTextDocument()
        hl = CfgHighlighter(doc)
        doc.setPlainText("7zSFXBuilder_UseDefMod=7zsd_LZMA2")
        hl.rehighlight()
        assert _color(_fmt_at(doc.firstBlock(), 0)) == "#0b57d0"

    # ---------- 字符串值 ----------
    def test_quoted_value_dark_red(self):
        b = self._block(1)
        # 值里第一个引号字符位于下标 6
        assert _color(_fmt_at(b, 6)) == "#a31515"
        # 字符串中段同样染色
        assert _color(_fmt_at(b, 9)) == "#a31515"

    def test_escaped_quotes_stay_in_string_color(self):
        """RunProgram="\"setup.exe\" /S" 整段（含转义引号）按字符串染色。"""
        line = 'RunProgram="\\"setup.exe\\" /S"'
        doc = QTextDocument()
        hl = CfgHighlighter(doc)
        doc.setPlainText(line)
        hl.rehighlight()
        b = doc.firstBlock()
        # 键之后到行尾全部是字符串色（含 \" 与空格）
        for pos in range(len("RunProgram="), len(line)):
            assert _color(_fmt_at(b, pos)) == "#a31515", f"pos={pos}"

    # ---------- 变量引用 ----------
    def test_env_var_percent_purple(self):
        b = self._block(4)  # Delete="%T%"
        idx = b.text().index("%T%")
        assert _color(_fmt_at(b, idx)) == "#8250df"

    def test_brace_placeholder_purple_inside_string(self):
        b = self._block(3)  # SetEnvironment="APPHOME={app}"
        idx = b.text().index("{app}")
        assert _color(_fmt_at(b, idx)) == "#8250df"
        # 同一行字符串其余部分仍是字符串色
        q = b.text().index('"')
        assert _color(_fmt_at(b, q)) == "#a31515"

    # ---------- 注释 ----------
    def test_comment_gray_italic(self):
        doc = QTextDocument()
        hl = CfgHighlighter(doc)
        doc.setPlainText("; 这是普通注释")
        hl.rehighlight()
        fmt = _fmt_at(doc.firstBlock(), 0)
        assert _color(fmt) == "#6e7781"
        assert fmt.fontItalic()

    def test_plain_line_no_directive_color(self):
        """无引号裸值行（7zSFXBuilder 版本行）键蓝、值不着指令色。"""
        doc = QTextDocument()
        hl = CfgHighlighter(doc)
        doc.setPlainText("7zSFXBuilder_Res_FileVersion=1.2.3")
        hl.rehighlight()
        b = doc.firstBlock()
        assert _color(_fmt_at(b, 0)) == "#0b57d0"
        v = b.text().index("1.2.3")
        assert _color(_fmt_at(b, v)) != "#9a6700"

    # ---------- 输出页集成 ----------
    def test_output_tab_attaches_highlighter(self):
        from ui.tabs.output_tab import TabOutput
        from app.config_builder import SFXProject

        tab = TabOutput(SFXProject())
        assert isinstance(tab.highlighter, CfgHighlighter)
        tab.set_text(SAMPLE)
        assert tab.text.document().firstBlock().text().startswith(";!@Install")
