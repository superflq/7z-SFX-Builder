"""配置脚本语法高亮器（;!@Install@!UTF-8! ... ;!@InstallEnd@!）。

配色语义（浅底只读框，与主题 QPlainTextEdit[readOnly="true"] 配合）：
- 段落指令行（;!@Install@!UTF-8! / ;!@InstallEnd@!）：金棕色加粗——段落的开关标记
- 参数键（Title= / RunProgram= ...）：蓝色——快速扫出配置了哪些功能
- 引号字符串值：暗红——实际数据
- %VAR% / {var} 变量引用：紫色——运行期才展开的占位符
- 其他 ; 开头的注释行：灰色斜体
"""
from __future__ import annotations

import re

from PySide6.QtGui import (
    QColor, QFont, QSyntaxHighlighter, QTextCharFormat,
)

# 段落头尾指令：;!@Install@!UTF-8! / ;!@InstallEnd@!
RE_DIRECTIVE = re.compile(r"^;!@Install(?:End)?@!")
# 参数行：Key="value"（7zSFXBuilder_* 附加行以数字开头，同样按键处理）
RE_KEY_VALUE = re.compile(r"^(?P<key>[A-Za-z0-9_][A-Za-z0-9_\-]*)=(?P<val>.*)$")
# 引号字符串（容忍 \" 转义，如 RunProgram="\"setup.exe\" /S"）
RE_STRING = re.compile(r'"(?:[^"\\]|\\.)*"')
# 变量引用：%T% 环境变量 / {app} 等占位符
RE_VARIABLE = re.compile(r"%[^%\n]{1,64}%|\{[^{}\n]{1,64}\}")


def _fmt(color: str, *, bold: bool = False, italic: bool = False) -> QTextCharFormat:
    f = QTextCharFormat()
    f.setForeground(QColor(color))
    if bold:
        f.setFontWeight(QFont.Weight.Bold)
    if italic:
        f.setFontItalic(True)
    return f


class CfgHighlighter(QSyntaxHighlighter):
    """按 7z SFX 配置行法结构上色：指令 / 键 / 字符串 / 变量 / 注释。"""

    DIRECTIVE = _fmt("#9A6700", bold=True)
    KEY = _fmt("#0B57D0", bold=True)
    STRING = _fmt("#A31515")
    VARIABLE = _fmt("#8250DF")
    COMMENT = _fmt("#6E7781", italic=True)

    def highlightBlock(self, text: str) -> None:  # noqa: N802 (Qt 命名)
        stripped = text.lstrip()
        if not stripped:
            return
        # 1) 段落指令行 / 普通注释行
        if stripped.startswith(";"):
            fmt = self.DIRECTIVE if RE_DIRECTIVE.match(stripped) else self.COMMENT
            self.setFormat(0, len(text), fmt)
            return
        # 2) 参数行：键 + 值
        m = RE_KEY_VALUE.match(text)
        if not m:
            return
        key = m.group("key")
        self.setFormat(0, len(key), self.KEY)
        val_start = m.start("val")
        val = m.group("val")
        # 2a) 引号字符串
        for sm in RE_STRING.finditer(val):
            self.setFormat(val_start + sm.start(), sm.end() - sm.start(), self.STRING)
        # 2b) 变量引用（含字符串内部的 %T% / {app}，覆盖字符串色）
        for vm in RE_VARIABLE.finditer(val):
            self.setFormat(val_start + vm.start(), vm.end() - vm.start(), self.VARIABLE)
